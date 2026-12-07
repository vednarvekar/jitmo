"""Rewrite-first probe (doc 19): a language model rewrites each request into a plain command
before the tool encoder routes it. Writes a copy of a test set with the inputs rewritten.

The prompt is built ONLY from the skills' own titles and examples plus hand-written examples
that are not in testset/heldout.txt (which must never tune a prompt).

usage: python tools/rewrite_probe/rewrite.py <runtime-url> <corpus.txt> <out.txt> [model-name]
"""
import glob, json, re, sys, time, urllib.request

ROOT = __file__.replace("\\", "/").rsplit("/tools/", 1)[0]


def skills():
    out = []
    for f in sorted(glob.glob(ROOT + "/skills/*.yaml")):
        text = open(f, encoding="utf-8").read()
        if re.search(r"^id: (account\.|stub\.)", text, re.M):
            continue  # setup and test-only skills: not part of what users ask for
        title = re.search(r'^title: *"([^"]*)"', text, re.M).group(1)
        ex = re.search(r"^examples:\n((?:  - .*\n)+)", text, re.M)
        exs = [e.strip()[2:].strip().strip('"') for e in ex.group(1).splitlines()][:2] if ex else []
        out.append(f"- {title}: " + " / ".join(exs))
    return "\n".join(out)


SYSTEM = """You turn what a user typed into one short, plain English command for a Windows desktop assistant.

Rules:
- Fix spelling mistakes and translate Hindi or Hinglish into English.
- Say it the way the commands below are said: a verb first, then the details.
- Keep every name, file, app, place, time, number and message text the user gave. Never add details.
- If no command below fits (chatting, jokes, explaining a topic, writing or rewriting text, advice, anything the assistant cannot do such as shutting down the PC), answer exactly: none
- Answer with the command only, on one line.

Commands the assistant knows (title: examples):
{skills}

Examples:
user: yaar spotify chalu kar do
command: open spotify
user: wats the tempreture in pune tmrw
command: what's the weather in pune tomorrow
user: can u shoot neha a mail that the slides r done
command: email neha that the slides are done
user: bump my 11am to after lunch
command: move my 11am to after lunch
user: write me a short poem about rain
command: none
user: kal subah 7 baje uthana mujhe
command: remind me tomorrow at 7am to wake up
user: turn off my laptop
command: none"""


def rewrite(url, model, system, text):
    body = {"model": model, "temperature": 0, "max_tokens": 40, "stop": ["\n"],
            "cache_prompt": True,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": f"user: {text}\ncommand:"}]}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=300))["choices"][0]["message"]["content"]
    out = out.strip().splitlines()[0] if out.strip() else ""
    return re.sub(r"^command:\s*", "", out, flags=re.I).strip().strip('"').strip()


def main():
    url, corpus, out = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3]
    model = sys.argv[4] if len(sys.argv) > 4 else "jitmo-router"
    system = SYSTEM.format(skills=skills())
    lines, times = [], []
    for line in open(corpus, encoding="utf-8"):
        parts = line.rstrip("\n").split("|")
        if line.startswith("#") or len(parts) < 4:
            lines.append(line.rstrip("\n"))
            continue
        t = time.time()
        new = rewrite(url, model, system, parts[2]).replace("|", " ") or parts[2]
        times.append(time.time() - t)
        print(f"{times[-1]*1000:6.0f} ms  {parts[2]!r} -> {new!r}", flush=True)
        parts[2] = new.lower()
        lines.append("|".join(parts))
    open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    times.sort()
    print(f"rewrote {len(times)}; p50 {times[len(times)//2]*1000:.0f} ms, p90 {times[int(len(times)*.9)]*1000:.0f} ms")


if __name__ == "__main__":
    main()
