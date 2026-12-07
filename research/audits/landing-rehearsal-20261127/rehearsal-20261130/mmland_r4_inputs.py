"""Fourth landing rehearsal: build the ArcadeDB inputs as the two chain worktrees hand them over, from real rows plus declared stand-ins.

Args: TREE DRESS OUT.  TREE: the scratch mmdbbench worktree (experiments/results holds the 11-15 store and its overlays).  DRESS: the pulled
dress-2611 results ({jvm,native}/).  OUT: a folder that does not exist yet; gets jvm-wt/ and native-wt/ with the names a chain worktree holds:
runs_page_<P>_2611.jsonl, sparse_mp_<P>_2611/, dense_mp5_small_<P>_2611/, e4decomp_<P>/ (JVM only).

Real: the dress rows (JVM l3s tiny and small, l4, restart, lifecycle; native l3s tiny and lifecycle).  Stand-ins, never a result: the made-up
26.12.1 pin; repetitions 2 and 3; the 26.11.1 small ArcadeDB rows relabelled; native l3s small, l4 and restart rows (no native row of these
exists anywhere), made from the real JVM row with the identity fields a real native row of the same kind carries.
"""
import collections
import datetime as dt
import json
import re
import sys
from pathlib import Path

tree, dress, out = (Path(a) for a in sys.argv[1:4])
res = tree / "experiments/results"
sys.path.insert(0, str(tree / "experiments"))
import size_classes as SC  # noqa: E402

P, Q = "c0ffee261", "d00d00261"
P40, Q40 = P + "0" * 31, Q + "0" * 31
OLD40, NAT40 = "a3a5d124572608412aa187f9c4b290e071699473", "0f3bb2238c3cfc79c4a1c2cf2d8c5e36489652c0"
FIVE = {"l3s", "l4", "lifecycle", "restart", "e4"}
OLD, NEW = "26.11.1", "26.12.1"


def relabel(text):
    for a, b in ((OLD40, P40), (NAT40, Q40), ("a3a5d1245", P), (OLD, NEW)):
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
    c["run_id"], n = re.subn(r"_r\d+(?=_|$)", f"_r{rep}", str(row.get("run_id", "")))
    assert n == 1, row.get("run_id")
    return c


assert not out.exists(), out
real = {b: read(dress / b / "runs_page_a3a5d1245_2611.jsonl") for b in ("jvm", "native")}

# identity fields of a real native row: served (from the native sparse server row) and embedded (from the native sparse embedded row)
nat_srv = next(r for r in real["native"] if r["backend"] == "arcadedb_sparse_server" and not r.get("error"))
nat_emb = next(r for r in real["native"] if r["backend"] == "arcadedb_sparse_embedded" and not r.get("error"))
SRV_KEYS = ("engine_backend", "server_build", "server_engine_version", "server_engine_commit", "server_engine_commit_equiv", "server_image",
            "server_image_ref", "cpu_baseline", "native_dropped_flags", "server_cmd", "server_jvm")
EMB_KEYS = ("engine_backend", "image", "cpu_baseline", "jpype_version", "jvm_input_args", "jvm_java_version")


def to_native(r):
    served = "server" in r["backend"]
    ref = nat_srv if served else nat_emb
    n = {k: v for k, v in r.items() if not (k.startswith(("jvm_", "server_jvm_")) or k in ("server_heap_source",))}
    for k in (SRV_KEYS if served else EMB_KEYS):
        if k in ref:
            n[k] = ref[k]
        else:
            n.pop(k, None)
    for k in ("engine_version", "backend_version"):
        if k in n and str(n[k]).startswith("server:"):
            n[k] = nat_srv["engine_version"]
    return n


store = read(res / "runs.jsonl")
old = [r for r in store if str(r.get("backend", "")).startswith("arcadedb") and SC.row_size_class(r) == "small"
       and str(r.get("engine_commit", "")).startswith("a3a5d1245")]
made = collections.Counter()
rows = {"jvm": [], "native": []}
for r in old:
    rows["native" if r.get("engine_backend") == "native" else "jvm"].append(shifted(r, days=30))
    made["relabelled 26.11.1 small " + str(r.get("engine_backend"))] += 1
for b in ("jvm", "native"):
    five = [r for r in real[b] if r["lane"] in FIVE]
    made[f"real dress {b}"] += len(five)
    extra = [with_rep(r, n) for r in five if not r.get("error") for n in (2, 3)]
    made[f"copies for reps 2 and 3 {b}"] += len(extra)
    rows[b] += five + extra
