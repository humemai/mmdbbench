"""Rehearsal only: relabel the 26.11.1 ArcadeDB inputs to a made-up 26.12.1 pin, in scratch. Args: WORKTREE SCRATCH."""
import datetime as dt, json, shutil, sys
from pathlib import Path
D, S = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(D / "experiments"))
import size_classes as SC
P, Q = "c0ffee261", "d00d00261"
P40, Q40 = P + "0" * 31, Q + "0" * 31
OLD40, NAT40 = "a3a5d124572608412aa187f9c4b290e071699473", "0f3bb2238c3cfc79c4a1c2cf2d8c5e36489652c0"
def relabel(text):
    for a, b in ((OLD40, P40), (NAT40, Q40), ("a3a5d1245", P), ("26.11.1", "26.12.1")):
        text = text.replace(a, b)
    return text
res = D / "experiments/results"
def later(r):
    r = dict(r); r["ts_utc"] = (dt.datetime.fromisoformat(r["ts_utc"]) + dt.timedelta(days=30)).isoformat(); return r
store = [json.loads(l) for l in open(res / "runs.jsonl") if l.strip()]
old = [r for r in store if str(r.get("backend", "")).startswith("arcadedb") and SC.row_size_class(r) == "small" and str(r.get("engine_commit", "")).startswith("a3a5d1245")]
dress = [json.loads(l) for l in open(S / "five_rows.jsonl")]
new = [json.loads(relabel(json.dumps(later(r)))) for r in old] + [json.loads(relabel(json.dumps(r))) for r in dress]
(S / "split_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in new))
print("relabelled old small ArcadeDB rows", len(old), "dress rows", len(dress), "pins", sorted({str(r["engine_commit"]) for r in new}))
for name in ("split_old", "split_new"):
    shutil.rmtree(S / name, ignore_errors=True)
shutil.copytree(res / "dense_mp5_small_a3a5d1245", S / "split_old/dense_mp5_small_a3a5d1245")
nd = S / f"split_new/dense_mp5_small_{P}"; nd.mkdir(parents=True)
for f in sorted((res / "dense_mp5_small_a3a5d1245").glob("mp_*.json")):
    if f.name.startswith(("mp_fp32_", "mp_arcsrv_")):
        (nd / f.name).write_text(relabel(f.read_text()))
print("dense small new files", len(list(nd.iterdir())), sorted(x.name for x in nd.iterdir())[:4])
for stem in ("sparse_mp", "e4decomp"):
    src, dst = res / f"{stem}_a3a5d1245", res / f"{stem}_{P}"
    shutil.rmtree(dst, ignore_errors=True); dst.mkdir()
    for f in sorted(src.glob("*.json")):
        (dst / relabel(f.name)).write_text(relabel(f.read_text()))
    shutil.rmtree(src)
    print(stem, len(list(dst.iterdir())))
q = D / "experiments/engine_commit_equiv.json"; d = json.loads(q.read_text())
d["26.12.1"] = dict(d["26.11.1"], pin=P40, equivalent=[Q40], evidence="MADE UP FOR A SCRATCH REHEARSAL")
q.write_text(json.dumps(d, indent=2) + "\n")
s = D / "experiments/page_status.json"; t = s.read_text()
for a, b in (('"small_release": "26.11.1"', '"small_release": "26.12.1"'), ('"rerun_state": "running"', '"rerun_state": "landed"')):
    assert t.count(a) == 1, a
    t = t.replace(a, b)
s.write_text(t)
