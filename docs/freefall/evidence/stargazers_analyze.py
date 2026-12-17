"""Summarise the stargazer dump (no login names are printed). Usage: python stargazers_analyze.py stargazers.json"""
import json, sys, re, statistics as st
from collections import Counter
from datetime import datetime, timezone

raw = open(sys.argv[1], encoding="utf-8").read()
# gh --paginate prints one JSON object per page, back to back
dec, i, pages = json.JSONDecoder(), 0, []
while i < len(raw):
    while i < len(raw) and raw[i].isspace(): i += 1
    if i >= len(raw): break
    obj, i = dec.raw_decode(raw, i); pages.append(obj)
edges = [e for p in pages for e in p["data"]["repository"]["stargazers"]["edges"]]
P = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
print("pages", len(pages), "stars", len(edges))
rows = []
for e in edges:
    n = e["node"]
    if not n: continue
    rows.append((P(e["starredAt"]), P(n["createdAt"]), n["followers"]["totalCount"], n["repositories"]["totalCount"], n["login"]))
rows.sort()
t0 = rows[0][0]
print("first star", rows[0][0], "last star", rows[-1][0])
# stars per hour
by_hour = Counter(r[0].strftime("%Y-%m-%d %H:00") for r in rows)
print("\nstars per hour (top 8, busiest):")
for h, c in by_hour.most_common(8): print("  ", h, c)
byday = Counter(r[0].strftime("%Y-%m-%d") for r in rows)
print("stars per day:", dict(sorted(byday.items())))
ages = [(r[0] - r[1]).days for r in rows]  # account age at the time of the star
def pct(xs, q): xs = sorted(xs); return xs[min(len(xs)-1, int(q*len(xs)))]
print("\naccount age at star time (days): p5 %d p25 %d median %d p75 %d" % tuple(pct(ages, q) for q in (.05,.25,.5,.75)))
for lim in (1, 7, 30, 90, 365):
    print("  accounts younger than %3d days: %5d (%.1f%%)" % (lim, sum(a < lim for a in ages), 100*sum(a < lim for a in ages)/len(ages)))
made_after = sum(r[1] >= datetime(2026,12,1,tzinfo=timezone.utc) for r in rows)
print("  accounts created in Dec 2026:", made_after, "(%.1f%%)" % (100*made_after/len(rows)))
fol = [r[2] for r in rows]; rep = [r[3] for r in rows]
print("\nfollowers: median %d, zero followers %.1f%%, >=100 followers %.1f%%" % (st.median(fol), 100*sum(f==0 for f in fol)/len(fol), 100*sum(f>=100 for f in fol)/len(fol)))
print("public repos: median %d, zero repos %.1f%%" % (st.median(rep), 100*sum(r==0 for r in rep)/len(rep)))
ghost = sum(1 for r in rows if r[2]==0 and r[3]==0)
print("zero followers AND zero repos: %d (%.1f%%)" % (ghost, 100*ghost/len(rows)))
# by 4 equal slices of time order: do the profiles change as the repo gets popular?
q = len(rows)//4
print("\nby quarter of the star sequence (median age days / zero-follower %% / zero-repo %% / young<30d %%):")
for k in range(4):
    s = rows[k*q:(k+1)*q if k<3 else len(rows)]
    a = [(x[0]-x[1]).days for x in s]
    print("  Q%d %s..%s  age %d  zero-fol %.1f  zero-repo %.1f  young %.1f" % (k+1, s[0][0].strftime("%m-%d %H:%M"), s[-1][0].strftime("%m-%d %H:%M"), st.median(a),
          100*sum(x[2]==0 for x in s)/len(s), 100*sum(x[3]==0 for x in s)/len(s), 100*sum(v<30 for v in a)/len(a)))
# login-name patterns typical for bot farms: name + 6+ digits
pat = sum(bool(re.search(r"\d{6,}$", r[4])) for r in rows)
print("\nlogins ending in 6+ digits: %d (%.1f%%)" % (pat, 100*pat/len(rows)))
# many accounts created the same day with the same star hour?
cr = Counter(r[1].strftime("%Y-%m-%d") for r in rows if r[1] >= datetime(2026,10,1,tzinfo=timezone.utc))
print("most common creation days among accounts made since 2026-10-01:", cr.most_common(5))
