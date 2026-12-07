"""Check the sampling kits on the mini against their own manifests (sha256 of every file, counts) before `make-inputs` reads them. Read only.
usage: verify_inputs.py SMALL_ROOT POOL_ROOT   (SMALL_ROOT: small/, pool_ids.tsv.gz, sizes_manifest.json; POOL_ROOT: pool/, pool.sha256)
Exit 0 and a last line `INPUTS PASS ...`, or 4 and `INPUTS FAIL ...`."""
import hashlib
import json
import os
import sys

small_root, pool_root = sys.argv[1], sys.argv[2]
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


man = json.load(open(os.path.join(small_root, "sizes_manifest.json")))
n_small = 0
for f in man["small_files"]:
    path = os.path.join(small_root, f["file"])
    if not os.path.exists(path) or os.path.getsize(path) != f["bytes"] or sha(path) != f["sha256"]:
        bad.append(f["file"])
    n_small += 1
if os.path.basename(man["pool_ids"]["file"]) != "pool_ids.tsv.gz" or sha(os.path.join(small_root, "pool_ids.tsv.gz")) != man["pool_ids"]["sha256"]:
    bad.append("pool_ids.tsv.gz")
if sha(os.path.join(pool_root, "pool.sha256")) != man["pool_sha256_sha256"]:
    bad.append("pool.sha256")
sums = {}
for ln in open(os.path.join(pool_root, "pool.sha256")):
    h, _, name = ln.rstrip("\n").partition("  ")
    sums[name] = h
present = sorted(f for f in os.listdir(os.path.join(small_root, "pool")) if f.endswith(".jsonl.gz"))
if sorted(sums) != present:
    bad.append(f"pool folder has {len(present)} parts, pool.sha256 lists {len(sums)}")
for f in present:
    if sums.get(f) != sha(os.path.join(small_root, "pool", f)):
        bad.append("pool/" + f)
for b in bad[:20]:
    print("differs:", b)
if bad:
    print(f"INPUTS FAIL {len(bad)} problems")
    sys.exit(4)
print(f"INPUTS PASS small={n_small} files, pool parts={len(present)}, sha256 equal to the manifests")
