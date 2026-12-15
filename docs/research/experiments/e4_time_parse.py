"""E4: would a Duckling-class parser (Microsoft Recognizers-Text, Python port; Duckling itself is Haskell) settle the
time phrases where our engine today asks a needless question or gets it wrong? Reference time is fixed (Mon 9 Nov 2026 10:00).
Phrases and what the engine did (from the audit report) are hand-listed; 'gold' is what a person means."""
import datetime, json
from recognizers_date_time import recognize_datetime, Culture
from recognizers_number import recognize_number
ref = datetime.datetime(2026, 11, 9, 10, 0)
# (request as typed, what the engine did today, gold meaning)
cases = [
 ("hold friday 3 to 5 so nobody books me", "asked 'for how long?'", "Fri 15:00-17:00"),
 ("push my 3pm to 4", "asked 'to when?'", "15:00 -> 16:00"),
 ("mov my 3pm meting to 5", "failed 'say move my 3pm to tomorrow'", "15:00 -> 17:00 (pm by context)"),
 ("shift tomorrow's standup an hour later", "asked 'which meeting and to when?'", "tomorrow, +1 hour"),
 ("count down 10 minutes", "asked 'when should I remind you?'", "duration 10 min (timer)"),
 ("set a tmer for 20 minuts", "asked 'when should I remind you?'", "duration 20 min (typo)"),
 ("reserve a study slot on sunday afternoon", "asked 'for how long?'", "Sun afternoon (part of day)"),
 ("reschedule the review to friday morning", "asked 'which meeting and to when?'", "Fri morning"),
 ("create a calendar entry for the client call at 2:30 on wednesday", "asked 'which time? 2:30 in the afternoon'", "Wed 14:30 (am/pm by context)"),
 ("schedule lunch with priya tomorrow at 1", "asked 'which time? 1 in the afternoon'", "tomorrow 13:00"),
 ("kal 6 baje alarm lagao", "asked 'morning or evening'", "tomorrow 06:00 (alarm)"),
 ("3 baje wali meeting ko 4 baje kar do", "asked 'what would you like to do?'", "15:00 -> 16:00"),
 ("aadhe ghante ka timer laga do", "30 minutes (correct)", "30 min"),
 ("wake me in half an hour", "10:30 today (correct)", "+30 min"),
 ("block two hours tomorrow morning for deep work", "09:00-11:00 (correct)", "tomorrow morning, 2 h"),
 ("set a 90 second timer", "1 min 30 s (correct)", "90 s"),
]
out = []
for text, engine, gold in cases:
    r = recognize_datetime(text, Culture.English, reference=ref)
    items = [dict(text=x.text, type=x.type_name, value=x.resolution.get("values", [{}])[0] if x.resolution else None) for x in r]
    out.append(dict(text=text, engine_today=engine, gold=gold, recognizers=items))
    print(f"\n{text!r}\n  engine today: {engine}\n  gold: {gold}")
    for it in items: print("  recognizers:", it["type"], repr(it["text"]), {k: v for k, v in (it["value"] or {}).items() if k in ("type", "value", "start", "end", "timex")})
    if not items: print("  recognizers: nothing")
json.dump(out, open("/exp/results/e4_time_parse.json", "w"), indent=1, ensure_ascii=False)
