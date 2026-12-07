"""STAND-IN for the comparator rerun's dense second-pass files (they were not pulled to the laptop). Args: TREE IN. No file removal.

Copies the old comparator overlay files of every arm whose version moved and puts the version fields of that arm's NEW l3d row into them, then
merges them over the landing's small dense overlay. The latencies stay the old ones: never a result."""
import json
import sys
from pathlib import Path

tree, work = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(tree / "experiments"))
import land_stage  # noqa: E402

res = tree / "experiments/results"
src = res / "dense_mp5_small_a3a5d1245"
dst = work / "cmp/dense_mp5_small_a3a5d1245"
dst.mkdir(parents=True, exist_ok=True)
VERSIONS = {"arango": (("3.12.12", "3.12.14"),), "duckvss": (("1.5.6", "2.0.1"),), "ladybug": (("0.22.0", "0.22.3"),),
            "mongo": (("9.0.4", "9.0.8"), ("1.70.5", "1.79.1")), "pgvector": (("18.6", "18.7"),), "qdrant": (("1.20.0", "1.20.2"),),
            "redis": (("8.10.2", "8.12.0"),)}
new = {}
for line in open(work / "cmp_rows.jsonl"):
    r = json.loads(line)
    if r["lane"] == "l3d" and r["scale"] == "small" and not r.get("error"):
        new[r["backend"]] = r
FIELDS = ("lib_version", "driver_version", "image", "server_image", "engine_version", "backend_version")
moved, arms = [], set()
for f in sorted(src.glob("mp_*_b*.json")):
    arm = f.name[len("mp_"):f.name.rindex("_b")]
    entries = json.loads(f.read_text())
    row = new.get(entries[0]["backend"])
    if arm.startswith(("fp32", "arcsrv")) or row is None:
        continue
    changed = {k for e in entries for k in FIELDS if k in e and row.get(k) is not None and e[k] != row[k]}
    if not changed:
        continue
    for e in entries:
        for k in FIELDS:
            if k in e and row.get(k) is not None:
                e[k] = row[k]
    text = json.dumps(entries)
    for old, fresh in VERSIONS.get(arm, ()):  # lib_version is a composite string the new rows do not carry
        text = text.replace(old, fresh)
    (dst / f.name).write_text(text)
    arms.add(arm)
    moved.append((arm, tuple(sorted(changed))))
print("stand-in comparator overlay files", len(moved), sorted(set(moved)))
land_stage.apply_overlay_merge([f"cmp:a3a5d1245:{work / 'cmp'}"], [f"{a}@existing" for a in sorted(arms)], "c0ffee261", large_pin="a3a5d1245")
