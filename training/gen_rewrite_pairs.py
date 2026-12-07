"""Training pairs for the rewriter (doc 19): messy request -> one short plain command.

The messy side comes from jitmo-gendata's own templates and fillers (read from gendata.rs, so
there is one source), roughened the same way (typos, filler words, casing). The plain side is a
hand-written plain template for that skill, filled with the SAME values, so the meaning can never
drift (louder stays louder, accept stays accept). Hinglish templates map to plain English.
Clean requests also appear as their own answer, so the model learns to leave a good request alone.

Never reads testset/heldout.txt.

usage: python training/gen_rewrite_pairs.py [--out training/rewrite_train.jsonl] [--per-skill 60]
"""
import argparse, json, random, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "crates/testset-runner/src/bin/gendata.rs").read_text(encoding="utf-8")

SYSTEM = ("Rewrite what the user typed as one short command in plain English: a verb, what it acts on, "
          "then the other details. Fix spelling, translate Hindi or Hinglish, drop filler words. Copy names, "
          "files, apps, places, times, numbers and message text exactly. Answer with the command only.")


def block(fn):
    start = SRC.index(f"fn {fn}(")
    end = SRC.index("\n}\n", start)
    return SRC[start:end]


def arms(text, opener):
    """{"key": [strings]} from `"key" => &[ ... ]` or `"key" => vec![ ... ]` arms."""
    out = {}
    for m in re.finditer(r'"([\w.]+)" => ' + re.escape(opener) + r'(.*?)\]', text, re.S):
        out[m.group(1)] = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(2))
    return out


FILL = arms(block("fillers"), "&[")
TEMPLATES = arms(block("templates"), "vec![")
NONE_REQUESTS = re.findall(r'"((?:[^"\\]|\\.)*)"', SRC[SRC.index("const NONE_REQUESTS"):SRC.index("];", SRC.index("const NONE_REQUESTS"))])

# Plain commands, keyed by the set of slots they use. A messy template is paired with the plain
# template of its skill that has exactly the same slots.
PLAIN = {
    "apps.open": ["open {app}"],
    "browser.search": ["search the web for {query}"],
    "browser.site": ["open {site}"],
    "browser.youtube_latest": ["open the latest youtube video from {channel}"],
    "calc.math": ["calculate {sum}"],
    "calc.moon": ["show the moon phase"],
    "calc.time_in": ["what time is it in {city2}"],
    "calendar.accept": ["accept the invite for {topic}"],
    "calendar.add": ["add {topic} to my calendar {time}"],
    "calendar.agenda": ["show my calendar {time}", "show my calendar for today"],
    "calendar.block": ["block {dur} on my calendar {time}"],
    "calendar.context": ["show what i need for {topic}"],
    "calendar.decline": ["decline the invite for {topic}"],
    "calendar.free": ["find a free time with {person}", "find a free time with {person} {time}"],
    "calendar.invite": ["invite {person} to {topic}"],
    "calendar.move": ["move {topic} to {time}"],
    "chat.post": ["post in teams that {msg}"],
    "files.email": ["email {file} to {person}"],
    "files.find": ["find {file}"],
    "files.move": ["move {file} to {folder}"],
    "files.open": ["open {file}"],
    "files.recent": ["show my recent files"],
    "files.share": ["share {folder} with {person}"],
    "mail.archive_newsletters": ["archive the newsletters"],
    "mail.draft": ["draft an email to {person} saying {msg}", "draft an email to {person} about {topic}"],
    "mail.find": ["find emails from {person}", "find emails about {topic}", "find emails about {file}"],
    "mail.inbox": ["check my inbox"],
    "mail.send": ["email {person} that {msg}"],
    "mail.summarize": ["summarize the latest email", "summarize the latest email from {person}"],
    "mail.unanswered": ["show emails i haven't replied to"],
    "mail.urgent": ["show urgent emails"],
    "music.play": ["play {artist}"],
    "reminders.remind": ["remind me {time} to {msg}", "remind me {time} to call {person}", "remind me {time} about {topic}"],
    "reminders.timer": ["set a timer for {dur}"],
    "settings.place": ["set my city to {place}"],
    "system.radio": [],  # on/off differs per template: see SAME_MEANING
    "web.fact": ["what is {fact}"],
    "web.weather": ["check the weather in {place}", "check the weather in {place} {time}"],
    "whatsapp.send_file": ["send {file} to {person} on whatsapp"],
    "whatsapp.send_message": ["whatsapp {person} that {msg}"],
    "work.morning_brief": ["give me my morning brief"],
    "work.event_from_email": ["add the meeting from that email to my calendar"],
    "work.save_attachments": ["save the email attachments to onedrive"],
    "work.forward_attachment": ["post the email attachment in teams"],
    "work.send_report": ["send the weekly report to my manager"],
}

