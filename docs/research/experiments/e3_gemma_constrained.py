"""E3: the structured Gemma 270M, free output vs schema-constrained output (llama.cpp json_schema).
Same prompt, same model (Q4_K_M), temperature 0. Measures: output that parses, action that exists,
action right against the gold skill, speed, and an 'action-only' short schema (just to pick)."""
import base64, gzip, json, re, subprocess, sys, time, urllib.request
import numpy as np
sys.path.insert(0, "/exp")
from common import *

nb = json.load(open(SB / "notebooks/finetune_structured_colab.ipynb", encoding="utf-8"))
src = "".join(nb["cells"][2]["source"])
data = gzip.decompress(base64.b64decode(re.search(r'D = "([^"]+)"', src).group(1))).decode()
rows = [json.loads(l)["messages"] for l in data.splitlines() if l.strip()]
SYSTEM = rows[0][0]["content"]
trained = {r[1]["content"].lower() for r in rows}
IDS = ['apps.open', 'browser.site', 'browser.search', 'browser.youtube_latest', 'calc.math', 'calc.moon', 'calc.time_in', 'calendar.accept', 'calendar.decline', 'calendar.add', 'calendar.agenda', 'calendar.block', 'calendar.context', 'calendar.free', 'calendar.invite', 'calendar.move', 'chat.post', 'files.email', 'files.find', 'files.move', 'files.open', 'files.recent', 'files.share', 'mail.archive_newsletters', 'mail.draft', 'mail.find', 'mail.inbox', 'mail.send', 'mail.summarize', 'mail.unanswered', 'mail.urgent', 'music.control', 'music.play', 'reminders.remind', 'reminders.timer', 'settings.place', 'system.dnd', 'system.lock', 'system.radio', 'system.screenshot', 'system.volume', 'web.fact', 'web.weather', 'whatsapp.send_file', 'whatsapp.send_message', 'work.event_from_email', 'work.forward_attachment', 'work.morning_brief', 'work.save_attachments', 'work.send_report']
actions = SYSTEM.split("Actions: ")[1].rstrip(".").split(", ")
by_title = dict(zip(actions[1:], IDS))
skills = load_skills()
sets = all_sets(skills)
cases, seen = [], set()
for n in ("messy_typo", "messy24", "heldout"):
    for t, g, k, _ in sets[n]:
        if t.lower() not in seen and t.lower() not in trained:
            seen.add(t.lower()); cases.append((t, g, k, n))
print("cases", len(cases), "(requests found in Gemma's training data are left out)")

schema_full = {"type": "object", "properties": {"action": {"enum": actions}, "what": {"type": "string"}, "details": {"type": "string"}},
               "required": ["action", "what", "details"], "additionalProperties": False}
schema_act = {"type": "object", "properties": {"action": {"enum": actions}}, "required": ["action"], "additionalProperties": False}

srv = subprocess.Popen(["/opt/llama.cpp/build/bin/llama-server", "-m", str(SB / "models/gemma-structured-Q4_K_M.gguf"),
                        "-c", "2048", "-t", "3", "--port", "8080"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(120):
    try: urllib.request.urlopen("http://127.0.0.1:8080/health"); break
    except OSError: time.sleep(1)

def ask(text, schema=None, max_tokens=96):
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
            "temperature": 0, "max_tokens": max_tokens, "cache_prompt": True}
    if schema: body["response_format"] = {"type": "json_schema", "json_schema": {"name": "r", "strict": True, "schema": schema}}
    req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.time(); j = json.load(urllib.request.urlopen(req)); dt = 1000 * (time.time() - t0)
    return j["choices"][0]["message"]["content"].strip(), dt, j["usage"]["completion_tokens"]

def parse(out):
    try:
        a = json.loads(out)["action"]
    except Exception:
        return "BADJSON"
    if a == "none": return "OUT"
    return by_title.get(a, "BADACTION")

ask("warm up")
results = {}
for name, schema, mt in [("free", None, 96), ("schema full", schema_full, 96), ("schema action-only", schema_act, 24)]:
    preds, times, toks, outs = [], [], [], []
    for t, g, k, n in cases:
        o, dt, nt = ask(t, schema, mt); preds.append(parse(o)); times.append(dt); toks.append(nt); outs.append(o)
    gold = [g for _, g, _, _ in cases]
    right = sum(p == g for p, g in zip(preds, gold))
    wrong = sum(p != g and p not in ("OUT", "BADJSON", "BADACTION") for p, g in zip(preds, gold))
    bad = sum(p in ("BADJSON", "BADACTION") for p in preds)
    bykind = {}
    for (t, g, k, n), p in zip(cases, preds):
        c = bykind.setdefault(k, [0, 0]); c[0] += 1; c[1] += p == g
    results[name] = dict(right=right, n=len(cases), wrong=wrong, bad_output=bad, p50_ms=float(np.percentile(times, 50)), p95_ms=float(np.percentile(times, 95)),
                         mean_tokens=float(np.mean(toks)), by_kind={k: f"{v[1]}/{v[0]}" for k, v in sorted(bykind.items())})
    print(name, json.dumps(results[name]), flush=True)
    results[name]["samples"] = [dict(text=c[0], gold=c[1], out=o) for c, o in zip(cases[:40], outs[:40])]
srv.terminate()
json.dump(results, open("/exp/results/e3_gemma_constrained.json", "w"), indent=1, ensure_ascii=False)
