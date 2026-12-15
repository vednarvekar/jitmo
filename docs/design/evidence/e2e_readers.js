// Node version (Docker was down): MiniLM vs Gemma tool choice, and Gemma's what/details vs the value checks, on the e2e set
// (the only set where every request has a Gemma reading). Usage: node e2e_readers.js <sandbox-design-dir> <repo>
const fs = require('fs'); const [d, repo] = process.argv.slice(2);
const src = fs.readFileSync(`${repo}/crates/llm/src/structured.rs`, 'utf8').split('pub const ACTIONS')[1].split('];')[0];
const ACT = Object.fromEntries([...src.matchAll(/\("([^"]+)",\s*"([a-z0-9_.]+)"\)/g)].map(m => [m[1], m[2]]));
const lines = fs.readFileSync(`${d}/sets/e2e.txt`, 'utf8').split('\n'); const cases = {};
lines.forEach((s, i) => { if (!s.trim() || s.startsWith('#')) return; const p = s.split('|'); if (p.length >= 4) cases[i + 1] = { input: p[2], expect: p[3], kind: p[1] }; });
const tr = {}; fs.readFileSync(`${d}/trace/e2e.jsonl`, 'utf8').trim().split('\n').forEach(l => { const x = JSON.parse(l); tr[x.line] = x; });
const gem = {}; for (const sub of ['gemma', 'gemma_pass', 'gemma_pass2']) { try { fs.readFileSync(`${d}/${sub}/e2e.jsonl`, 'utf8').trim().split('\n').forEach(l => { const r = JSON.parse(l); if (r.reply) gem[r.line] = r; }); } catch (e) {} }
const cls = {}; JSON.parse(fs.readFileSync(`${d}/classified/classified.json`, 'utf8')).filter(r => r.set === 'e2e').forEach(r => cls[r.line] = r);
const t = { n: 0, minilm: 0, gemma: 0, either: 0, both: 0, sure: 0, sureWrong: 0 }; const v = { n: 0, eng: 0, gem: 0, gonly: 0, eonly: 0 }; const gonlyRows = [];
for (const [ln, c] of Object.entries(cases)) {
  const alts = c.expect.split(';')[0].split(/ or |\//).map(s => s.trim()); const w = alts.filter(a => a.startsWith('run:')).map(a => a.slice(4));
  const g = gem[ln]; if (!g) continue; let j = {}; try { j = JSON.parse(g.reply); } catch (e) {}
  const gs = j.action === 'none' ? null : ACT[j.action]; const m = tr[ln].top3[0] && tr[ln].top3[0][0]; const s = tr[ln].top3[0] ? tr[ln].top3[0][1] : 0;
  if (w.length) { t.n++; const a = w.includes(m), b = w.includes(gs); t.minilm += a; t.gemma += b; t.either += a || b; t.both += a && b; if (s >= .95 && tr[ln].decision === 'RUN') { t.sure++; t.sureWrong += !a; } }
  const needles = c.expect.split(';').slice(1).map(x => x.trim().match(/^(?:arg=\w+|url)~(.+)$/)).filter(Boolean).map(x => x[1].toLowerCase());
  if (needles.length) { v.n++; const blob = ((j.what || '') + ' ' + (j.details || '')).toLowerCase().replace(/%20/g, ' '); const has = needles.every(x => blob.includes(x.replace(/\+/g, ' '))); const eng = cls[ln].pass_gemma; v.eng += eng; v.gem += has; v.gonly += !eng && has; v.eonly += eng && !has; if (!eng && has) gonlyRows.push(`${c.input} | ${j.action} / ${j.what} / ${j.details}`); }
}
console.log('e2e requests that should run a tool:', t.n, JSON.stringify(t));
console.log('requests with a value check:', JSON.stringify(v));
console.log('engine fails, Gemma reading holds the value:\n  ' + gonlyRows.join('\n  '));
