// English-first view (owner's order 15 Dec): drop every Hinglish request, recount. No Docker needed.
// Usage: node english_only.js <sandbox-design-dir> <repo>
const fs = require('fs'); const [d, repo] = process.argv.slice(2);
const HI = /\b(kholo|khol|karo|kar|karna|kardo|krdo|do|de|dena|ka|ke|ki|ko|mein|me|par|pe|hai|hain|hoga|hogi|kya|kab|kitna|kitne|kaisa|bhai|yaar|zara|na|aur|jodo|dhundo|bhej|bhejo|sunao|bajao|chalao|chalu|lagao|laga|bolo|likh|dikhao|batao|gaana|gaane|baje|kal|aaj|parso|subah|shaam|raat|mausam|barish|awaaz|band|naya|nayi|wali|wala|mera|meri|mujhe|abhi|nikalega|kahan|kisne|banaya|tha|kaunsi|accha|koi|aaya|papa|mummy|mat|ghante|ghanta|yaad|dila|dilana|lo|lagado|karwao|kijiye|kholiye|jao|ho|gaya|nikal|sound|tak)\b/i;
const STRONG = /\b(kholo|khol|karo|kardo|krdo|dena|mein|hai|hain|hoga|hogi|kya|kab|kitna|kitne|kaisa|bhai|yaar|zara|jodo|dhundo|bhej|bhejo|sunao|bajao|chalao|chalu|lagao|bolo|dikhao|batao|gaana|gaane|baje|parso|subah|shaam|mausam|barish|awaaz|nikalega|kahan|kisne|banaya|kaunsi|accha|aaya|mummy|mat|ghante|yaad|dilana|kholiye|kijiye|wali|wala|mera|meri|mujhe|abhi|nayi|naya|nikal|gaya)\b/i;
const rows = JSON.parse(fs.readFileSync(`${d}/classified/classified.json`, 'utf8'));
const tr = {}; for (const s of ['heldout', 'vision_corpus', 'audit_corpus', 'messy_typo', 'e2e']) fs.readFileSync(`${d}/trace/${s}.jsonl`, 'utf8').trim().split('\n').forEach(l => { const x = JSON.parse(l); tr[s + ':' + x.line] = x; });
const isHi = r => r.kind === 'hinglish' || tr[r.set + ':' + r.line].hinglish !== null || STRONG.test(r.input) || (/\b(ka|ke|ki|ko|pe|ho|lo)\b/i.test(r.input) && HI.test(r.input.replace(/\b(ka|ke|ki|ko|pe|ho|lo)\b/ig, '')));
const en = rows.filter(r => !isHi(r)); const hi = rows.filter(isHi);
console.log(`all ${rows.length}; Hinglish ${hi.length} (set aside); English ${en.length}`);
const T = (a, f) => a.filter(f).length;
console.log('English only: pass rules+MiniLM', T(en, r => r.pass_rules), 'with Gemma', T(en, r => r.pass_gemma), 'wrong ran rules', T(en, r => r.wrong_ran_rules), 'with Gemma', T(en, r => r.wrong_ran));
const sets = ['heldout', 'vision_corpus', 'audit_corpus', 'messy_typo', 'e2e'];
for (const s of sets) { const a = en.filter(r => r.set === s); console.log(`  ${s}: ${a.length} req, rules ${T(a, r => r.pass_rules)}, gemma ${T(a, r => r.pass_gemma)}, wrong ran ${T(a, r => r.wrong_ran_rules)}->${T(a, r => r.wrong_ran)}`); }
const L = ['cleanup', 'keyword', 'minilm', 'agree', 'gemma', 'slot', 'connector', 'protocol', 'outofscope', 'missing', 'output', 'world', 'test'];
const f = en.filter(r => !r.pass_gemma); console.log('English failures', f.length);
for (const c of L) console.log(' ', c.padEnd(11), f.filter(r => r.class === c).length, '(ran something:', f.filter(r => r.class === c && r.wrong_ran).length + ')');
// stub.send artefact among English minilm failures
let stub = 0; f.filter(r => r.class === 'minilm').forEach(r => { const t = tr[r.set + ':' + r.line]; if (t.top3[0] && t.top3[0][0] === 'stub.send') stub++; }); console.log('  of English minilm rows, stub.send artefact:', stub);
const real = f.filter(r => !['world', 'missing', 'output', 'test'].includes(r.class)).filter(r => !(r.class === 'minilm' && tr[r.set + ':' + r.line].top3[0][0] === 'stub.send'));
const post = real.filter(r => ['slot', 'connector', 'protocol'].includes(r.class)).length, tool = real.filter(r => ['keyword', 'minilm', 'agree', 'gemma', 'cleanup'].includes(r.class)).length, oos = real.filter(r => r.class === 'outofscope').length;
console.log(`engine faults (English): ${real.length}: after right tool ${post}, tool choice ${tool}, nothing-fits ${oos}`);
const by = {}; real.filter(r => ['slot', 'connector', 'protocol'].includes(r.class)).forEach(r => { const k = (r.expect.match(/run:([a-z_.]+)/) || [0, r.skill])[1]; by[k] = (by[k] || 0) + 1; }); console.log('post-tool by skill', JSON.stringify(Object.entries(by).sort((a, b) => b[1] - a[1]).slice(0, 12)));
console.log('plain/natural/clean/worker/student kinds failing:', JSON.stringify(Object.entries(f.reduce((o, r) => (o[r.kind] = (o[r.kind] || 0) + 1, o), {})).sort((a, b) => b[1] - a[1])));
console.log('kinds in English set:', JSON.stringify(Object.entries(en.reduce((o, r) => (o[r.kind] = (o[r.kind] || 0) + 1, o), {})).sort((a, b) => b[1] - a[1])));
// examples
for (const c of ['slot', 'connector', 'protocol', 'minilm', 'gemma', 'outofscope', 'keyword']) { console.log('\n' + c + ':'); real.filter(r => r.class === c).slice(0, 9).forEach(r => console.log('   ', r.set.slice(0, 5), '|', r.kind, '|', r.input.slice(0, 50), '|', r.what.slice(0, 80))); }
console.log('\nHinglish rows that the audit counts failing:', hi.filter(r => !r.pass_gemma).length, 'of', hi.length);
fs.writeFileSync(`${d}/classified/english_rows.json`, JSON.stringify(en.map(r => ({ set: r.set, line: r.line, pass_gemma: r.pass_gemma, pass_rules: r.pass_rules, class: r.class || null, kind: r.kind }))));
