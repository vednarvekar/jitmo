"""Tool-encoder training rows from two public intent datasets (doc 19): many ways people say a
request, and many requests no tool covers.

  MASSIVE (Amazon, CC BY 4.0), en-US: 60 assistant intents.  CLINC150 "plus" (CC BY 3.0): 150
  intents plus out-of-scope questions.  Downloaded as parquet from HuggingFace into --data.

Each source intent maps to one of our skills, to OUT (no tool fits: the engine declines), or is
left out when it could be either (alarms, "what time is it", radio). Never reads
testset/heldout.txt except to drop requests equal or close to it.

usage: python training/gen_encoder_public.py --data C:/V/jitmo-sandbox/data [--out training/encoder_public.jsonl]
"""
import argparse, glob, json, random, re
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]

# MASSIVE intent -> label. A callable picks by the slots in annot_utt ("[place_name : london]").
def has(slot):
    return lambda annot: f"[{slot} :" in annot

MASSIVE = {
    "weather_query": "web.weather",
    "audio_volume_up": "system.volume", "audio_volume_down": "system.volume",
    "audio_volume_mute": "system.volume", "audio_volume_other": "system.volume",
    "play_music": "music.play",
    "email_sendemail": "mail.send",
    "email_query": lambda a: "mail.find" if has("person")(a) or has("relation")(a) else "mail.inbox",
    "calendar_set": lambda a: "reminders.remind" if re.search(r"\bremind", a) else "calendar.add",
    "calendar_query": "calendar.agenda",
    "datetime_convert": "calc.time_in",
    "datetime_query": lambda a: "calc.time_in" if has("place_name")(a) or has("timezone")(a) else None,
    "qa_factoid": "web.fact", "qa_definition": "web.fact",
    "qa_maths": "calc.math",
    # nothing in jitmo does these
    "general_quirky": "OUT", "general_joke": "OUT", "general_greet": "OUT",
    "cooking_recipe": "OUT", "cooking_query": "OUT", "takeaway_order": "OUT", "takeaway_query": "OUT",
    "transport_ticket": "OUT", "transport_taxi": "OUT", "transport_traffic": "OUT", "transport_query": "OUT",
    "recommendation_events": "OUT", "recommendation_locations": "OUT", "recommendation_movies": "OUT",
    "iot_hue_lightchange": "OUT", "iot_hue_lightup": "OUT", "iot_hue_lightdim": "OUT", "iot_hue_lightoff": "OUT",
    "iot_hue_lighton": "OUT", "iot_wemo_on": "OUT", "iot_wemo_off": "OUT", "iot_cleaning": "OUT", "iot_coffee": "OUT",
    "lists_createoradd": "OUT", "lists_query": "OUT", "lists_remove": "OUT",
    "email_addcontact": "OUT", "email_querycontact": "OUT", "social_post": "OUT", "social_query": "OUT",
    "music_likeness": "OUT", "music_dislikeness": "OUT", "play_game": "OUT", "play_audiobook": "OUT",
    "news_query": "OUT",
}

CLINC = {
    "weather": "web.weather", "timezone": "calc.time_in", "calendar": "calendar.agenda",
    "meeting_schedule": "calendar.agenda", "schedule_meeting": "calendar.invite",
    "timer": "reminders.timer", "reminder_update": "reminders.remind", "calculator": "calc.math",
    "measurement_conversion": "calc.math", "definition": "web.fact", "play_music": "music.play",
    "next_song": "music.control", "change_volume": "system.volume",
}
CLINC_IN_DOUBT = {"time", "date", "reminder", "alarm", "text", "what_song", "distance", "current_location",
                  "next_holiday", "exchange_rate", "nutrition_info", "calories", "fun_fact", "calendar_update",
                  "spelling", "directions", "traffic", "how_busy"}


FACTLIKE = re.compile(r"(who|what|when|where|which|how (many|much|old|far|tall|long|big))\b")


def names(f):
    md = json.loads(pq.read_schema(f).metadata[b"huggingface"])
    return md["info"]["features"]["intent"]["names"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="C:/V/jitmo-sandbox/data")
    ap.add_argument("--out", default=str(ROOT / "training/encoder_public.jsonl"))
    ap.add_argument("--per-skill-intent", type=int, default=250, help="cap per (source intent, skill)")
    ap.add_argument("--per-out-intent", type=int, default=25, help="cap per source intent mapped to OUT")
    ap.add_argument("--seed", type=int, default=3)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    heldout = {l.split("|")[2].lower() for l in open(ROOT / "testset/heldout.txt", encoding="utf-8")
               if not l.startswith("#") and l.count("|") >= 3}
    held_words = [set(re.findall(r"\w+", h)) for h in heldout]

    buckets = {}
    files = glob.glob(f"{a.data}/massive/en-US/*/*.parquet")
    mn = names(files[0])
    for f in files:
        for utt, annot, intent in pd.read_parquet(f)[["utt", "annot_utt", "intent"]].itertuples(index=False):
            rule = MASSIVE.get(mn[intent])
            label = rule(annot) if callable(rule) else rule
            if label:
                buckets.setdefault(("massive", mn[intent], label), []).append(utt)
    files = glob.glob(f"{a.data}/clinc/plus/*.parquet")
    cn = names(files[0])
    for f in files:
        for text, intent in pd.read_parquet(f)[["text", "intent"]].itertuples(index=False):
            name = cn[intent]
            if name in CLINC_IN_DOUBT:
                continue
            label = CLINC.get(name, "OUT")  # every other CLINC intent (banking, travel, chit-chat, oos) has no tool
            cap_key = ("clinc", name, label)
            buckets.setdefault(cap_key, []).append(text)

    rows, dropped, seen = [], 0, set()
    for (src, intent, label), texts in sorted(buckets.items()):
        rng.shuffle(texts)
        cap = a.per_out_intent * (8 if intent == "oos" else 1) if label == "OUT" else a.per_skill_intent
        n = 0
        for t in texts:
            t = t.strip()
            if n >= cap or not t or t.lower() in seen:
                continue
            w = set(re.findall(r"\w+", t.lower()))
            if t.lower() in heldout or any(len(w & h) / max(1, len(w | h)) >= 0.7 for h in held_words):
                dropped += 1
                continue
            # Open questions in the catch-all intents are often plain facts web.fact answers.
            if label == "OUT" and intent in ("oos", "general_quirky") and FACTLIKE.match(t.lower()):
                continue
            seen.add(t.lower())
            rows.append({"text": t, "label": label, "src": f"{src}:{intent}"})
            n += 1
    with open(a.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    counts = {}
    for r in rows:
        counts[r["label"]] = counts.get(r["label"], 0) + 1
    print(f"wrote {len(rows)} rows to {a.out}; {dropped} dropped near held-out")
    print(", ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main()
