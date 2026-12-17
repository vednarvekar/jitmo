"""Download exact files from Hugging Face into /models (public repos, no token).
Usage: download.py repo file [file...]   (files are repo paths; saved flat by basename)"""
import sys, os, urllib.request, time
repo, files = sys.argv[1], sys.argv[2:]
for f in files:
    dest = os.path.join("/models", os.path.basename(f))
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        print("have", dest, os.path.getsize(dest)); continue
    url = f"https://huggingface.co/{repo}/resolve/main/{f}"
    t = time.time()
    urllib.request.urlretrieve(url, dest + ".part")
    os.rename(dest + ".part", dest)
    print(f"{dest} {os.path.getsize(dest)/1e6:.1f} MB in {time.time()-t:.0f}s", flush=True)