# native stand-ins: every clean real JVM row (reps 1..3) of a cell no native real row covers
have_native = {(r["lane"], r["backend"], r["scale"], r["workload"]) for r in real["native"]}
for r in list(rows["jvm"]):
    if r["lane"] in ("l3s", "l4", "restart") and not r.get("error") and (r["lane"], r["backend"], r["scale"], r["workload"]) not in have_native:
        if str(r.get("engine_commit", "")).startswith("a3a5d1245") and SC.row_size_class(r) in ("small", "extra"):
            n = to_native(r)
            n["run_id"] = str(r["run_id"])
            rows["native"].append(n)
            made[f"native stand-in {r['lane']}"] += 1
stamped = 0
for r in rows["native"]:
    if r["lane"] == "l3d" and r["backend"] == "arcadedb_dense_embedded" and r.get("arcadedb_add_hierarchy") is None:
        r["arcadedb_add_hierarchy"], r["arcadedb_add_hierarchy_source"] = True, "schema.json"
        stamped += 1
made["addHierarchy stamps on relabelled native dense rows (#31)"] = stamped

for b in ("jvm", "native"):
    wt = out / f"{b}-wt"
    wt.mkdir(parents=True)
    (wt / f"runs_page_{P}_2611.jsonl").write_text("".join(relabel(json.dumps(r)) + "\n" for r in rows[b]))
    sp = wt / f"sparse_mp_{P}_2611"
    sp.mkdir()
    for f in sorted((dress / b / "sparse_mp_a3a5d1245_2611").glob("sp_*.json")):
        (sp / relabel(f.name)).write_text(relabel(f.read_text()))
    dn = wt / f"dense_mp5_small_{P}_2611"
    dn.mkdir()
    for f in sorted((res / "dense_mp5_small_a3a5d1245").glob("mp_*.json")):
        if f.name.startswith(("mp_fp32_", "mp_arcsrv_")) and ("_native_" in f.name) == (b == "native"):
            (dn / f.name).write_text(relabel(f.read_text()))
# sparse second pass, native small: copies of the JVM small files under the native names, with the identity fields of the native tiny file
sj, sn = out / f"jvm-wt/sparse_mp_{P}_2611", out / f"native-wt/sparse_mp_{P}_2611"
IDENT = ("engine_backend", "engine_version", "engine_commit", "backend_version", "lib_version", "server_engine_commit", "server_engine_version")


def graft(o, ref):
    if isinstance(o, dict):
        return {k: (ref[k] if isinstance(ref, dict) and k in ref and k in IDENT else graft(v, ref.get(k) if isinstance(ref, dict) else None))
                for k, v in o.items()}
    if isinstance(o, list):
        return [graft(v, ref[0] if isinstance(ref, list) and ref else None) for v in o]
    return o


for f in sorted(sj.glob("sp_*_small.json")):
    twin = sn / f.name.replace("_small.json", "_native_tiny.json")
    if twin.exists():
        (sn / f.name.replace("_small.json", "_native_small.json")).write_text(json.dumps(graft(json.loads(f.read_text()), json.loads(twin.read_text()))))
        made["native small sparse second-pass stand-in files"] += 1
e4 = out / f"jvm-wt/e4decomp_{P}"
e4.mkdir()
one = dress / "jvm/e4decomp_a3a5d1245/decomp3m_a3a5d1245_rep1.json"
d = json.loads(relabel(one.read_text()))
for n in (1, 2, 3):
    c = dict(d)
    if "rep" in c:
        c["rep"] = n
    (e4 / relabel(one.name).replace("rep1", f"rep{n}")).write_text(json.dumps(c))
# the two registry files the landing pull request changes
q = tree / "experiments/engine_commit_equiv.json"
eq = json.loads(q.read_text())
assert NEW not in eq
eq[NEW] = dict(eq[OLD], pin=P40, equivalent=[Q40], evidence="MADE UP FOR A SCRATCH REHEARSAL")
q.write_text(json.dumps(eq, indent=2) + "\n")
s = tree / "experiments/page_status.json"
t = s.read_text()
before = json.loads(t)
for key, value in (("small_release", NEW), ("rerun_state", "landed")):
    a = f'"{key}": "{before[key]}"'
    assert t.count(a) == 1, a
    t = t.replace(a, f'"{key}": "{value}"')
s.write_text(t)
for k, v in sorted(made.items()):
    print(f"{v:5d}  {k}")
for b in ("jvm", "native"):
    print(b, "rows", len(rows[b]), "sparse files", len(list((out / f"{b}-wt/sparse_mp_{P}_2611").iterdir())),
          "dense files", len(list((out / f"{b}-wt/dense_mp5_small_{P}_2611").iterdir())))
