"""List GGUF/ONNX/bin file sizes of Hugging Face repos (public API, no token). Usage: hf_sizes.py repo [repo...]"""
import sys, json, urllib.request
def tree(repo, path=""):
    url = f"https://huggingface.co/api/models/{repo}/tree/main" + (f"/{path}" if path else "")
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)
def walk(repo, path=""):
    for f in tree(repo, path):
        if f["type"] == "directory":
            yield from walk(repo, f["path"])
        else:
            yield f
for repo in sys.argv[1:]:
    try:
        info = json.load(urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}", timeout=30))
        lic = [t for t in info.get("tags", []) if t.startswith("license")]
        print(f"## {repo}  {lic}  downloads={info.get('downloads')}")
        for f in walk(repo):
            p = f["path"]
            if p.endswith((".gguf", ".onnx", ".bin", ".safetensors", ".onnx_data", ".mlmodelc")) and "optimizer" not in p:
                s = f.get("lfs", {}).get("size", f.get("size", 0))
                print(f"{s/1e6:9.1f} MB  {p}")
    except Exception as e:
        print(f"## {repo} ERROR {e}")
