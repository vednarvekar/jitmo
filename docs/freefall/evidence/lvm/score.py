"""Re-score click answers from results/*.json with a STRICT parser and a LENIENT one.
strict: the answer must contain scalar "x" and "y" numbers (JSON, quoted or not) or click(x, y) / (x, y) pair in the first brace/bracket group;
        lists such as "x": [630, 423] count as malformed = miss.
lenient: first two numbers anywhere in the text (what bench_vlm.py used live; this column is the live 'hit' flag, not re-parsed).
Prints a table and writes results/quality_summary.json.   python -I score.py /ev/results"""
import json, re, sys, glob, os
d = sys.argv[1]
NUM = r'(-?\d+(?:\.\d+)?)'
def strict(text):
    mx = re.search(r'"x"\s*:\s*"?' + NUM + r'"?\s*[,}\n\r]', text); my = re.search(r'"y"\s*:\s*"?' + NUM + r'"?\s*[,}\n\r]', text)
    if mx and my: return float(mx.group(1)), float(my.group(1))
    m = re.search(r'(?:click|point|tap)?\s*\(\s*(?:start_box=.?\()?' + NUM + r'\s*,\s*' + NUM + r'\s*\)', text)
    if m: return float(m.group(1)), float(m.group(2))
    m = re.search(r'\[\s*' + NUM + r'\s*,\s*' + NUM + r'\s*\]', text)
    if m and '"x"' not in text: return float(m.group(1)), float(m.group(2))
    return None
def lenient(text):
    n = re.findall(NUM, text)
    return (float(n[0]), float(n[1])) if len(n) >= 2 else None
out = {}
for f in sorted(glob.glob(d + '/*.json')):
    r = json.load(open(f))
    if 'quality' not in r or 'quality_image_size' not in r: continue
    qw, qh = (int(v) for v in r['quality_image_size'].split('x'))
    for pk, q in r['quality'].items():
        res = {}
        for mode, fn in (('strict', strict), ('lenient', lenient)):
            hits = 0
            for row in q['rows']:
                p = fn(row['raw'])
                if p is None: continue
                x, y = (p[0] / 1000 * 1280, p[1] / 1000 * 720) if pk == 'norm' else (p[0] / qw * 1280, p[1] / qh * 720)
                x0, y0, x1, y1 = row['box']; hits += x0 <= x <= x1 and y0 <= y <= y1
            res[mode] = hits if mode == 'strict' else sum(row['hit'] for row in q['rows'])
        out[f"{r['name']}|{pk}|{r['quality_image_size']}"] = res
        print(f"{r['name']:14s} prompt={pk:4s} size={r['quality_image_size']:9s} strict {res['strict']:2d}/20  lenient {res['lenient']:2d}/20")
json.dump(out, open(d + '/quality_summary.json', 'w'), indent=1)
