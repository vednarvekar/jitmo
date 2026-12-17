"""Make 20 screenshot tasks (1280x720 PNG) with the true click box, using headless Chromium.
Run inside the lvm-bench image:  python -I gen_tasks.py /out
Each page has one element with data-t; its bounding box is the ground truth.
Output: /out/NN.png, /out/tasks.json  [{id, instruction, box:[x0,y0,x1,y1], w, h}]"""
import sys, os, json, subprocess, re, html

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
CSS = """
*{box-sizing:border-box} body{margin:0;width:1280px;height:720px;font-family:'Liberation Sans',Arial,sans-serif;font-size:15px;color:#222;background:#f3f3f3;overflow:hidden;position:relative}
.title{height:34px;background:#fff;border-bottom:1px solid #ddd;display:flex;align-items:center;padding:0 12px;font-size:13px;gap:10px}
.title .sp{flex:1}.title .wb{width:46px;height:34px;display:flex;align-items:center;justify-content:center;font-size:16px}
.btn{display:inline-flex;align-items:center;justify-content:center;border:1px solid #bbb;background:#fff;border-radius:4px;padding:8px 18px;font-size:15px;margin:4px}
.pri{background:#0067c0;color:#fff;border-color:#0067c0}.dng{background:#c42b1c;color:#fff;border-color:#c42b1c}
.ico{width:36px;height:36px;border:1px solid #ccc;background:#fff;border-radius:6px;display:inline-flex;align-items:center;justify-content:center;font-size:18px;margin:3px}
.side{position:absolute;left:0;top:34px;bottom:0;width:220px;background:#e9edf3;padding:10px}
.side div{padding:9px 12px;border-radius:5px}.side .on{background:#cfe0f5}
.main{position:absolute;left:220px;top:34px;right:0;bottom:0;padding:16px}
.card{background:#fff;border:1px solid #ddd;border-radius:8px;padding:14px;margin:8px 0}
input,.inp{border:1px solid #aaa;border-radius:4px;padding:8px;background:#fff;display:inline-block;min-width:240px;color:#777}
.abs{position:absolute}.row{display:flex;align-items:center;gap:8px}
.menu{background:#fff;border:1px solid #ccc;box-shadow:0 4px 14px #0003;border-radius:6px;padding:4px;width:210px}
.menu div{padding:8px 12px}
.msg{background:#fff;border-radius:10px;padding:10px 14px;margin:8px 0;width:520px}.me{background:#d6e8ff;margin-left:300px}
"""
def win(title, body, side=None):
    s = ''
    if side:
        s = '<div class="side">' + ''.join(f'<div class="{"on" if i==0 else ""}">{html.escape(x)}</div>' for i, x in enumerate(side)) + '</div>'
    return (f'<div class="title"><b>{html.escape(title)}</b><span class="sp"></span>'
            '<span class="wb">&#x2014;</span><span class="wb">&#x25A1;</span><span class="wb" data-w="close">&#x2715;</span></div>' + s + body)
def T(inner, tag='span', cls='btn'):
    return f'<{tag} class="{cls}" data-t="1">{inner}</{tag}>'

tasks = []
def add(instr, body, target_close=False):
    tasks.append((instr, body))

