"""List requests whose verdict changed between two audit reports (same corpus line order)."""
import sys
sys.path.insert(0, "/exp")
from score_audit import load
a, b = load(sys.argv[1]), load(sys.argv[2])
better = worse = 0
for x, y in zip(a, b):
    if (x["verdict"] == "pass") != (y["verdict"] == "pass"):
        better += y["verdict"] == "pass"; worse += x["verdict"] == "pass"
        print(("FIXED  " if y["verdict"] == "pass" else "BROKE  ") + f"[{x['kind']}] {x['text']!r} -> {y['text']!r}")
print("fixed", better, "broke", worse)
