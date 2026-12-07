"""post_10847.py: the #10847 verification comment from the four cell.out files (base 021c7c61ed vs merge 482cf6fe24, JDK 21 and 25); nothing typed."""
import json, re
from pathlib import Path
O = Path(__file__).resolve().parent / "out"
cells = [("021c7c61ed", "base", 21), ("021c7c61ed", "base", 25), ("482cf6fe24", "merge", 21), ("482cf6fe24", "merge", 25)]
def get(sha, role, jdk):
    t = (O / f"pq-{role}-{sha}-jdk{jdk}" / "cell.out").read_text()
    m = re.search(r"trained=(\w+).*?vectors_encoded=(\d+) of (\d+) pq_s=([\d.]+) rebuild_s=([\d.]+) codebook_same_object=(\w+).*?recall10 ([\d.]+) -> ([\d.]+)", t)
    assert m and "CHECK ok   rebuild seen and finished" in t, (sha, jdk)
    return dict(trained=m[1], enc=int(m[2]), n=int(m[3]), pq=float(m[4]), rb=float(m[5]), same=m[6], r0=m[7], r1=m[8])
cfg = json.loads(next(l for l in (O / "pq-merge-482cf6fe24-jdk21" / "n100000-PRODUCT-p6-r1.log").read_text().splitlines() if '"phase": "config"' in l).split(" ", 1)[1])
rb = json.loads(next(l for l in (O / "pq-merge-482cf6fe24-jdk21" / "n100000-PRODUCT-p6-r1.log").read_text().splitlines() if '"phase": "rebuild"' in l).split(" ", 1)[1])
rows = "\n".join(f"| `{s}` ({r}) | {j} | {'retrained' if d['trained']=='true' else 'kept'} | {d['enc']:,} of {d['n']:,} | {d['pq']:.3f} s | {d['rb']:.2f} s | {d['r0']} -> {d['r1']} |" for s, r, j in cells for d in [get(s, r, j)])
print(f"""Verified on the merge of #10904 (`482cf6fe24`) against its parent (`021c7c61ed`), JDK 21 and 25: {cfg['n']:,} vectors, {cfg['dim']}-d, `PRODUCT`, {cfg['parallelism_requested']} build threads; then {rb['log_entries_deleted']:,} deletes and {rb['log_accumulated_mutations'] - rb['log_entries_deleted']:,} inserts ({rb['log_accumulated_mutations']:,} mutations, the threshold) trigger a full rebuild of the {rb['log_entries_active']:,} live vectors. One untimed run per cell, so the times are indicative; the codebook and code counts are the verification.

| commit | JDK | codebook at the rebuild | vectors encoded | PQ step | rebuild | recall@10 before -> after |
|---|---:|---|---:|---:|---:|---|
{rows}

On the merge the rebuild keeps the codebook (the same object) and encodes only the vectors added since the last build; the parent retrains and re-encodes all of them. Recall is unchanged within run-to-run noise. Thanks for the fix.""")
