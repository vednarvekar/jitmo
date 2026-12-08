"""Rewrite-first probe (doc 19): a language model rewrites each request into a plain command
before the tool encoder routes it. Writes a copy of a test set with the inputs rewritten.

The prompt is built ONLY from the skills' own titles and examples plus hand-written examples
that are not in testset/heldout.txt (which must never tune a prompt).

usage: python tools/rewrite_probe/rewrite.py <runtime-url> <corpus.txt> <out.txt> [model-name] [--structured] [--short] [--tuned]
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


# Structured mode (--structured): the model answers JSON, held to this shape by a grammar. The
# action comes from a fixed list, so it cannot invent one; the encoder then reads
# "<action> <what> <details>".
ACTIONS = [
    "none", "open app", "open website", "search the web", "latest youtube video", "calculate",
    "moon phase", "time in place", "accept invite", "decline invite", "add event", "show agenda",
    "block time", "meeting prep", "find free time", "invite to meeting", "move meeting",
    "post in teams", "email file", "find file", "move file", "open file", "recent files",
    "share folder", "archive newsletters", "draft reply", "find email", "check inbox",
    "send email", "summarize email", "unanswered emails", "urgent emails", "control music",
    "play music", "set reminder", "set timer", "set my city", "do not disturb", "lock pc",
    "wifi or bluetooth", "screenshot", "volume", "answer question", "weather",
    "whatsapp file", "whatsapp message", "email to event", "forward attachment",
    "morning brief", "save attachments", "weekly report",
]

SYSTEM_JSON = """You read what a user typed to a Windows desktop assistant and say what they want, as JSON.

- "action": one action from the list that matches what the user wants, or "none" if nothing fits (chatting, jokes, explaining a topic, writing or rewriting text, advice, anything the assistant cannot do such as shutting down the PC).
- "what": the thing it acts on, in plain English (an app, file, meeting, person, place, song...), or "".
- "details": everything else the user gave (names, times, message text), in plain English, or "".
Fix spelling mistakes and translate Hindi or Hinglish into English. Keep every name, file, app, place, time, number and message text the user gave. Never add details.

Commands the assistant knows (title: examples):
{skills}

Examples:
user: yaar spotify chalu kar do
{{"action":"open app","what":"spotify","details":""}}
user: wats the tempreture in pune tmrw
{{"action":"weather","what":"pune","details":"tomorrow"}}
user: can u shoot neha a mail that the slides r done
{{"action":"send email","what":"neha","details":"the slides are done"}}
user: bump my 11am to after lunch
{{"action":"move meeting","what":"my 11am","details":"after lunch"}}
user: write me a short poem about rain
{{"action":"none","what":"","details":""}}
user: kal subah 7 baje uthana mujhe
{{"action":"set reminder","what":"wake up","details":"tomorrow at 7am"}}
user: turn off my laptop
{{"action":"none","what":"","details":""}}"""

SCHEMA = {"type": "object", "properties": {
    "action": {"type": "string", "enum": ACTIONS},
    "what": {"type": "string"}, "details": {"type": "string"}},
    "required": ["action", "what", "details"], "additionalProperties": False}


def rewrite_json(url, model, system, text, tuned=False):
    body = {"model": model, "temperature": 0, "max_tokens": 60, "cache_prompt": True,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": text if tuned else f"user: {text}"}],
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "intent", "strict": True, "schema": SCHEMA}}}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=300))["choices"][0]["message"]["content"]
    try:
        v = json.loads(out)
    except ValueError:
        return ""
    if v.get("action") == "none":
        return "none"
    return " ".join(s for s in (v.get("action", ""), v.get("what", ""), v.get("details", "")) if s.strip())


# Short mode (--short): no skill list. The model only rewrites; the tool encoder decides the tool
# and whether any tool fits. The prompt says exactly what the answer looks like.
SYSTEM_SHORT = """Rewrite what the user typed as one short command in plain English.

Your answer is exactly one line:
<verb> <what it acts on> <the other details>
- Start with a plain verb: open, find, search, play, move, send, email, remind, accept, decline, invite, check, show, turn on, turn off, set, ask.
- Fix spelling mistakes. Translate Hindi or Hinglish into English.
- Copy every name, file, app, place, time, number and message text exactly as the user gave it. Never add anything.
- Drop filler words (please, bhai, yaar, hey, um, can you).
- No quotes, no full stop, no explanation, nothing else.

Examples:
user: yaar spotify chalu kar do
open spotify
user: wats the tempreture in pune tmrw
check the weather in pune tomorrow
user: can u shoot neha a mail that the slides r done
email neha that the slides are done
user: bump my 11am to after lunch
move my 11am to after lunch
user: kal subah 7 baje uthana mujhe
remind me tomorrow at 7am to wake up"""


def rewrite(url, model, system, text, tuned=False):
    body = {"model": model, "temperature": 0, "max_tokens": 40, "stop": ["\n"],
            "cache_prompt": True,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": text if tuned else f"user: {text}\ncommand:"}]}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=300))["choices"][0]["message"]["content"]
    out = out.strip().splitlines()[0] if out.strip() else ""
    return re.sub(r"^command:\s*", "", out, flags=re.I).strip().strip('"').strip()


def main():
    structured = "--structured" in sys.argv
    short = "--short" in sys.argv
    tuned = "--tuned" in sys.argv  # fine-tuned model: the training prompt, raw user text
    args = [a for a in sys.argv[1:] if a not in ("--structured", "--short", "--tuned")]
    url, corpus, out = args[0].rstrip("/"), args[1], args[2]
    model = args[3] if len(args) > 3 else "jitmo-router"
    if tuned:
        sys.path.insert(0, ROOT + "/training")
        import gen_rewrite_pairs, gen_structured_pairs
        system = (gen_structured_pairs if structured else gen_rewrite_pairs).SYSTEM
    elif short:
        system = SYSTEM_SHORT
    else:
        system = (SYSTEM_JSON if structured else SYSTEM).format(skills=skills())
    fn = rewrite_json if structured else rewrite
    lines, times = [], []
    for line in open(corpus, encoding="utf-8"):
        parts = line.rstrip("\n").split("|")
        if line.startswith("#") or len(parts) < 4:
            lines.append(line.rstrip("\n"))
            continue
        t = time.time()
        new = fn(url, model, system, parts[2], tuned).replace("|", " ") or parts[2]
        times.append(time.time() - t)
        print(f"{times[-1]*1000:6.0f} ms  {parts[2]!r} -> {new!r}", flush=True)
        parts[2] = new.lower()
        lines.append("|".join(parts))
    open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    times.sort()
    print(f"rewrote {len(times)}; p50 {times[len(times)//2]*1000:.0f} ms, p90 {times[int(len(times)*.9)]*1000:.0f} ms")


if __name__ == "__main__":
    main()