# 1 chat send
add("Click the Send button.", win("Chat", '<div class="main"><div class="msg">Hi, are we still on for 3pm?</div><div class="msg me">Yes, see you then.</div><div class="abs row" style="left:236px;right:20px;bottom:16px"><span class="inp" style="flex:1">Type a message</span><span class="btn">Attach</span>'+T('Send',cls='btn pri')+'</div></div>', ["Chats","Calls","Files","Settings"]))
# 2 settings in menu (open menu)
add("Open the Settings menu item.", win("Notes", '<div class="main"><div class="card">Shopping list: milk, eggs, bread</div></div><div class="abs menu" style="left:20px;top:44px"><div>New note</div><div>Open</div><div>Save as</div>'+T('Settings','div','')+'<div>Exit</div></div>'))
# 3 close window
add("Close this window.", '<div class="title"><b>Photos</b><span class="sp"></span><span class="wb">&#x2014;</span><span class="wb">&#x25A1;</span>'+T('&#x2715;','span','wb')+'</div><div class="main" style="left:0"><div class="card">Album: Holiday 2026 (24 items)</div></div>')
# 4 submit form
add("Click Submit.", win("Sign up", '<div class="main" style="left:0"><div class="card" style="width:520px;margin:50px auto"><h2>Create account</h2><div class="inp" style="width:100%">Full name</div><br><br><div class="inp" style="width:100%">Email</div><br><br><div class="row" style="justify-content:flex-end"><span class="btn">Cancel</span>'+T('Submit',cls='btn pri')+'</div></div></div>'))
# 5 save dialog dont save
add("Click Don't save.", win("Editor", '<div class="main" style="left:0"><div class="card">Untitled.txt - modified</div></div><div class="abs card" style="left:400px;top:230px;width:480px;box-shadow:0 6px 24px #0004"><b>Do you want to save your changes?</b><p>Your changes will be lost if you do not save them.</p><div class="row" style="justify-content:flex-end"><span class="btn pri">Save</span>'+T("Don't save")+'<span class="btn">Cancel</span></div></div>'))
# 6 gear icon
add("Click the gear icon (settings).", win("Mail", '<div class="main"><div class="row"><span class="ico">&#x2709;</span><span class="ico">&#x1F50D;</span><span class="ico">&#x1F5C4;</span>'+T('&#x2699;','span','ico')+'<span class="ico">&#x1F514;</span></div><div class="card">Inbox (12)</div><div class="card">Weekly report</div></div>', ["Inbox","Sent","Drafts","Trash"]))
# 7 calculator =
btns = ['7','8','9','/','4','5','6','*','1','2','3','-','0','.','=','+']
calc = '<div class="abs card" style="left:470px;top:70px;width:340px"><div class="inp" style="width:100%;text-align:right;font-size:28px;color:#000">128</div><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:10px">'+''.join((T(b,'div','btn pri') if b=='=' else f'<div class="btn" style="margin:0;height:56px">{b}</div>') for b in btns)+'</div></div>'
add("Press the equals key.", win("Calculator", calc))
# 8 play button
add("Click Play.", win("Media", '<div class="main" style="left:0"><div class="card" style="height:330px;background:#222;color:#fff;margin:20px 120px">Now playing: Morning.mp3</div><div class="row" style="justify-content:center"><span class="ico">&#x23EE;</span>'+T('&#x25B6;','span','ico')+'<span class="ico">&#x23ED;</span><span class="ico">&#x1F500;</span></div></div>'))
# 9 new folder
add("Click New folder.", win("Files", '<div class="main"><div class="row"><span class="btn">Copy</span><span class="btn">Paste</span>'+T('New folder')+'<span class="btn dng">Delete</span></div><div class="card">Documents</div><div class="card">Downloads</div></div>', ["Home","Desktop","Documents","Downloads"]))
# 10 delete
add("Click Delete.", win("Files", '<div class="main"><div class="row"><span class="btn">Copy</span><span class="btn">Paste</span><span class="btn">New folder</span>'+T('Delete',cls='btn dng')+'</div><div class="card">report.docx</div><div class="card">budget.xlsx</div></div>', ["Home","Desktop","Documents","Downloads"]))
# 11 checkout
add("Click Checkout.", win("Shop", '<div class="main" style="left:0"><div class="card" style="width:640px;margin:30px auto">Cart: 2 items &nbsp; Total $48.00<div class="row" style="margin-top:16px;justify-content:space-between"><span class="btn">Continue shopping</span>'+T('Checkout',cls='btn pri')+'</div></div></div>'))
# 12 address bar
add("Click the address bar.", '<div class="title" style="height:48px;gap:8px"><span class="ico">&#x2190;</span><span class="ico">&#x2192;</span><span class="ico">&#x21BB;</span>'+T('https://example.com/news','span','inp')+'<span class="ico">&#x2606;</span></div><div class="main" style="left:0;top:48px"><div class="card">Top stories</div></div>')
# 13 login sign in
add("Click Sign in.", win("Welcome", '<div class="main" style="left:0"><div class="card" style="width:380px;margin:80px auto"><h2>Sign in</h2><div class="inp" style="width:100%">Username</div><br><br><div class="inp" style="width:100%">Password</div><br><br>'+T('Sign in','div','btn pri')+'<div style="text-align:center;color:#06c">Forgot password?</div></div></div>'))
# 14 add task
add("Click Add task.", win("To-do", '<div class="main"><div class="row"><span class="inp" style="flex:1">What needs doing?</span>'+T('Add task',cls='btn pri')+'</div><div class="card">&#x2610; Call dentist</div><div class="card">&#x2610; Pay rent</div></div>', ["Today","Upcoming","Done"]))
# 15 bold in toolbar
add("Click the Bold button.", win("Document", '<div class="row" style="padding:8px 14px;background:#fff;border-bottom:1px solid #ddd;margin-top:0"><span class="btn" style="margin:0">Paragraph</span>'+T('<b>B</b>','span','ico')+'<span class="ico"><i>I</i></span><span class="ico"><u>U</u></span><span class="ico">&#x2261;</span></div><div class="card" style="margin:20px 80px">Meeting notes ...</div>'))
# 16 dismiss notification
add("Dismiss the notification.", win("Desktop", '<div class="abs card" style="right:20px;bottom:20px;width:340px;box-shadow:0 6px 24px #0004"><div class="row"><b style="flex:1">Update available</b>'+T('&#x2715;','span','ico')+'</div>A new version is ready to install.<div class="row" style="margin-top:8px"><span class="btn pri">Restart now</span><span class="btn">Later</span></div></div>'))
# 17 tab: second tab
add("Switch to the Inbox tab.", '<div class="title" style="height:40px;gap:4px"><span class="btn" style="margin:0;background:#e8e8e8">Search</span>'+T('Inbox','span','btn')+'<span class="btn" style="margin:0">Calendar</span><span class="btn" style="margin:0">+</span></div><div class="main" style="left:0;top:40px"><div class="card">Search results</div></div>')
# 18 checkbox agree
add("Tick the 'I agree' checkbox.", win("Installer", '<div class="main" style="left:0"><div class="card" style="width:560px;margin:60px auto">Licence terms ...<div class="row" style="margin-top:20px">'+T('&#x2610;','span','ico')+'I agree to the terms</div><div class="row" style="justify-content:flex-end"><span class="btn">Back</span><span class="btn pri">Install</span></div></div></div>'))
# 19 reply, among several
add("Click Reply on the first message.", win("Mail", '<div class="main">'+'<div class="card">From Sam: Lunch tomorrow?<div class="row">'+T('Reply')+'<span class="btn">Forward</span></div></div><div class="card">From Priya: Invoice attached<div class="row"><span class="btn">Reply</span><span class="btn">Forward</span></div></div><div class="card">From Alex: See you<div class="row"><span class="btn">Reply</span><span class="btn">Forward</span></div></div></div>', ["Inbox","Sent","Drafts"]))
# 20 volume slider mute (small icon, bottom-right tray)
add("Click the volume icon in the taskbar.", '<div class="abs" style="left:0;right:0;bottom:0;height:48px;background:#1f2937;color:#fff;display:flex;align-items:center;padding:0 12px;gap:14px"><span>&#x229E;</span><span class="sp" style="flex:1"></span><span>ENG</span><span>&#x1F4F6;</span>'+T('&#x1F50A;','span','')+'<span>&#x1F50B;</span><span>10:42<br>17/12/2026</span></div><div class="main" style="left:0"><div class="card">Desktop</div></div>')

