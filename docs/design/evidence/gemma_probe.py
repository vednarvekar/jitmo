"""Ask the structured Gemma (llama-server) what it says for every cleaned request of a trace file.
Same system prompt and body as crates/llm/src/lib.rs::read (temperature 0, max_tokens 96,
cache_prompt true). Records the reply, tokens and the server's own timings.
Usage: python3 -I gemma_probe.py <repo> <trace.jsonl> <out.jsonl> <server-url> [--action-only] [--limit N]
--action-only stops generation right after the action (to measure what "what/details" cost)."""
import json, re, sys, time, urllib.request

repo, trace, out, url = sys.argv[1:5]
action_only = "--action-only" in sys.argv
limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
src = open(f"{repo}/crates/llm/src/structured.rs", encoding="utf-8").read()
actions = re.findall(r'\("([^"]+)",\s*"[a-z0-9_.]+"\)', src.split("pub const ACTIONS")[1].split("];")[0])
system = ("Say what the user wants from a Windows desktop assistant as JSON: {\"action\": one of "
          "the actions, or \"none\" if nothing fits, \"what\": the thing it acts on, \"details\": "
          "everything else they gave}. Fix spelling, translate Hindi or Hinglish, keep names, "
          "files, apps, places, times, numbers and message text exactly. Actions: none, " + ", ".join(actions) + ".")

def ask(text):
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": text}],
            "temperature": 0, "max_tokens": 96, "cache_prompt": True}
    if action_only:
        body["stop"] = [", \"what\"", ",\"what\"", ",\n"]
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t = time.perf_counter()
    r = json.load(urllib.request.urlopen(req, timeout=180))
    wall = (time.perf_counter() - t) * 1000
    return r, wall

rows = [json.loads(l) for l in open(trace, encoding="utf-8")]
if limit:
    rows = rows[:limit]
with open(out, "w", encoding="utf-8", buffering=1) as f:
    for r in rows:
        try:
            resp, wall = ask(r["norm"])
            msg = resp["choices"][0]["message"]["content"].strip()
            tm = resp.get("timings", {})
            u = resp.get("usage", {})
            rec = {"line": r["line"], "norm": r["norm"], "reply": msg, "wall_ms": round(wall, 1),
                   "prompt_n": tm.get("prompt_n"), "cache_n": tm.get("cache_n"), "prompt_ms": tm.get("prompt_ms"),
                   "predicted_n": tm.get("predicted_n"), "predicted_ms": tm.get("predicted_ms"),
                   "completion_tokens": u.get("completion_tokens")}
        except Exception as e:
            rec = {"line": r["line"], "norm": r["norm"], "error": str(e)}
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
print("wrote", out, len(rows))
