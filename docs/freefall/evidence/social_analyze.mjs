// Usage: node social_analyze.mjs <dir with events.tsv and forks.tsv>
// Looks up account age / followers / repos for ALL recent stargazers (events) and a random sample of fork owners
// through `gh api graphql` (read only, public data), and prints a summary without any login names.
import fs from "node:fs"; import { execFileSync } from "node:child_process";
const dir = process.argv[2];
const rd = f => fs.readFileSync(`${dir}/${f}`, "utf8").trim().split("\n").map(l => l.split("\t"));
const events = rd("events.tsv"), forks = rd("forks.tsv");
const watchers = [...new Set(events.filter(e => e[0] === "WatchEvent").map(e => e[2]))];
let seed = 12345; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
const sample = (a, n) => { const b = [...a]; for (let i = b.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [b[i], b[j]] = [b[j], b[i]]; } return b.slice(0, n); };
const forkOwners = forks.map(f => f[0]);
const forkSample = sample(forkOwners, 600);
const prof = {};
function lookup(logins) {
  for (let i = 0; i < logins.length; i += 50) {
    const chunk = logins.slice(i, i + 50);
    const q = "query{" + chunk.map((l, k) => `u${k}: user(login: ${JSON.stringify(l)}) { login createdAt followers { totalCount } repositories { totalCount } }`).join(" ") + "}";
    let out; try { out = execFileSync("gh", ["api", "graphql", "-f", `query=${q}`], { encoding: "utf8", maxBuffer: 1 << 26 }); } catch (e) { out = e.stdout || "{}"; }
    const d = JSON.parse(out).data || {};
    for (const k in d) if (d[k]) prof[d[k].login] = { created: new Date(d[k].createdAt), fol: d[k].followers.totalCount, rep: d[k].repositories.totalCount };
  }
}
lookup(watchers); lookup(forkSample);
const now = new Date("2026-12-17T16:00:00Z");
const med = a => { a = [...a].sort((x, y) => x - y); return a.length ? a[Math.floor(a.length / 2)] : NaN; };
function summarize(name, logins) {
  const ps = logins.map(l => prof[l]).filter(Boolean);
  const age = ps.map(p => (now - p.created) / 864e5);
  const pct = f => (100 * ps.filter(f).length / ps.length).toFixed(1);
  console.log(`\n${name}: n=${ps.length} profiles found of ${logins.length}`);
  console.log(`  account age days: median ${med(age).toFixed(0)}; younger than 30 d ${pct(p => (now - p.created) / 864e5 < 30)}%; younger than 90 d ${pct(p => (now - p.created) / 864e5 < 90)}%; younger than 1 yr ${pct(p => (now - p.created) / 864e5 < 365)}%`);
  console.log(`  followers: median ${med(ps.map(p => p.fol))}; zero followers ${pct(p => p.fol === 0)}%; >=50 followers ${pct(p => p.fol >= 50)}%`);
  console.log(`  public repos: median ${med(ps.map(p => p.rep))}; zero repos ${pct(p => p.rep === 0)}%; both zero followers and zero repos ${pct(p => p.rep === 0 && p.fol === 0)}%`);
  console.log(`  created in Dec 2026: ${pct(p => p.created >= new Date("2026-12-01"))}%; created 2025 or earlier: ${pct(p => p.created < new Date("2026-01-01"))}%`);
}
summarize("RECENT STARGAZERS (last ~300 events, unique)", watchers);
summarize("FORK OWNERS (random 600 of all)", forkSample);
// star rate from events
const ws = events.filter(e => e[0] === "WatchEvent").map(e => new Date(e[1])).sort((a, b) => a - b);
console.log(`\nStar events in the last 300 events: ${ws.length} between ${ws[0].toISOString()} and ${ws.at(-1).toISOString()} = ${(ws.length / ((ws.at(-1) - ws[0]) / 6e4)).toFixed(1)} stars/minute`);
// forks
const fk = forks.map(f => ({ c: new Date(f[1]), p: new Date(f[2]), s: +f[3], size: +f[4] }));
const noPush = fk.filter(f => f.p - f.c < 60e3 * 5).length;   // pushed_at within 5 min of creation = untouched fork
const days = {}; fk.forEach(f => { const d = f.c.toISOString().slice(0, 10); days[d] = (days[d] || 0) + 1; });
console.log(`\nForks: ${fk.length}. Per day: ${JSON.stringify(days)}`);
console.log(`Forks whose pushed_at is within 5 min of creation (plain fork, nothing added): ${(100 * noPush / fk.length).toFixed(1)}%`);
console.log(`Forks with their own stars: ${fk.filter(f => f.s > 0).length}`);
