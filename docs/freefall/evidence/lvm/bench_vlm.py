"""Speed + click-accuracy test of one vision model with llama-server (CPU only). Run inside the lvm-bench image.

  python -I bench_vlm.py --name qwen3vl2b --model /models/x.gguf --mmproj /models/mm.gguf \
       --tasks /tasks --out /out [--threads 2] [--runs 6] [--loads 5] [--quality] [--nothink]

Writes /out/<name>.json (all raw numbers) and /out/<name>.server.log.
Every number is a Linux-container CPU number (limit the container with --cpus 2 --memory 6g)."""
import argparse, base64, io, json, os, re, statistics, subprocess, sys, time, urllib.request
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument('--name', required=True); ap.add_argument('--model', required=True)
ap.add_argument('--mmproj', required=True); ap.add_argument('--tasks', default='/tasks')
ap.add_argument('--out', default='/out'); ap.add_argument('--threads', type=int, default=2)
ap.add_argument('--runs', type=int, default=6); ap.add_argument('--loads', type=int, default=5)
ap.add_argument('--quality', action='store_true'); ap.add_argument('--nothink', action='store_true')
ap.add_argument('--ctx', type=int, default=4096); ap.add_argument('--sizes', default='1280x720,1024x576,768x432')
ap.add_argument('--maxtok', type=int, default=48); ap.add_argument('--extra', default='')
ap.add_argument('--no-speed', action='store_true'); ap.add_argument('--schema', action='store_true'); ap.add_argument('--cachetest', action='store_true'); ap.add_argument('--tag', default=''); ap.add_argument('--qsize', default='1280x720'); ap.add_argument('--qprompts', default='norm,pix')
a = ap.parse_args()
PORT = 8089; BASE = f'http://127.0.0.1:{PORT}'
os.makedirs(a.out, exist_ok=True)
LOG = f'{a.out}/{a.name}{a.tag}.server.log'

def start():
    cmd = ['/opt/llama.cpp/build/bin/llama-server', '-m', a.model, '--mmproj', a.mmproj, '-t', str(a.threads), '-c', str(a.ctx),
           '--port', str(PORT), '--host', '127.0.0.1', '-ngl', '0', '--parallel', '1', '--no-webui',
           '--no-mmproj-offload'] + a.extra.split()
    t0 = time.time()
    p = subprocess.Popen(cmd, stdout=open(LOG, 'a'), stderr=subprocess.STDOUT)
    while True:
        try:
            if urllib.request.urlopen(BASE + '/health', timeout=2).status == 200: break
        except Exception:
            pass
        if p.poll() is not None: raise SystemExit('server died, see ' + LOG)
        if time.time() - t0 > 300: raise SystemExit('load timeout')
        time.sleep(0.05)
    return p, time.time() - t0

def vmhwm(pid):
    for l in open(f'/proc/{pid}/status'):
        if l.startswith('VmHWM'): return int(l.split()[1]) / 1024  # MB
def cgpeak():
    try: return int(open('/sys/fs/cgroup/memory.peak').read()) / 1e6
    except Exception: return None

def png_b64(img):
    b = io.BytesIO(); img.save(b, 'PNG'); return base64.b64encode(b.getvalue()).decode()

