"""Rehearsal only, stand-ins for what the dress did not produce: native l3s small rows and overlays (copied from the JVM small ones), and the
addHierarchy stamp on the relabelled native dense embedded rows (#31). Args: WORKTREE SCRATCH."""
import json, shutil, sys
from pathlib import Path
D, S = Path(sys.argv[1]), Path(sys.argv[2])
rows = [json.loads(l) for l in open(S / "split_rows.jsonl")]
tiny_nat = {}
for r in rows:
    if r["lane"] == "l3s" and r.get("engine_backend") == "native" and r["scale"] == "tiny":
        tiny_nat.setdefault((r["backend"], r.get("arcadedb_http_client")), r)
add = []
for r in rows:
    if r["lane"] == "l3s" and r["scale"] == "small" and r.get("engine_backend") == "jvm" and not r.get("error"):
        ref = tiny_nat.get((r["backend"], r.get("arcadedb_http_client")))
        if ref is None:
            continue
        n = dict(r)
        for k in ("engine_backend", "engine_version", "backend_version", "server_engine_version", "server_engine_commit", "server_engine_commit_equiv", "server_image_ref", "server_image", "server_build", "cpu_baseline", "native_dropped_flags", "server_cmd"):
            if k in ref: n[k] = ref[k]
            else: n.pop(k, None)
        n["run_id"] = r["run_id"] + "_nativestandin"
        add.append(n)
stamped = 0
for r in rows:
    if r["lane"] == "l3d" and r["backend"] == "arcadedb_dense_embedded" and r.get("engine_backend") == "native" and r.get("arcadedb_add_hierarchy") is None:
        twin = next(x for x in rows if x["lane"] == "l3d" and x["backend"] == "arcadedb_dense_embedded" and x.get("engine_backend") != "native" and x.get("arcadedb_add_hierarchy") is not None)
        r["arcadedb_add_hierarchy"] = twin["arcadedb_add_hierarchy"]; stamped += 1
(S / "split_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows + add))
sp = D / "experiments/results/sparse_mp_c0ffee261"
ov = 0
for f in sorted(sp.glob("sp_*_small.json")):
    if "_native" in f.name: continue
    nat_tiny = sp / f.name.replace("_small.json", "_native_tiny.json")
    if not nat_tiny.exists(): continue
    d, t = json.loads(f.read_text()), json.loads(nat_tiny.read_text())
    def walk(o, ref):
        if isinstance(o, dict):
            return {k: (ref[k] if isinstance(ref, dict) and k in ref and k in ("engine_backend", "engine_version", "engine_commit", "backend_version", "lib_version", "server_engine_commit", "server_engine_version") else walk(v, ref.get(k) if isinstance(ref, dict) else None)) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(v, ref[0] if isinstance(ref, list) and ref else None) for v in o]
        return o
    (sp / f.name.replace("_small.json", "_native_small.json")).write_text(json.dumps(walk(d, t))); ov += 1
print("native small stand-in rows", len(add), "overlay stand-ins", ov, "hierarchy stamps", stamped)
