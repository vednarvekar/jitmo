"""E6: how much of a request is known before Enter? Run the shipped MiniLM head on every word-prefix of
each request (the user is still typing) and ask: from which point on does the pick stay the same and
equal the final pick? Then convert 'characters still to type' into time under two typing speeds.
The typing speeds are ASSUMPTIONS (the Dhakal 136M-keystroke page gave no average); the pick is measured."""
import sys, json
import numpy as np
sys.path.insert(0, "/exp")
from common import *
skills = load_skills(); sets = all_sets(skills)
A = Mini(SB / "models/minilm_tools"); classes = A.classes; cidx = {c: i for i, c in enumerate(classes)}
cases = [(t, g, k) for n in ("heldout", "messy_typo", "messy24") for t, g, k, _ in sets[n]]
res = []
for t, g, k in cases:
    words = t.split()
    probs = [A.probs(" ".join(words[:i])) for i in range(1, len(words) + 1)]
    final = probs[-1]; fi = int(final.argmax())
    tops = [int(p.argmax()) for p in probs]
    # earliest word-prefix after which the pick never changes and its prob >= 0.8 (a "stable, sure" point)
    stable = None
    for i in range(len(words)):
        if all(tops[j] == fi for j in range(i, len(words))) and probs[i][fi] >= 0.8:
            stable = i; break
    chars_total = len(t)
    chars_at_stable = len(" ".join(words[:stable + 1])) if stable is not None else chars_total
    res.append(dict(text=t, gold=g, kind=k, final_right=(classes[fi] == g), words=len(words), chars=chars_total,
                    stable_word=stable, chars_left=chars_total - chars_at_stable, final_p=float(final[fi])))
n = len(res)
sure = [r for r in res if r["final_p"] >= 0.8 and r["final_right"]]
early = [r for r in sure if r["stable_word"] is not None and r["chars_left"] > 0]
out = dict(n=n, avg_chars=float(np.mean([r["chars"] for r in res])), median_chars=float(np.median([r["chars"] for r in res])),
           final_right=sum(r["final_right"] for r in res), sure_and_right=len(sure),
           sure_and_right_with_early_stable_point=len(early),
           median_chars_left_when_early=float(np.median([r["chars_left"] for r in early])) if early else 0,
           share_of_chars_left_when_early=float(np.mean([r["chars_left"] / r["chars"] for r in early])) if early else 0)
for wpm in (20, 40):
    ms_per_char = 60000 / (wpm * 5)
    out[f"typing_ms_per_char_{wpm}wpm"] = ms_per_char
    out[f"median_ms_of_typing_left_when_pick_is_sure_{wpm}wpm"] = out["median_chars_left_when_early"] * ms_per_char
    out[f"median_total_typing_ms_{wpm}wpm"] = out["median_chars"] * ms_per_char
print(json.dumps(out, indent=1))
# how often is a pick that is sure at a prefix later WRONG (the cost of starting early)?
flip = 0; seen = 0
for t, g, k in cases:
    words = t.split()
    for i in range(1, len(words)):
        p = A.probs(" ".join(words[:i]))
        if p.max() >= 0.9 and classes[int(p.argmax())] != "OUT":
            seen += 1; flip += classes[int(p.argmax())] != g
out["sure_prefix_events"] = seen; out["sure_prefix_events_where_pick_differs_from_gold"] = flip
json.dump(dict(summary=out, rows=res), open("/exp/results/e6_early_start.json", "w"), indent=1)
print("prefix >=0.9 sure events", seen, "of which differ from gold", flip)
