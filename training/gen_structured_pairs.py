"""Training pairs for the structured interpreter (doc 19): messy request ->
{"action": ..., "what": ..., "details": ...} as compact JSON. "action" is one of a fixed list
(tools/rewrite_probe/rewrite.py ACTIONS); the tool MiniLM (models/tools-structured) reads
"<action> <what> <details>".

Same sources as gen_rewrite_pairs.py: jitmo-gendata's templates and fillers (the slot values give
"what" and "details" exactly), and the hand-written training/claude_examples/*.txt. Never reads
testset/heldout.txt except to drop requests equal or close to it.

usage: python training/gen_structured_pairs.py [--out training/structured_rewrite_train.jsonl]
"""
import argparse, json, random, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "training"))
sys.path.insert(0, str(ROOT / "tools" / "rewrite_probe"))
import gen_rewrite_pairs as g  # noqa: E402
from rewrite import ACTIONS  # noqa: E402

SKILL_IDS = ("apps.open browser.site browser.search browser.youtube_latest calc.math calc.moon calc.time_in "
             "calendar.accept calendar.decline calendar.add calendar.agenda calendar.block calendar.context "
             "calendar.free calendar.invite calendar.move chat.post files.email files.find files.move files.open "
             "files.recent files.share mail.archive_newsletters mail.draft mail.find mail.inbox mail.send "
             "mail.summarize mail.unanswered mail.urgent music.control music.play reminders.remind reminders.timer "
             "settings.place system.dnd system.lock system.radio system.screenshot system.volume web.fact "
             "web.weather whatsapp.send_file whatsapp.send_message work.event_from_email work.forward_attachment "
             "work.morning_brief work.save_attachments work.send_report").split()
ACTION_OF = dict(zip(SKILL_IDS, ACTIONS[1:]))
assert len(SKILL_IDS) == len(ACTIONS) - 1

SYSTEM = ("Say what the user wants from a Windows desktop assistant as JSON: "
          '{"action": one of the actions, or "none" if nothing fits, "what": the thing it acts on, '
          '"details": everything else they gave}. Fix spelling, translate Hindi or Hinglish, keep names, files, '
          "apps, places, times, numbers and message text exactly. Actions: " + ", ".join(ACTIONS) + ".")

# Which slot is "what", per skill; the other slots go to "details" in this order.
ORDER = ["app", "site", "query", "channel", "sum", "city2", "fact", "file", "artist", "place", "radio",
         "level", "person", "topic", "folder", "dur", "msg", "time"]
PRIMARY = {"files.share": "folder", "reminders.remind": "msg", "calendar.block": "dur", "files.move": "file"}

# Templates with no slot (or with on/off words): "what" and "details" from the plain command.
KEYWORDS = {
    "pause the music": ("pause", ""), "play the next song": ("next", ""), "play the previous song": ("previous", ""),
    "resume the music": ("resume", ""), "turn the volume up": ("up", ""), "turn the volume down": ("down", ""),
    "mute the volume": ("mute", ""), "unmute the volume": ("unmute", ""), "set the volume to {level}": ("{level}", ""),
    "turn on {radio}": ("{radio}", "on"), "turn off {radio}": ("{radio}", "off"), "toggle {radio}": ("{radio}", "toggle"),
    "turn on do not disturb": ("on", ""), "turn off do not disturb": ("off", ""),
    "turn on do not disturb for {dur}": ("on", "{dur}"), "lock the pc": ("", ""), "take a screenshot": ("", ""),
}


def answer(action, what, details):
    return json.dumps({"action": action, "what": what, "details": details}, separators=(",", ":"))


def from_template(skill, plain_t, values):
    if plain_t in KEYWORDS:
        w, d = KEYWORDS[plain_t]
        return answer(ACTION_OF[skill], g.fill(w, values), g.fill(d, values))
    keys = sorted(values, key=lambda k: ORDER.index(k) if k in ORDER else 99)
    first = PRIMARY.get(skill) if PRIMARY.get(skill) in values else (keys[0] if keys else None)
    rest = [values[k] for k in keys if k != first]
    return answer(ACTION_OF[skill], values.get(first, "") if first else "", ", ".join(rest))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "training/structured_rewrite_train.jsonl"))
    ap.add_argument("--per-skill", type=int, default=60)
    ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    heldout = {l.split("|")[2].lower() for l in open(ROOT / "testset/heldout.txt", encoding="utf-8")
               if not l.startswith("#") and l.count("|") >= 3}
    held_words = [set(re.findall(r"\w+", h)) for h in heldout]
    pairs = []
    for skill, temps in sorted(g.TEMPLATES.items()):
        if skill not in ACTION_OF:
            continue
        usable = []
        for t in temps:
            if t in g.SAME_MEANING:
                usable.append((t, g.SAME_MEANING[t]))
            else:
                m = [p for p in g.PLAIN.get(skill, []) if g.slots(p) == g.slots(t)]
                if m:
                    usable.append((t, m[0]))
        seen = set()
        for _ in range(a.per_skill * 20):
            if len(seen) >= a.per_skill or not usable:
                break
            messy_t, plain_t = rng.choice(usable)
            values = {k: rng.choice(g.FILL.get(k, ["x"])) for k in g.slots(messy_t)}
            clean = g.fill(messy_t, values)
            messy = clean if rng.random() < 0.15 else g.roughen(clean, rng)
            if messy.lower() in heldout or messy in seen:
                continue
            seen.add(messy)
            pairs.append((messy, from_template(skill, plain_t, values)))
    for _ in range(a.per_skill * 2):
        pairs.append((g.roughen(rng.choice(g.NONE_REQUESTS), rng), answer("none", "", "")))
    hand = dropped = 0
    for f in sorted((ROOT / "training/claude_examples").glob("*.txt")):
        for line in open(f, encoding="utf-8"):
            if line.startswith("#") or line.count("|") < 5:
                continue
            skill, messy, plain, action, what, details = [x.strip() for x in line.rstrip("\n").split("|")[:6]]
            w = set(re.findall(r"\w+", messy.lower()))
            if messy.lower() in heldout or any(len(w & h) / max(1, len(w | h)) >= 0.7 for h in held_words):
                dropped += 1
                continue
            if action != "none" and action not in ACTIONS:
                print("  bad action", action, "in", f.name)
                continue
            ans = answer(action, what, details) if action != "none" else answer("none", "", "")
            hand += 1
            pairs.append((messy, ans))
            for _ in range(2):
                pairs.append((g.roughen(messy, rng), ans))
    rng.shuffle(pairs)
    with open(a.out, "w", encoding="utf-8") as f:
        for messy, ans in pairs:
            f.write(json.dumps({"messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": messy},
                {"role": "assistant", "content": ans}]}) + "\n")
    print(f"wrote {len(pairs)} pairs to {a.out} ({hand} hand-written kept, {dropped} dropped near held-out)")


if __name__ == "__main__":
    main()
