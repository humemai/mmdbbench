"""Check the copy of the sampling kit on the laptop against the manifests of the mini's run (sha256 of every file, counts), before `make-inputs` reads it.
usage: verify_fetch.py KIT_DATA   (the folder with small/, pool/, pool_ids.tsv.gz, sizes_manifest.json, pool.sha256, insert_parts.txt, ids.sha256)
Exit 0 and a last line `FETCH PASS ...`, or 4 and `FETCH FAIL ...`."""
import hashlib
import json
import os
import sys

root = sys.argv[1]
bad = []


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(1 << 22)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


man = json.load(open(os.path.join(root, "sizes_manifest.json")))
n_small = 0
for f in man["small_files"]:
    path = os.path.join(root, f["file"])
    if not os.path.exists(path) or os.path.getsize(path) != f["bytes"] or sha(path) != f["sha256"]:
        bad.append(f["file"])
    n_small += 1
if os.path.basename(man["pool_ids"]["file"]) != "pool_ids.tsv.gz" or sha(os.path.join(root, "pool_ids.tsv.gz")) != man["pool_ids"]["sha256"]:
    bad.append("pool_ids.tsv.gz")
if sha(os.path.join(root, "pool.sha256")) != man["pool_sha256_sha256"]:
    bad.append("pool.sha256")
sums = {}
for ln in open(os.path.join(root, "pool.sha256")):
    h, _, name = ln.rstrip("\n").partition("  ")
    sums[name] = h
parts = [ln.strip() for ln in open(os.path.join(root, "insert_parts.txt")) if ln.strip()]
present = sorted(f for f in os.listdir(os.path.join(root, "pool")) if f.endswith(".jsonl.gz"))
# Extra parts are allowed (the folder may hold parts of an earlier partial copy): every listed part must be there, and every file present is checked against pool.sha256 below.
missing = sorted(set(p + ".jsonl.gz" for p in parts) - set(present))
if missing:
    bad.append(f"pool folder lacks {len(missing)} of the {len(parts)} parts in insert_parts.txt, first {missing[0]}")
for f in present:
    if sums.get(f) != sha(os.path.join(root, "pool", f)):
        bad.append("pool/" + f)
for b in bad[:20]:
    print("differs:", b)
if bad:
    print(f"FETCH FAIL {len(bad)} problems")
    sys.exit(4)
print(f"FETCH PASS small={n_small} files, pool parts={len(present)}, sha256 equal to the mini's manifests")
