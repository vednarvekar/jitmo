// English-only recount of: cleanup effect, keyword rule, MiniLM calibration, MiniLM vs Gemma (e2e), Gemma value hit (e2e).
// Needs english_rows.json from english_only.js. Usage: node english_effects.js <sandbox-design-dir>
const fs = require('fs'); const d = process.argv[2];
const en = new Set(JSON.parse(fs.readFileSync(`${d}/classified/english_rows.json`, 'utf8')).map(r => r.set + ':' + r.line));
const SETS = { heldout: 'testset/heldout.txt', vision_corpus: 'testset/vision_corpus.txt', audit_corpus: 'testset/audit_corpus.txt', messy_typo: 'testset/messy_typo.txt', e2e: null };
const repo = process.argv[3] || '.';
const src = fs.readFileSync(`${repo}/crates/llm/src/structured.rs`, 'utf8').split('pub const ACTIONS')[1].split('];')[0];
const ACT = Object.fromEntries([...src.matchAll(/\("([^"]+)",\s*"([a-z0-9_.]+)"\)/g)].map(m => [m[1], m[2]]));
const wants = e => e.split(';')[0].split(/ or |\//).map(s => s.trim()).filter(a => a.startsWith('run:')).map(a => a.slice(4));
const gem = (s) => { const g = {}; for (const sub of ['gemma', 'gemma_pass', 'gemma_pass2']) for (const fn of fs.readdirSync(`${d}/${sub}`).filter(f => f.startsWith(s))) fs.readFileSync(`${d}/${sub}/${fn}`, 'utf8').trim().split('\n').filter(Boolean).forEach(l => { const r = JSON.parse(l); if (r.reply) g[r.line] = r; }); return g; };
const cx = {}, kw = {}, buckets = [[.95, 1.01], [.8, .95], [.5, .8], [.3, .5], [0, .3]], agg = buckets.map(() => [0, 0]);
const add = (o, k) => o[k] = (o[k] || 0) + 1; let n = 0, changedN = 0; const ex = { hurt: [], helped: [] };
const e2e = { n: 0, mini: 0, gem: 0, either: 0, both: 0 }, val = { n: 0, eng: 0, gem: 0, gOnly: 0 };
for (const [s, p] of Object.entries(SETS)) {
  const cases = {}; fs.readFileSync(p ? `${repo}/${p}` : `${d}/sets/e2e.txt`, 'utf8').split('\n').forEach((l, i) => { if (!l.trim() || l.startsWith('#')) return; const q = l.split('|'); if (q.length >= 4) cases[i + 1] = { input: q[2], expect: q[3] }; });
  const g = s === 'e2e' ? gem('e2e') : {}; const cls = s === 'e2e' ? Object.fromEntries(JSON.parse(fs.readFileSync(`${d}/classified/classified.json`, 'utf8')).filter(r => r.set === 'e2e').map(r => [r.line, r])) : {};
  for (const l of fs.readFileSync(`${d}/trace/${s}.jsonl`, 'utf8').trim().split('\n')) {
    const t = JSON.parse(l); if (!en.has(s + ':' + t.line)) continue; const c = cases[t.line]; const w = wants(c.expect); if (!w.length) continue; n++;
    const raw = t.raw_top3[0] && t.raw_top3[0][0], nrm = t.top3[0] && t.top3[0][0], sc = t.top3[0] ? t.top3[0][1] : 0;
    if (t.norm.toLowerCase().trim() !== t.said.toLowerCase().trim()) { changedN++; const k = (w.includes(raw) ? 'raw right' : 'raw wrong') + ' / ' + (w.includes(nrm) ? 'cleaned right' : 'cleaned wrong'); add(cx, k); if (k === 'raw wrong / cleaned right') ex.helped.push(t.said + ' -> ' + t.norm); if (k === 'raw right / cleaned wrong') ex.hurt.push(t.said + ' -> ' + t.norm); }
    if (t.direct) { add(kw, 'fired'); if (w.includes(t.direct)) { add(kw, 'right'); if (!w.includes(nrm)) add(kw, 'rescued a wrong MiniLM'); else add(kw, 'MiniLM also right'); } else { add(kw, 'wrong'); if (w.includes(nrm)) add(kw, 'overruled a right MiniLM'); } }
    buckets.forEach((b, i) => { if (sc >= b[0] && sc < b[1]) { agg[i][0]++; agg[i][1] += w.includes(nrm); } });
    if (s === 'e2e' && g[t.line]) { let j = {}; try { j = JSON.parse(g[t.line].reply); } catch (e) {} const gs = j.action === 'none' ? null : ACT[j.action]; const a = w.includes(nrm), b = w.includes(gs); e2e.n++; e2e.mini += a; e2e.gem += b; e2e.either += a || b; e2e.both += a && b; }
  }
  if (s === 'e2e') for (const [ln, c] of Object.entries(cases)) { if (!en.has('e2e:' + ln) || !g[ln]) continue; const nd = c.expect.split(';').slice(1).map(x => x.trim().match(/^(?:arg=\w+|url)~(.+)$/)).filter(Boolean).map(x => x[1].toLowerCase()); if (!nd.length) continue; let j = {}; try { j = JSON.parse(g[ln].reply); } catch (e) {} const blob = ((j.what || '') + ' ' + (j.details || '')).toLowerCase().replace(/%20/g, ' '); const has = nd.every(x => blob.includes(x.replace(/\+/g, ' '))); val.n++; val.eng += cls[ln].pass_gemma; val.gem += has; val.gOnly += !cls[ln].pass_gemma && has; }
}
console.log('English requests that should run a tool:', n, '; text changed by cleanup:', changedN); console.log('cleanup (MiniLM top tool raw vs cleaned):', JSON.stringify(cx)); console.log('hurt:', ex.hurt, '\nhelped (first 12):', ex.helped.slice(0, 12));
console.log('keyword rule:', JSON.stringify(kw)); console.log('MiniLM calibration:'); buckets.forEach((b, i) => console.log(`  ${b[0]}-${Math.min(b[1], 1)}: ${agg[i][0]} requests, right ${agg[i][1]} (${(100 * agg[i][1] / Math.max(agg[i][0], 1)).toFixed(0)}%)`));
console.log('e2e English tool choice:', JSON.stringify(e2e), `MiniLM ${(100 * e2e.mini / e2e.n).toFixed(1)}% Gemma ${(100 * e2e.gem / e2e.n).toFixed(1)}% either ${(100 * e2e.either / e2e.n).toFixed(1)}%`);
console.log('e2e English value-checked:', JSON.stringify(val));
