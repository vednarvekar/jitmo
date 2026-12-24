"""Make UI-Automation-style element lists (no screenshot) for the 20 tasks, from the HTML pages.
Run in lvm-bench:  python -I gen_elements.py /ev/tasks
Writes tasks/elements.json: {id: {"target": name, "base": [{role,name,group}...], "target_index": i}} (the page's own elements
in DOM order) and tasks/lists_{30,80,200}.json with the final padded lists (distractors from 'other windows' and the taskbar).
Real Windows UIA trees are messier: deeper, duplicate names, empty names, custom controls, and thousands of nodes."""
import json, os, re, subprocess, sys, html, random

D = sys.argv[1]
JS = r"""<script>addEventListener('load',()=>{
const G={'✉':'Mail','🔍':'Search','🗄':'Archive','⚙':'Settings','🔔':'Notifications','⏮':'Previous','▶':'Play','⏭':'Next','🔀':'Shuffle',
'←':'Back','→':'Forward','↻':'Refresh','☆':'Bookmark this page','≡':'Align','✕':'Close','—':'Minimize','□':'Maximize','🔊':'Volume','📶':'Network','🔋':'Battery','⊞':'Start'};
const out=[];const seen=new Set();
function grp(e){ if(e.closest('.title'))return 'TitleBar'; if(e.closest('.side'))return 'Sidebar'; if(e.closest('.menu'))return 'Menu';
 const c=e.closest('.abs.card'); if(c){const b=c.querySelector('b'); return b?'Dialog:'+b.innerText.trim():'Window';}
 if(e.closest('.abs')&&getComputedStyle(e.closest('.abs')).backgroundColor==='rgb(31, 41, 55)')return 'Taskbar'; return 'Window';}
function nameOf(e){ let t=(e.innerText||'').trim().split('\n')[0]; const k=t.replace(/\uFE0F/g,'');
 if(e.classList.contains('ico')||e.classList.contains('wb')||e.dataset.t&&k.length<=2||G[k]){ if(G[k])return G[k]; if(k==='☐')return (e.parentElement.innerText||'').replace('☐','').trim(); if(k==='B')return 'Bold'; if(k==='I')return 'Italic'; if(k==='U')return 'Underline'; }
 return t.slice(0,48);}
function role(e,n){ if(e.closest('.menu'))return 'MenuItem'; if(e.closest('.side'))return 'ListItem'; if(e.classList.contains('inp'))return 'Edit';
 if(n==='I agree to the terms')return 'CheckBox'; if(e.closest('.title')&&e.classList.contains('btn'))return 'TabItem'; if(e.matches('.card,.msg,h2,.title b'))return 'Text'; return 'Button';}
const sel='.title b,.btn,.ico,.inp,.wb,.side>div,.menu>div,.card,.msg,h2,[data-t],.abs>span';
document.querySelectorAll(sel).forEach(e=>{ if(seen.has(e))return; seen.add(e); const n=nameOf(e); if(!n)return;
 if(e.matches('.card')&&e.querySelector('.btn,.ico,.inp'))return; // container cards: their children are listed instead
 const r=e.getBoundingClientRect(); out.push({role:role(e,n),name:n,group:grp(e),target:e.hasAttribute('data-t'),box:[r.left,r.top,r.right,r.bottom].map(Math.round)});});
const p=document.createElement('pre');p.id='els';p.style.display='none';p.textContent=JSON.stringify(out);document.body.appendChild(p)})</script>"""

