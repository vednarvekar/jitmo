"""Text-only planner test: the model gets the task + a numbered UI-Automation-style element list (no screenshot) and picks an id.
Run inside lvm-bench (2 CPUs, 6 GB). The vision part (mmproj) is NOT loaded.
  python -I bench_text.py --name qwen35_08b --model /models/x.gguf --tasks /ev/tasks --out /ev/results --nothink
Per list size N in 30,80,200: 20 cold calls (cache_prompt=false) -> time per step + hits; then 6 calls on an unchanged list
(different task text, cache_prompt=true) -> time per step with the prompt cache (list unchanged = screen did not change)."""
import argparse, json, os, statistics, subprocess, time, urllib.request, re

ap = argparse.ArgumentParser()
ap.add_argument('--name', required=True); ap.add_argument('--model', required=True)
ap.add_argument('--tasks', default='/ev/tasks'); ap.add_argument('--out', default='/ev/results')
ap.add_argument('--threads', type=int, default=2); ap.add_argument('--sizes', default='30,80,200')
ap.add_argument('--ctx', type=int, default=8192); ap.add_argument('--nothink', action='store_true')
ap.add_argument('--tag', default=''); ap.add_argument('--limit', default=''); ap.add_argument('--extra', default='')
a = ap.parse_args()
PORT = 8090; BASE = f'http://127.0.0.1:{PORT}'
os.makedirs(a.out, exist_ok=True)
LOG = f'{a.out}/text_{a.name}{a.tag}.server.log'

def start():
    cmd = ['/opt/llama.cpp/build/bin/llama-server', '-m', a.model, '-t', str(a.threads), '-c', str(a.ctx), '--port', str(PORT),
           '--host', '127.0.0.1', '-ngl', '0', '--parallel', '1', '--no-webui'] + a.extra.split()
    t0 = time.time(); p = subprocess.Popen(cmd, stdout=open(LOG, 'a'), stderr=subprocess.STDOUT)
    while True:
        try:
            if urllib.request.urlopen(BASE + '/health', timeout=2).status == 200: break
        except Exception: pass
        if p.poll() is not None: raise SystemExit('server died')
        time.sleep(0.05)
    return p, time.time() - t0
def vmhwm(pid):
    for l in open(f'/proc/{pid}/status'):
        if l.startswith('VmHWM'): return int(l.split()[1]) / 1024

SCHEMA = {'type': 'object', 'properties': {'id': {'type': 'integer'}}, 'required': ['id'], 'additionalProperties': False}
def fmt(items):
    out = []
    for i, e in enumerate(items, 1):
        g = e['group'].split(':')[0]; g = 'Other' if g == 'Window' and e['group'].endswith('Other') else g
        out.append(f'{i} {e["role"]} "{e["name"]}" [{g}]')
    return '\n'.join(out)
HEAD = 'You control a Windows PC through its UI Automation tree. Each line is: id role "name" [group].\n'
def prompt(items, task):
    return HEAD + fmt(items) + f'\nTask: {task}\nReply with the id of the one element to click, as JSON {{"id": <number>}}.'
def ask(text, cache):
    body = {'messages': [{'role': 'user', 'content': text}], 'temperature': 0, 'max_tokens': 16, 'stream': True, 'cache_prompt': cache,
            'response_format': {'type': 'json_schema', 'json_schema': {'name': 'pick', 'strict': True, 'schema': SCHEMA}}}
    if a.nothink: body['chat_template_kwargs'] = {'enable_thinking': False}
    req = urllib.request.Request(BASE + '/v1/chat/completions', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    t0 = time.time(); ttft = None; txt = ''; tm = None
    with urllib.request.urlopen(req, timeout=900) as r:
        for line in r:
            line = line.decode().strip()
            if not line.startswith('data:') or line.endswith('[DONE]'): continue
            d = json.loads(line[5:])
            if d.get('timings'): tm = d['timings']
            for c in d.get('choices', []):
                pc = c.get('delta', {}).get('content') or ''
                if pc and ttft is None: ttft = time.time() - t0
                txt += pc
    return dict(ttft=ttft, total=time.time() - t0, text=txt, n=(tm or {}).get('prompt_n'), cached=(tm or {}).get('cache_n'), pms=(tm or {}).get('prompt_ms'))
def mw(v): return dict(median=round(statistics.median(v), 3), worst=round(max(v), 3), best=round(min(v), 3), n=len(v))

tasks = json.load(open(a.tasks + '/tasks.json'))
res = dict(name=a.name + a.tag, model=os.path.basename(a.model), threads=a.threads, nothink=a.nothink, text_only=True,
           note='Linux container CPU numbers (2 CPUs, 6 GB). Element lists are made from simple HTML pages: real Windows apps are messier.')
loads = []
for i in range(2):  # two extra start/stop cycles for load time
    p, lt = start(); loads.append(lt); p.terminate(); p.wait(); time.sleep(1)
p, lt = start(); loads.append(lt); res['load_s'] = mw(loads)
ask(prompt([dict(role='Button', name='OK', group='Window')], 'Click OK.'), False)   # warm-up, not counted
res['sizes'] = {}
for N in a.sizes.split(','):
    lists = json.load(open(f'{a.tasks}/lists_{N}.json'))
    lim = dict(x.split(':') for x in a.limit.split(',') if x).get(N)   # e.g. --limit 200:10 -> only the first 10 tasks at N=200
    k = int(lim) if lim else len(tasks)
    rows = []; hits = 0
    for t, L in list(zip(tasks, lists))[:k]:
        r = ask(prompt(L['items'], t['instruction']), False)
        m = re.search(r'(-?\d+)', r['text']); pick = int(m.group(1)) if m else None
        ok = pick == L['target_index'] + 1; hits += ok
        rows.append(dict(id=t['id'], pick=pick, want=L['target_index'] + 1, hit=ok, total=round(r['total'], 3), ttft=round(r['ttft'] or 0, 3), prompt_n=r['n']))
    # prompt-cache test: same list, different task text, cache on. First call fills the cache.
    crow = []
    for t, L in list(zip(tasks, lists))[:6]:
        ask(prompt(L['items'], t['instruction']), True)
        r = ask(prompt(L['items'], 'Click the Cancel button.'), True)
        crow.append(dict(id=t['id'], total=round(r['total'], 3), ttft=round(r['ttft'] or 0, 3), prompt_n=r['n'], cached=r['cached']))
    res['sizes'][N] = dict(hits=hits, of=k, total_s=mw([r['total'] for r in rows]), prompt_tokens_median=statistics.median(r['prompt_n'] for r in rows),
                           cached_total_s=mw([r['total'] for r in crow]), cached_rows=crow, rows=rows)
    print(a.name, 'N=', N, 'hits', hits, '/', k, 'median step', res['sizes'][N]['total_s']['median'], 's  worst', res['sizes'][N]['total_s']['worst'],
          ' cached median', res['sizes'][N]['cached_total_s']['median'], flush=True)
res['peak_rss_mb'] = round(vmhwm(p.pid))
p.terminate(); p.wait()
json.dump(res, open(f'{a.out}/text_{a.name}{a.tag}.json', 'w'), indent=1)