PROMPTS = {
 'norm': 'You control a computer. Task: {t}\nLook at the screenshot and reply with only the click position as JSON {{"x": <0-1000>, "y": <0-1000>}}, where (0,0) is the top-left corner and (1000,1000) is the bottom-right corner of the screenshot.',
 'pix': 'You control a computer. Task: {t}\nLook at the screenshot and reply with only the click position as JSON {{"x": <pixel>, "y": <pixel>}} in pixels of this {w}x{h} screenshot, (0,0) is the top-left corner.',
}
def ask(img, prompt, cache=False):
    body = {'messages': [{'role': 'user', 'content': [
        {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + png_b64(img)}},
        {'type': 'text', 'text': prompt}]}],
        'temperature': 0, 'max_tokens': a.maxtok, 'stream': True, 'cache_prompt': cache}
    if a.nothink: body['chat_template_kwargs'] = {'enable_thinking': False}
    if a.schema: body['response_format'] = {'type': 'json_schema', 'json_schema': {'name': 'click', 'strict': True, 'schema': {'type': 'object', 'properties': {'x': {'type': 'integer'}, 'y': {'type': 'integer'}}, 'required': ['x', 'y'], 'additionalProperties': False}}}
    req = urllib.request.Request(BASE + '/v1/chat/completions', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    t0 = time.time(); ttft = None; text = ''; timings = None
    with urllib.request.urlopen(req, timeout=600) as r:
        for line in r:
            line = line.decode().strip()
            if not line.startswith('data:') or line.endswith('[DONE]'): continue
            d = json.loads(line[5:])
            if d.get('timings'): timings = d['timings']
            for c in d.get('choices', []):
                piece = c.get('delta', {}).get('content') or ''
                if piece and ttft is None: ttft = time.time() - t0
                text += piece
    return dict(ttft=ttft, total=time.time() - t0, text=text, timings=timings)

def med_worst(v): return dict(median=round(statistics.median(v), 3), worst=round(max(v), 3), best=round(min(v), 3), n=len(v), all=[round(x, 3) for x in v])

res = dict(name=a.name + a.tag, json_schema=a.schema, model=os.path.basename(a.model), mmproj=os.path.basename(a.mmproj), threads=a.threads,
           note='Linux container CPU numbers (2 CPUs, 6 GB). Repeat on a real Windows laptop.')
tasks = json.load(open(a.tasks + '/tasks.json'))
imgs = {t['id']: Image.open(f"{a.tasks}/{t['id']:02d}.png").convert('RGB') for t in tasks}

if not a.no_speed:
    loads = []
    for i in range(a.loads - 1):   # extra start/stop cycles, load time only
        p, lt = start(); loads.append(lt); p.terminate(); p.wait(); time.sleep(1)
    p, lt = start(); loads.append(lt)
    res['load_s'] = med_worst(loads)
    # first request after load (cold)
    sz0 = tuple(int(v) for v in a.sizes.split(',')[0].split('x'))
    cold = ask(imgs[1].resize(sz0), PROMPTS['norm'].format(t=tasks[0]['instruction'], w=sz0[0], h=sz0[1]))
    res['first_request_cold_s'] = round(cold['total'], 3)
    res['speed'] = {}
    for size in a.sizes.split(','):
        w, h = (int(v) for v in size.split('x'))
        rows = []
        for k in range(a.runs):
            t = tasks[k % len(tasks)]
            r = ask(imgs[t['id']].resize((w, h), Image.LANCZOS), PROMPTS['norm'].format(t=t['instruction'], w=w, h=h))
            tm = r['timings'] or {}
            rows.append(dict(ttft=r['ttft'], total=r['total'], prompt_n=tm.get('prompt_n'), prompt_ms=tm.get('prompt_ms'),
                             gen_n=tm.get('predicted_n'), gen_tps=tm.get('predicted_per_second'), text=r['text'][:80]))
        gen_tps = [r['gen_tps'] for r in rows if r['gen_tps']]
        res['speed'][size] = dict(
            ttft_s=med_worst([r['ttft'] for r in rows]), total_s=med_worst([r['total'] for r in rows]),
            prompt_tokens=rows[0]['prompt_n'], prompt_ms=med_worst([r['prompt_ms'] for r in rows if r['prompt_ms']]) if any(r['prompt_ms'] for r in rows) else None,
            gen_tokens_median=statistics.median([r['gen_n'] for r in rows if r['gen_n']] or [0]),
            gen_tok_per_s=med_worst(gen_tps) if gen_tps else None, rows=rows)
        print(a.name, size, 'ttft', res['speed'][size]['ttft_s']['median'], 'total', res['speed'][size]['total_s']['median'], flush=True)
    res['peak_rss_mb'] = round(vmhwm(p.pid), 0); res['cgroup_peak_mb'] = cgpeak()
else:
    p, lt = start()

if a.cachetest:   # same screenshot, different task text AFTER the image, prompt cache on (screen unchanged between two requests)
    sz = tuple(int(v) for v in a.sizes.split(',')[0].split('x')); rows = []
    for k in range(5):
        t = tasks[k]; im = imgs[t['id']].resize(sz, Image.LANCZOS)
        ask(im, PROMPTS['norm'].format(t=t['instruction'], w=sz[0], h=sz[1]), True)
        r = ask(im, PROMPTS['norm'].format(t='Click the Cancel button.', w=sz[0], h=sz[1]), True)
        tm = r['timings'] or {}
        rows.append(dict(total=r['total'], ttft=r['ttft'], prompt_n=tm.get('prompt_n'), cache_n=tm.get('cache_n')))
    res['cachetest'] = dict(size=a.sizes.split(',')[0], total_s=med_worst([r['total'] for r in rows]), rows=rows)
    print(a.name, 'cachetest', res['cachetest']['total_s'], rows[0], flush=True)

if a.quality:
    res['quality'] = {}; res['quality_image_size'] = a.qsize
    qw, qh = (int(v) for v in a.qsize.split('x'))
    for pk in a.qprompts.split(','):
        hits = 0; rows = []
        for t in tasks:
            W0, H0 = t['w'], t['h']
            img = imgs[t['id']] if (qw, qh) == (W0, H0) else imgs[t['id']].resize((qw, qh), Image.LANCZOS)
            r = ask(img, PROMPTS[pk].format(t=t['instruction'], w=qw, h=qh))
            nums = re.findall(r'-?\d+(?:\.\d+)?', r['text'])
            x = y = None
            if len(nums) >= 2:
                x, y = float(nums[0]), float(nums[1])
                x, y = (x / 1000 * W0, y / 1000 * H0) if pk == 'norm' else (x / qw * W0, y / qh * H0)
            x0, y0, x1, y1 = t['box']
            hit = x is not None and x0 <= x <= x1 and y0 <= y <= y1
            hits += hit
            rows.append(dict(id=t['id'], instr=t['instruction'], raw=r['text'][:300], point=None if x is None else [round(x), round(y)], box=t['box'], hit=bool(hit), s=round(r['total'], 2)))
        res['quality'][pk] = dict(hits=hits, of=len(tasks), rows=rows)
        print(a.name, 'quality', pk, a.qsize, hits, '/', len(tasks), flush=True)
    res['peak_rss_mb_after_quality'] = round(vmhwm(p.pid), 0)
p.terminate(); p.wait()
json.dump(res, open(f'{a.out}/{a.name}{a.tag}.json', 'w'), indent=1)