JS = """<script>addEventListener('load',()=>{const e=document.querySelector('[data-t]');const r=e.getBoundingClientRect();
const p=document.createElement('pre');p.id='bbox';p.style.display='none';p.textContent=JSON.stringify([r.left,r.top,r.right,r.bottom]);document.body.appendChild(p)})</script>"""
out = []
for i, (instr, body) in enumerate(tasks, 1):
    page = f'<!doctype html><meta charset=utf-8><style>{CSS}</style><body>{body}{JS}</body>'
    hp = f'{OUT}/{i:02d}.html'
    open(hp, 'w').write(page)
    base = ['chromium', '--headless', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--window-size=1280,720']
    dom = subprocess.run(base + ['--virtual-time-budget=1500', '--dump-dom', 'file://' + hp], capture_output=True, text=True).stdout
    m = re.search(r'<pre id="bbox"[^>]*>([^<]*)</pre>', dom)
    box = [round(float(v)) for v in json.loads(html.unescape(m.group(1)))]
    subprocess.run(base + ['--screenshot=' + f'{OUT}/{i:02d}.png', 'file://' + hp], capture_output=True)
    out.append({'id': i, 'instruction': instr, 'box': box, 'w': 1280, 'h': 720})
    print(i, instr, box)
json.dump(out, open(f'{OUT}/tasks.json', 'w'), indent=1)
