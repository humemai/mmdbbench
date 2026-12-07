#!/usr/bin/env python3
"""List the remote files with sizes and LFS sha256, compare with the stage and with SHA256SUMS, download 3 small files and compare.
Run: verify_remote.py REPO_ID STAGE_DIR RESULTS_DIR. The last line is VERIFY_OK or VERIFY_FAIL."""
import hashlib, os, sys
from huggingface_hub import HfApi, hf_hub_download

R, ST, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
api = HfApi()
info = api.dataset_info(R)
print("private:", info.private)
remote = {}
for e in api.list_repo_tree(R, repo_type="dataset", recursive=True):
    if hasattr(e, "size") and e.path != ".gitattributes":
        remote[e.path] = (e.size, e.lfs.sha256 if getattr(e, "lfs", None) else None)
local = {}
for root, dirs, files in os.walk(ST):
    dirs[:] = [d for d in dirs if d != ".cache"]
    for n in files:
        p = os.path.join(root, n)
        local[os.path.relpath(p, ST)] = os.path.getsize(p)
sums = {}
for ln in open(f"{ST}/SHA256SUMS"):
    h, n = ln.split(None, 1)
    sums[n.strip()] = h
missing = sorted(set(local) - set(remote))
extra = sorted(set(remote) - set(local))
badsize = [p for p in local if p in remote and remote[p][0] != local[p]]
badsha = [p for p, h in sums.items() if p not in remote or remote[p][1] != h]
print("remote files:", len(remote), "local files:", len(local))
print("missing remote:", len(missing), missing[:5], "extra remote:", len(extra), extra[:5])
print("size mismatches:", len(badsize), "LFS sha256 mismatches vs SHA256SUMS:", len(badsha), "of", len(sums))
with open(f"{OUT}/remote_files.tsv", "w") as f:
    f.write("path\tsize\tlfs_sha256\n")
    for p in sorted(remote):
        f.write(f"{p}\t{remote[p][0]}\t{remote[p][1] or ''}\n")
d = os.path.join(OUT, "dl")
os.makedirs(d, exist_ok=True)
bad_dl = 0
for p in ("ids/ids_small.txt.gz", "SHA256SUMS", "README.md"):
    q = hf_hub_download(R, p, repo_type="dataset", local_dir=d)
    h1 = hashlib.sha256(open(q, "rb").read()).hexdigest()
    h2 = hashlib.sha256(open(os.path.join(ST, p), "rb").read()).hexdigest()
    print("download", p, "sha256 equal to the stage file:", h1 == h2, "equals SHA256SUMS:", sums[p] == h1 if p in sums else "n/a")
    bad_dl += h1 != h2 or (p in sums and sums[p] != h1)
print("total remote bytes:", sum(v[0] for v in remote.values()))
ok = not missing and not badsize and not badsha and not bad_dl
print("VERIFY_OK" if ok else "VERIFY_FAIL")
sys.exit(0 if ok else 4)
