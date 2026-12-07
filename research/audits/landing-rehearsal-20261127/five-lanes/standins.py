"""Rehearsal input: the five lanes' real rep-1 dress rows, plus STAND-IN copies as reps 2 and 3 (clean rows only). Args: IN OUT EXP S."""
import datetime as dt, json, shutil, sys
from pathlib import Path
src, out, exp, s = (Path(a) for a in sys.argv[1:5])
five = {"l3s", "l4", "lifecycle", "restart", "e4"}
rows = [json.loads(l) for l in open(src) if l.strip()]
real = [r for r in rows if r["lane"] in five]
extra = []
for r in real:
    if r.get("error"):
        continue
    for n in (2, 3):
        c = dict(r, rep=n)
        c["run_id"] = str(r.get("run_id", "")).removesuffix("_r1") + f"_r{n}"
        c["ts_utc"] = (dt.datetime.fromisoformat(r["ts_utc"]) + dt.timedelta(seconds=n)).isoformat()
        extra.append(c)
out.write_text("".join(json.dumps(r) + "\n" for r in real + extra))
print("rows in", len(rows), "five-lane real", len(real), "failed", sum(bool(r.get("error")) for r in real), "stand-ins", len(extra), "other lanes left out", sorted({r["lane"] for r in rows} - five))
res = exp / "results"
sp = res / "sparse_mp_a3a5d1245"; sp.mkdir(exist_ok=True)
names = []
for b in ("jvm", "native"):
    for f in sorted((s / f"wt/{b}/experiments/results/sparse_mp_a3a5d1245_2611").glob("sp_*.json")):
        assert not (sp / f.name).exists(), f.name
        shutil.copyfile(f, sp / f.name); names.append(f.name)
e4 = res / "e4decomp_a3a5d1245"; e4.mkdir(exist_ok=True)
one = s / "wt/jvm/experiments/results/e4decomp_a3a5d1245/decomp3m_a3a5d1245_rep1.json"
shutil.copyfile(one, e4 / one.name)
d = json.loads(one.read_text())
print("e4 keys", sorted(d)[:20], "rep field", d.get("rep"), d.get("meta", {}).get("rep"))
for n in (2, 3):
    c = dict(d)
    if "rep" in c: c["rep"] = n
    (e4 / one.name.replace("rep1", f"rep{n}")).write_text(json.dumps(c))
print("sparse files", len(names))