tasks = json.load(open(f'{D}/tasks.json'))
base = {}
for t in tasks:
    page = open(f"{D}/{t['id']:02d}.html").read().replace('</body>', JS + '</body>')
    tmp = f"/tmp/el_{t['id']}.html"; open(tmp, 'w').write(page)
    dom = subprocess.run(['chromium', '--headless', '--no-sandbox', '--disable-gpu', '--window-size=1280,720',
                          '--virtual-time-budget=1500', '--dump-dom', 'file://' + tmp], capture_output=True, text=True).stdout
    m = re.search(r'<pre id="els"[^>]*>([^<]*)</pre>', dom)
    els = json.loads(html.unescape(m.group(1)))
    # the page's own 'bbox' pre is not an element; keep only elements with a name
    ti = [i for i, e in enumerate(els) if e['target']]
    assert len(ti) == 1, (t['id'], ti)
    base[t['id']] = dict(instruction=t['instruction'], target=els[ti[0]]['name'], target_index=ti[0], base=els)
    print(t['id'], len(els), 'elements, target =', els[ti[0]]['name'], els[ti[0]]['group'])
json.dump(base, open(f'{D}/elements.json', 'w'), indent=1)

# ---- distractor pool (other windows, taskbar, menus): plausible names, roles, groups
verbs = ['New', 'Open', 'Save', 'Print', 'Export', 'Import', 'Share', 'Rename', 'Move', 'Pin', 'Sort', 'Filter', 'Zoom', 'Find', 'Add', 'Remove', 'Copy', 'Cut']
nouns = ['file', 'folder', 'tab', 'window', 'note', 'message', 'album', 'playlist', 'contact', 'event', 'image', 'page', 'link', 'column', 'row']
fixed = ['File', 'Edit', 'View', 'Help', 'Tools', 'Window', 'History', 'Bookmarks', 'Extensions', 'Profile', 'Downloads', 'Recent', 'Favorites', 'Quick access',
         'This PC', 'Network', 'Recycle Bin', 'Properties', 'Options', 'Preferences', 'About', 'Feedback', 'Sign out', 'Account', 'Notifications', 'Sync', 'Undo', 'Redo',
         'Select all', 'Paste special', 'Find next', 'Replace', 'Full screen', 'Zoom in', 'Zoom out', 'Reset zoom', 'Developer tools', 'Task view', 'Search', 'Widgets', 'Weather', 'Language',
         'Battery saver', 'Bluetooth', 'Wi-Fi', 'Airplane mode', 'Night light', 'Focus assist', 'Brightness', 'Show hidden icons', 'Action center', 'Show desktop']
apps = ['Chrome', 'File Explorer', 'Word', 'Excel', 'Teams', 'Outlook', 'Spotify', 'Terminal', 'Notepad', 'Paint', 'Calendar', 'Photos', 'Store', 'Slack', 'Zoom']
pool = []
for v in verbs:
    for n in nouns: pool.append(('MenuItem' if random.Random(v + n).random() < .5 else 'Button', f'{v} {n}', 'Window:Other'))
for f in fixed: pool.append(('Button' if random.Random(f).random() < .6 else 'MenuItem', f, 'Window:Other'))
for a in apps: pool.append(('Button', a, 'Taskbar'))
for a in apps: pool.append(('Button', f'{a} - 2 windows', 'Taskbar'))
def make(tid, N, seed=7):
    b = base[tid]; rnd = random.Random(seed * 1000 + tid + N)
    names = {e['name'].lower() for e in b['base']}
    cand = [p for p in pool if p[1].lower() not in names]; rnd.shuffle(cand)
    k = N - len(b['base']); assert k >= 0 and k <= len(cand), (tid, N, len(cand))
    ds = [dict(role=r, name=n, group=g, target=False) for r, n, g in cand[:k]]
    nb = int(k * .25)            # a quarter come before the foreground window (other window above in the tree)
    lst = ds[:nb] + b['base'] + ds[nb:]
    return dict(id=tid, n=len(lst), target_index=next(i for i, e in enumerate(lst) if e['target']),
                items=[dict(role=e['role'], name=e['name'], group=e['group']) for e in lst])
for N in (30, 80, 200):
    json.dump([make(t['id'], N) for t in tasks], open(f'{D}/lists_{N}.json', 'w'))
print('pool', len(pool))
