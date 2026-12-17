"""Check every pin in scripts/brain-lock-windows.txt (and brain-lock.txt) against PyPI: does the version exist, and is each
locked hash one of the sha256 digests PyPI lists for that release? Also prints upload dates (new or odd packages).
Runs in a container WITH network, reads the repo read-only. No Freefall code is imported or run."""
import json, re, sys, urllib.request, concurrent.futures as cf
def parse(path):
    pk, cur = {}, None
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s;\\]+)", line)
        if m: cur = (m.group(1).lower().replace("_", "-"), m.group(2)); pk[cur] = set(); continue
        h = re.search(r"--hash=sha256:([0-9a-f]{64})", line)
        if h and cur: pk[cur].add(h.group(1))
    return pk
def look(item):
    (name, ver), hashes = item
    try:
        d = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{ver}/json", timeout=30))
    except Exception as e:
        return name, ver, "NOT-ON-PYPI " + str(e)[:60], None
    have = {u["digests"]["sha256"] for u in d["urls"]}
    up = min(u["upload_time"] for u in d["urls"]) if d["urls"] else "?"
    missing = hashes - have
    return name, ver, ("OK" if not missing else f"HASH-NOT-ON-PYPI x{len(missing)}"), up[:10]
bad = 0
for f in sys.argv[1:]:
    pk = parse(f)
    print(f"== {f}: {len(pk)} pinned packages, {sum(len(v) for v in pk.values())} hashes")
    with cf.ThreadPoolExecutor(8) as ex: res = list(ex.map(look, pk.items()))
    ok = sum(r[2] == "OK" for r in res)
    print(f"   verified against PyPI: {ok}/{len(res)}")
    for r in res:
        if r[2] != "OK": bad += 1; print("   PROBLEM", r)
    young = sorted((r for r in res if r[3]), key=lambda r: r[3])[-6:]
    print("   most recent uploads:", [(r[0], r[1], r[3]) for r in young])
sys.exit(1 if bad else 0)