# Templates whose plain form depends on the words, not only the skill (on/off, up/down, next/back).
SAME_MEANING = {
    "pause": "pause the music", "stop the music": "pause the music", "next song": "play the next song",
    "previous track": "play the previous song", "resume the song": "resume the music", "skip": "play the next song",
    "play pause": "pause the music", "song badlo": "play the next song", "go to the next one": "play the next song",
    "turn on {radio}": "turn on {radio}", "switch off {radio}": "turn off {radio}", "enable {radio}": "turn on {radio}",
    "disable {radio}": "turn off {radio}", "{radio} on karo": "turn on {radio}", "toggle {radio}": "toggle {radio}",
    "volume {level}": "set the volume to {level}", "set the sound to {level} percent": "set the volume to {level}",
    "louder": "turn the volume up", "quieter": "turn the volume down", "mute": "mute the volume",
    "unmute the pc": "unmute the volume", "volume up a bit": "turn the volume up",
    "awaaz {level} karo": "set the volume to {level}",
    "turn on do not disturb": "turn on do not disturb", "mute notifications for {dur}": "turn on do not disturb for {dur}",
    "focus mode on": "turn on do not disturb", "stop the pop-ups": "turn on do not disturb",
    "disable do not disturb": "turn off do not disturb", "quiet mode please": "turn on do not disturb",
    "lock the computer": "lock the pc", "lock screen now": "lock the pc", "secure my pc": "lock the pc",
    "win+l": "lock the pc", "pc lock karo": "lock the pc",
    "screenshot": "take a screenshot", "snap my screen": "take a screenshot",
    "capture what's on screen": "take a screenshot", "take a screen grab": "take a screenshot",
    "save a picture of the display": "take a screenshot",
}


def slots(t):
    return sorted(re.findall(r"\{(\w+)\}", t))


def fill(t, values):
    return re.sub(r"\{(\w+)\}", lambda m: values[m.group(1)], t)


def roughen(s, rng):
    if rng.random() < 0.22:
        w = s.split(" ")
        i = rng.randrange(len(w))
        if len(w[i]) > 4:
            p = 1 + rng.randrange(len(w[i]) - 2)
            c = list(w[i])
            if rng.random() < 0.5:
                c[p], c[p + 1] = c[p + 1], c[p]
            else:
                del c[p]
            w[i] = "".join(c)
        s = " ".join(w)
    if rng.random() < 0.12:
        s = rng.choice(["bhai", "yaar", "hey", "ok", "so", "um"]) + " " + s
    if rng.random() < 0.12:
        s += rng.choice([" please", " pls", " now", " asap", " thanks"])
    r = rng.randrange(10)
    if r == 0:
        s = s.upper()
    elif r == 1:
        s += rng.choice([".", "?", "!"])
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "training/rewrite_train.jsonl"))
    ap.add_argument("--per-skill", type=int, default=60)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    heldout = {l.split("|")[2].lower() for l in open(ROOT / "testset/heldout.txt", encoding="utf-8")
               if not l.startswith("#") and l.count("|") >= 3}
    pairs, skipped = [], []
    for skill, temps in sorted(TEMPLATES.items()):
        usable = []
        for t in temps:
            if t in SAME_MEANING:
                usable.append((t, SAME_MEANING[t]))
                continue
            match = [p for p in PLAIN.get(skill, []) if slots(p) == slots(t)]
            if match:
                usable.append((t, match[0]))
            else:
                skipped.append(f"{skill}: {t}")
        seen = set()
        for _ in range(a.per_skill * 20):
            if len(seen) >= a.per_skill or not usable:
                break
            messy_t, plain_t = rng.choice(usable)
            values = {k: rng.choice(FILL.get(k, ["x"])) for k in slots(messy_t)}
            clean = fill(messy_t, values)
            messy = roughen(clean, rng)
            if messy.lower() in heldout or messy in seen:
                continue
            seen.add(messy)
            pairs.append((messy, fill(plain_t, values)))
    # Requests no tool covers: the answer is "none" (the engine then declines).
    for _ in range(a.per_skill * 2):
        pairs.append((roughen(rng.choice(NONE_REQUESTS), rng), "none"))
    # Hand-written examples (training/claude_examples/*.txt): each as written plus typo variants,
    # minus anything equal or close to a held-out request.
    hand, dropped = [], 0
    held_words = [set(re.findall(r"\w+", h)) for h in heldout]
    for f in sorted((ROOT / "training/claude_examples").glob("*.txt")):
        for line in open(f, encoding="utf-8"):
            if line.startswith("#") or line.count("|") < 5:
                continue
            skill, messy, plain, action, what, details = [x.strip() for x in line.rstrip("\n").split("|")[:6]]
            w = set(re.findall(r"\w+", messy.lower()))
            if messy.lower() in heldout or any(len(w & h) / max(1, len(w | h)) >= 0.7 for h in held_words):
                dropped += 1
                continue
            hand.append((skill, messy, plain, action, what, details))
    for skill, messy, plain, *_ in hand:
        pairs.append((messy, plain))
        for _ in range(2):
            pairs.append((roughen(messy, rng), plain))
    structured = [{"text": "none" if action == "none" else " ".join(x for x in (action, what, details) if x),
                   "label": "OUT" if skill == "none" else skill, "request": messy}
                  for skill, messy, plain, action, what, details in hand]
    with open(ROOT / "training/structured_claude.jsonl", "w", encoding="utf-8") as f:
        for r in structured:
            f.write(json.dumps(r) + "\n")
    print(f"hand-written: {len(hand)} kept, {dropped} dropped as too close to held-out; "
          f"{len(structured)} structured rows to training/structured_claude.jsonl")
    # A plain request stays as it is.
    plain_now = [p for _, p in pairs if p != "none"]
    for p in rng.sample(plain_now, len(plain_now) // 6):
        pairs.append((p, p))
    rng.shuffle(pairs)
    with open(a.out, "w", encoding="utf-8") as f:
        for messy, plain in pairs:
            f.write(json.dumps({"messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": messy},
                {"role": "assistant", "content": plain}]}) + "\n")
    print(f"wrote {len(pairs)} pairs to {a.out}; {len(TEMPLATES)} skills; skipped {len(skipped)} templates")
    for s in skipped:
        print("  skipped", s)


if __name__ == "__main__":
    main()
