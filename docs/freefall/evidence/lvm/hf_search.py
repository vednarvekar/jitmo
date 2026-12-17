"""Search Hugging Face model names (public API). Usage: hf_search.py term [term...]"""
import sys, json, urllib.request, urllib.parse
for t in sys.argv[1:]:
    u = "https://huggingface.co/api/models?limit=8&sort=downloads&search=" + urllib.parse.quote(t)
    try:
        for m in json.load(urllib.request.urlopen(u, timeout=30)):
            print(f"{t!r}: {m['id']} downloads={m.get('downloads')}")
    except Exception as e:
        print(t, "ERROR", e)
