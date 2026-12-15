"""How many skills hand the connector the whole sentence ({request}), and how many give it typed values?
Usage: python3 -I skill_contract.py <repo>"""
import glob, re, sys
repo = sys.argv[1]
rows = []
for f in sorted(glob.glob(f"{repo}/skills/*.yaml")):
    t = open(f, encoding="utf-8").read()
    sid = re.search(r"^id:\s*(\S+)", t, re.M).group(1)
    steps = t.split("\nsteps:")[1].split("\ncheck:")[0].split("\nundo:")[0] if "\nsteps:" in t else ""
    sentence = "{request}" in steps
    typed = bool(re.search(r"^tool:", t, re.M))
    slots = len(re.findall(r"^  \w+:\n    type:", t.split("\nslots:")[1].split("\nsteps:")[0], re.M)) if "\nslots:" in t and "slots: {}" not in t else 0
    resolved = bool(re.search(r'\{(?:contact|app|file|folder|place|message|text)[^}]*\}', steps))
    rows.append((sid, sentence, typed, slots, resolved))
n = len(rows)
print(f"skills: {n}")
print(f"  step passes the whole sentence ({{request}}): {sum(r[1] for r in rows)}")
print(f"  of those, ONLY the sentence (no resolved slot value in the step): {sum(1 for r in rows if r[1] and not r[4])}")
print(f"  have a typed `tool:` block (the model may fill values): {sum(r[2] for r in rows)}")
print(f"  pass the sentence AND have a typed block: {sum(1 for r in rows if r[1] and r[2])}")
print(f"  no sentence at all (typed or resolved values only): {sum(1 for r in rows if not r[1])}")
print("\nonly-the-sentence skills:", ", ".join(r[0] for r in rows if r[1] and not r[4]))
