"""Landing rehearsal inputs for a scratch tree, with STAND-INS and no file removal. Never run on a real checkout.

Args: TREE DRESS CMP CRATE OUT. TREE: the scratch mmdbbench worktree (its experiments/results holds the 11-15 store). DRESS: the extracted
dress archive. CMP: the pulled comparator claims. CRATE: the pulled CrateDB transaction claims. OUT: a folder that does not hold these files yet.
Same logic as the 11-27 stand-in scripts, writing only into new directories."""
import collections
import datetime as dt
import glob
import json
import re
import shutil
import sys
from pathlib import Path

tree, dress_dir, cmp_dir, crate_dir, out = (Path(a) for a in sys.argv[1:6])
exp = tree / "experiments"
res = exp / "results"
sys.path.insert(0, str(exp))
import size_classes as SC  # noqa: E402

P, Q = "c0ffee261", "d00d00261"  # made-up 26.12.1 pin and native image commit
P40, Q40 = P + "0" * 31, Q + "0" * 31
OLD40, NAT40 = "a3a5d124572608412aa187f9c4b290e071699473", "0f3bb2238c3cfc79c4a1c2cf2d8c5e36489652c0"
FIVE = {"l3s", "l4", "lifecycle", "restart", "e4"}


def relabel(text):
    for a, b in ((OLD40, P40), (NAT40, Q40), ("a3a5d1245", P), ("26.11.1", "26.12.1")):
        text = text.replace(a, b)
    return text


def read(path):
    return [json.loads(line) for line in open(path) if line.strip()]


def shifted(row, **delta):
    row = dict(row)
    row["ts_utc"] = (dt.datetime.fromisoformat(row["ts_utc"]) + dt.timedelta(**delta)).isoformat()
    return row


def with_rep(row, rep):
    c = shifted(row, seconds=rep)
    c["rep"] = rep
    # the repetition may be followed by a class suffix (..._r2_strict): replace the number only
    c["run_id"], n = re.subn(r"_r\d+(?=_|$)", f"_r{rep}", str(row.get("run_id", "")))
    assert n == 1, row.get("run_id")
    return c


def write(path, rows):
    assert not path.exists(), path
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


# 1. comparator rows: measured rounds, plus copies for the repetitions that were not pulled
files = sorted(glob.glob(str(cmp_dir / "s*-*/results/runs_page_a3a5d1245_2611_s*.jsonl")))
files += sorted(glob.glob(str(crate_dir / "s*-crateoltp/results/runs_page_a3a5d1245_2611_s*.jsonl")))
cmp_rows = [r for f in files for r in read(f)]


def cell(r):
    return (r["backend"], r["lane"], r["scale"], r["workload"], r.get("durability_class"), r.get("arcadedb_http_client"), r.get("gav"),
            r.get("backend_arm"))


by_cell = collections.defaultdict(dict)
for r in cmp_rows:
    by_cell[cell(r)][int(r["rep"])] = r
extra = []
for reps in by_cell.values():
    if 1 in reps and reps[1].get("error"):
        continue
    clean = [n for n in sorted(reps) if not reps[n].get("error")]
    for n in (2, 3):
        if clean and n not in reps:
            extra.append(with_rep(reps[clean[-1]], n))
out.mkdir(parents=True, exist_ok=True)
write(out / "cmp_rows.jsonl", cmp_rows + extra)
print("comparator claim files", len(files), "measured rows", len(cmp_rows), "stand-in rows", len(extra))

# 2. ArcadeDB rows: the store's small rows relabelled, and the dress rows of the five other lanes with stand-in reps 2 and 3
dress = [r for b in ("jvm", "native") for r in read(dress_dir / f"wt/{b}/experiments/results/runs_page_a3a5d1245_2611.jsonl")]
real = [r for r in dress if r["lane"] in FIVE]
five = real + [with_rep(r, n) for r in real if not r.get("error") for n in (2, 3)]
store = read(res / "runs.jsonl")
old = [r for r in store if str(r.get("backend", "")).startswith("arcadedb") and SC.row_size_class(r) == "small"
       and str(r.get("engine_commit", "")).startswith("a3a5d1245")]
new = [json.loads(relabel(json.dumps(shifted(r, days=30)))) for r in old] + [json.loads(relabel(json.dumps(r))) for r in five]
# The 26.11.1 native dense embedded rows carry no addHierarchy stamp (#31). The harness writes the value AND its source on a new row, and
# F15 refuses a value without a source, so the stand-ins get both.
stamped = 0
for r in new:
    if (r["lane"] == "l3d" and r["backend"] == "arcadedb_dense_embedded" and r.get("engine_backend") == "native"
            and r.get("arcadedb_add_hierarchy") is None):
        r["arcadedb_add_hierarchy"], r["arcadedb_add_hierarchy_source"] = True, "schema.json"
        stamped += 1
print("native dense embedded stand-in stamps", stamped)
write(out / "split_rows.jsonl", new)
print("relabelled old small ArcadeDB rows", len(old), "dress five-lane rows", len(real), "failed", sum(bool(r.get("error")) for r in real),
      "with stand-ins", len(five))

# 3. overlays, all into directories that do not exist yet
shutil.copytree(res / "dense_mp5_small_a3a5d1245", out / "old/dense_mp5_small_a3a5d1245")
nd = out / f"new/dense_mp5_small_{P}"
nd.mkdir(parents=True)
for f in sorted((res / "dense_mp5_small_a3a5d1245").glob("mp_*.json")):
    if f.name.startswith(("mp_fp32_", "mp_arcsrv_")):
        (nd / f.name).write_text(relabel(f.read_text()))
print("dense small files for the new pin", len(list(nd.iterdir())))
sp = res / f"sparse_mp_{P}"
sp.mkdir()
for b in ("jvm", "native"):
    for f in sorted((dress_dir / f"wt/{b}/experiments/results/sparse_mp_a3a5d1245_2611").glob("sp_*.json")):
        target = sp / relabel(f.name)
        assert not target.exists(), target
        target.write_text(relabel(f.read_text()))
e4 = res / f"e4decomp_{P}"
e4.mkdir()
one = dress_dir / "wt/jvm/experiments/results/e4decomp_a3a5d1245/decomp3m_a3a5d1245_rep1.json"
d = json.loads(relabel(one.read_text()))
for n in (1, 2, 3):
    c = dict(d)
    if "rep" in c:
        c["rep"] = n
    (e4 / relabel(one.name).replace("rep1", f"rep{n}")).write_text(json.dumps(c))
print("sparse overlay files", len(list(sp.iterdir())), "e4 files", len(list(e4.iterdir())))

# 4. the two registry files the landing pull request changes
q = exp / "engine_commit_equiv.json"
eq = json.loads(q.read_text())
assert "26.12.1" not in eq
eq["26.12.1"] = dict(eq["26.11.1"], pin=P40, equivalent=[Q40], evidence="MADE UP FOR A SCRATCH REHEARSAL")
q.write_text(json.dumps(eq, indent=2) + "\n")
s = exp / "page_status.json"
t = s.read_text()
before = json.loads(t)
for key, value in (("small_release", "26.12.1"), ("rerun_state", "landed")):
    a = f'"{key}": "{before[key]}"'
    assert t.count(a) == 1, a
    t = t.replace(a, f'"{key}": "{value}"')
s.write_text(t)
print("page_status", before["small_release"], before["rerun_state"], "-> 26.12.1 landed")
