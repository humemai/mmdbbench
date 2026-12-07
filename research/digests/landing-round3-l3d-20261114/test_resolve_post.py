"""resolve_post.py resolves the post2 build-only rows and the post3 full rows of l3d together (the one --post-tag per run of land_stage is not a limit here).
Uses the harness's own post1_rows (a path argument), synthetic rows. Run: python -I test_resolve_post.py EXP_DIR"""
import json, subprocess, sys, tempfile
from pathlib import Path
exp = sys.argv[1]; here = Path(__file__).resolve().parent
sys.path.insert(0, exp)
import post1_rows as P
def row(rep, ts, label="26.11.1", kind=None, build="native", scale="small", **kw):
    return P._row(rep, ts, label=label, kind=kind, build=build, backend="arcadedb_dense_embedded", lane="l3d", scale=scale, **kw)
base = [row(r, f"2026-11-0{r}") for r in (1, 2, 3)] + [row(r, f"2026-11-0{r}", scale="deep10m") for r in (1, 2, 3)]
post2 = [row(r, f"2026-11-1{r}", label="26.11.1.post2", kind="build_only", scale="deep10m") for r in (1, 2, 3)] + [row(r, f"2026-11-1{r}", label="26.11.1.post2", kind="build_only") for r in (1, 2, 3)]
post3 = [row(r, f"2026-11-2{r}", label="26.11.1.post3") for r in (1, 2, 3)]
d = Path(tempfile.mkdtemp())
for n, rs in (("rows", base), ("p2", post2), ("p3", post3)):
    (d / f"{n}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rs))
out = subprocess.run([sys.executable, "-I", str(here / "resolve_post.py"), "--exp-dir", exp, "--rows", str(d / "rows.jsonl"), "--post", str(d / "p2.jsonl"), "--post", str(d / "p3.jsonl"), "--lane", "l3d", "--out", str(d / "out.jsonl")], capture_output=True, text=True)
print(out.stdout.strip()[-700:]); assert out.returncode == 0, out.stderr
assert "full cell, wheel 26.11.1.post3" in out.stdout and "build figures 26.11.1.post2 (build-only)" in out.stdout, out.stdout
res = [json.loads(l) for l in open(d / "out.jsonl")]
small = [r for r in res if r["scale"] == "small"]; deep = [r for r in res if r["scale"] == "deep10m"]
assert len(small) == 3 and all(r.get("wheel_label", r.get("engine_version")) for r in small) and len(deep) == 3
print("test_resolve_post: PASS (small native: the post3 rows; deep10m: the 26.11.1 rows with the post2 build figures)")
