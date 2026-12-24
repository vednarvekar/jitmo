"""Download exact files from Hugging Face into /models (public repos, no token), with resume and retries.
Usage: download.py repo file [file...]   (files are repo paths; saved flat by basename)"""
import sys, os, urllib.request, time
repo, files = sys.argv[1], sys.argv[2:]
for f in files:
    dest = os.path.join("/models", os.path.basename(f))
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        print("have", dest, os.path.getsize(dest)); continue
    url = f"https://huggingface.co/{repo}/resolve/main/{f}"
    t = time.time()
    for attempt in range(30):
        have = os.path.getsize(dest + ".part") if os.path.exists(dest + ".part") else 0
        req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(dest + ".part", "ab" if have else "wb") as out:
                if have and r.status != 206: out.seek(0); out.truncate(); have = 0
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    out.write(b)
            break
        except Exception as e:
            print("retry", attempt, type(e).__name__, e, flush=True); time.sleep(5)
    os.rename(dest + ".part", dest)
    print(f"{dest} {os.path.getsize(dest)/1e6:.1f} MB in {time.time()-t:.0f}s", flush=True)
