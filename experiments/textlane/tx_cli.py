#!/usr/bin/env python3
"""The text-search lane: one command for every step of the study (rules in PREREG-textlane.md, steps in docs/reproduce-next.md, cell `textlane`).

  make-inputs  a data root: a synthetic BEIR-shaped one (--synthetic, tests and smoke only), or the BEIR zips that the caller already holds (--zip KEY=PATH, md5 checked
               against the design's), or files already unpacked (--adopt KEY); writes `inputs.json` (SHA-256 of every file). Nothing is downloaded
  check-data   verify the data root against its SHA-256 manifest
  prepare      per dataset: the seeded query lists, the expected sets, the load digest and the documents of the write cells (writes params.json)
  load         load one engine once into a store, in a configuration and an ingest mode, and check the digest of the loaded state
  modes        untimed: the state of the two ingest modes is the same (count and digest equal the oracle's)
  qualify      untimed: pick each class's form per engine and configuration and check its answer (writes forms_<engine>.<config>.<dataset>.json)
  capabilities untimed: BM25 parameter control, analyzer choice, an engine's own fusion (works or cannot)
  solo / plan / parallel / analyze   the passes of the table lanes, unchanged (tl_driver, tl_core, tl_analyze), over these cells
  run-one      (internal) one run in this process, prints one ROW line
  smoke        every step on a tiny synthetic data root: every cell once per engine, then the cells and outcomes table

Run with the engines' packages in one environment, for example
  uv run --no-project --with duckdb==2.0.1 python -I textlane/tx_cli.py ...
"""
import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "tablelanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import tx_cells as tc  # noqa: E402
import tx_data as data  # noqa: E402
import tx_engines as te  # noqa: E402
import tl_analyze as analyze  # noqa: E402
import tl_core as core  # noqa: E402
import tl_driver as driver  # noqa: E402


def setup():
    """Tell the shared harness this lane before anything reads a cell id: rows say textlane/1, the write cells of `text_write` are the lane's OLTP cells (20 runs per
    side as the table lanes' registration), the query and load cells run n=5 per side, and the driver starts this file for a run. Called by `main`, never at
    import, so a test session that also imports the table lanes keeps their settings."""
    core.HARNESS = tc.HARNESS
    core.use_lanes((tc.LANE_QUERY, tc.LANE_LOAD, tc.LANE_WRITE), (tc.LANE_WRITE,))
    driver.CLI = os.path.abspath(__file__)


ENGINES = {**te.ENGINES, **te.STUBS}
BACKENDS = list(te.ENGINES) + list(te.STUBS)
DATASET_KEYS = ("nq", "cohere")      # the small size; HotpotQA and the large Cohere prefix are not part of this kit's first study


def p(work, *a):
    return os.path.join(work, *a)


def read_json(path):
    with open(path) as fh:
        return json.load(fh)


def stub(name):
    return getattr(ENGINES[name], "STUB", False)


def make_engine(name, a, durability=None, config=None, dataset=None, mode=None):
    if stub(name):
        return ENGINES[name](cpus=a.cpus, mem_gb=a.mem_gb)
    return ENGINES[name](cpus=a.cpus, mem_gb=a.mem_gb, durability=durability or getattr(a, "durability", "relaxed"), ingest=mode or getattr(a, "mode", "bulk"),
                         config=config or getattr(a, "config", "aligned"), dataset=dataset or getattr(a, "dataset", "nq"))


def store_of(work, dataset, backend, config, mode="bulk", durability="relaxed"):
    name = f"{backend}.{config}" + ("" if mode == "bulk" else f".{mode}.{durability}")
    return p(work, "store", dataset, name)


def check(a):
    return data.check_manifest(a.data_root)


def datasets_of(a):
    keys = [k for k in (a.datasets.split(",") if getattr(a, "datasets", "") else DATASET_KEYS)]
    return keys


def ds_ctx(a, params, key):
    ds = dict(params["datasets"][key])
    ds["dir"] = p(a.data_root, key)
    ds["corpus"] = p(a.data_root, key, data.CORPUS)
    if ds.get("vectors"):
        ds["vectors"] = {"dim": ds["vectors"]["dim"], "corpus": p(a.data_root, ds["vectors"]["corpus"]), "queries": p(a.data_root, ds["vectors"]["queries"])}
    return ds


def cmd_make_inputs(a):
    if a.synthetic:
        man = data.write_synthetic(a.data_root, a.profile, seed=a.seed, n_docs=a.n_docs)
    else:
        extra = {}
        for z in a.zip or []:
            key, _, path = z.partition("=")
            extra[key] = data.unpack_beir_zip(path, a.data_root, key)
        keys = list(extra) + list(a.adopt or [])
        if not keys:
            print("nothing to record: give --synthetic, --zip KEY=PATH or --adopt KEY")
            return 1
        man = data.write_manifest(a.data_root, keys, extra=extra, profile=a.profile)
    print(f"data root {a.data_root}: {len(man['files'])} files, datasets {sorted(man['datasets'])}, synthetic {man['synthetic']}")
    return 0


def cmd_check_data(a):
    man, probs = check(a)
    print(f"{a.data_root}: {len(man['files'])} files, {len(probs)} problems")
    for x in probs:
        print("  " + x)
    return 1 if probs else 0


def cmd_prepare(a):
    man, probs = check(a)
    if probs:
        print("inputs differ from their manifest, nothing is prepared:\n  " + "\n  ".join(probs))
        return 1
    os.makedirs(a.work, exist_ok=True)
    prof = data.PROFILES[a.profile]
    out = {"profile": a.profile, "profile_params": prof, "seed": data.SEED, "inputs_sha256": core.sha256_file(p(a.data_root, "inputs.json")), "datasets": {}}
    for key in man["datasets"]:
        d = data.DATASETS[key]
        corpus = p(a.data_root, key, data.CORPUS)
        ids, df, piv = data.corpus_stats(corpus, data.SEED, 4 * prof["per_class"] + 10)
        queries, qrels = [], None
        if d["scored"]:
            qrels = data.read_qrels(p(a.data_root, key, data.QRELS))
            queries = [(row, qid, text) for row, (qid, text) in enumerate(data.read_queries(p(a.data_root, key, data.QUERIES))) if qid in qrels]
        drawn = data.draw_bindings(ids, df, piv, data.SEED, prof, queries)
        bind = {c: (drawn[c] if c in d["classes"] else []) for c in data.CLASS_OPS}
        exp = data.expected_sets(corpus, ids, df, bind, data.SEED, prof["sample"])
        entry = {"scale": d["scale"], "classes": d["classes"], "documents": len(ids), "bindings": {c: bind[c] for c in d["classes"]},
                 "expected": {c: exp[c] for c in d["classes"] if c in exp}, "digest": data.expected_digest(corpus), "insert_docs": data.insert_docs(corpus, prof["inserts"]),
                 "profile_params": prof, "judged_queries": len(qrels) if qrels is not None else 0}
        vec = man["datasets"][key].get("vectors_corpus")
        if vec:
            entry["vectors"] = {"corpus": vec, "queries": man["datasets"][key]["vectors_queries"], "dim": os.path.getsize(p(a.data_root, vec)) // 4 // len(ids)}
        out["datasets"][key] = entry
        print(key, {c: len(b) for c, b in entry["bindings"].items()}, "documents", len(ids))
    json.dump(out, open(p(a.work, "params.json"), "w"), sort_keys=True)
    return 0


def cmd_load(a):
    _, probs = check(a)
    if probs:
        print("inputs differ from their manifest, nothing is loaded:\n  " + "\n  ".join(probs))
        return 1
    params = read_json(p(a.work, "params.json"))
    why = ENGINES[a.backend].unavailable_reason()
    if why:
        print(f"{a.backend}: skipped, {why}")
        return 0
    eng = make_engine(a.backend, a)
    store = store_of(a.work, a.dataset, a.backend, a.config, a.mode, a.durability)
    info = eng.load(a.data_root, store)
    want = params["datasets"][a.dataset]["digest"]
    info["digest_ok"] = info["digest"] == want["digest"] and info["digest_rows"] == want["rows"]
    info.update({"backend": a.backend, "inputs_sha256": params["inputs_sha256"], "ts_utc": core.now_utc()})
    json.dump(info, open(p(store, "load.json"), "w"), indent=1, default=str)
    print(a.backend, a.config, a.mode, "loaded in", round(info["build_s"], 2), "s (index", round(info["index_build_s"], 2), "s)", info["rows"], "digest",
          "equal to the oracle's" if info["digest_ok"] else "DIFFERS")
    return 0 if info["digest_ok"] else 1


def cmd_modes(a):
    params = read_json(p(a.work, "params.json"))
    mk = lambda dur, mode: make_engine(a.backend, a, dur, mode=mode)
    r = tc.qualify_modes(mk, a.data_root, a.dataset, params["datasets"][a.dataset]["digest"], p(a.work, "run", f"modes-{a.backend}"))
    shutil.rmtree(p(a.work, "run", f"modes-{a.backend}"), ignore_errors=True)
    json.dump(r, open(p(a.work, f"modes_{a.backend}.{a.config}.{a.dataset}.json"), "w"), indent=1)
    print(a.backend, a.dataset, "modes equal" if r["modes_equal"] else "MODES DIFFER", "bulk equal to the oracle" if r["bulk"]["equal_to_oracle"] else "bulk DIFFERS")
    return 0 if r["modes_equal"] and r["bulk"]["equal_to_oracle"] else 1


def classify(eng):
    return lambda e: "syntax" if eng.is_syntax_error(e) else "error"


def cmd_qualify(a):
    params = read_json(p(a.work, "params.json"))
    ds = ds_ctx(a, params, a.dataset)
    fpath = p(a.work, f"forms_{a.backend}.{a.config}.{a.dataset}.json")
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    eng = make_engine(a.backend, a)
    run_dir = p(a.work, "run", "qualify-" + a.backend)
    eng.open(store_of(a.work, a.dataset, a.backend, a.config), run_dir, True)
    ok, bad = eng.settings_ok()
    if not ok:
        print("settings differ:", bad)
        return 1
    for cls in ds["classes"] + list(tc.WRITE):
        if cls in forms:
            continue
        forms[cls] = tc.qualify_class(eng, cls, ds, classify(eng))
        json.dump(forms, open(fpath, "w"), indent=1)
        print(a.backend, a.config, cls, forms[cls]["outcome"], forms[cls].get("form", ""))
    eng.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    return 0


def cmd_capabilities(a):
    eng = make_engine(a.backend, a)
    run_dir = p(a.work, "run", "caps-" + a.backend)
    eng.open(store_of(a.work, a.dataset, a.backend, a.config), run_dir, True)
    caps = tc.capability_rows(eng)
    eng.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    json.dump(caps, open(p(a.work, f"capabilities_{a.backend}.{a.config}.json"), "w"), indent=1)
    for k, v in caps.items():
        print(a.backend, a.config, k, v["status"], (v.get("statement") or v.get("error") or "")[:90])
    return 0


def cmd_run_one(a):
    cell = json.loads(a.cell_json)
    cls, config = tc.split_workload(cell["workload"])
    key = data.BY_SCALE[cell["scale"]]
    eng = make_engine(cell["backend"], a, "strict" if cell["durability_class"] == "strict" else "relaxed", config, key,
                      "transactional" if cls == tc.LOAD_TXN else "bulk")
    fp = p(a.work, f"forms_{cell['backend']}.{config}.{key}.json")
    forms = read_json(fp) if os.path.exists(fp) else {}
    ds = ds_ctx(a, read_json(p(a.work, "params.json")), key)

    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)

    tc.execute(cell, eng, store_of(a.work, key, cell["backend"], config), a.run_dir, forms, ds, a.claim_cpus, emit, p(a.work, "runs"))
    shutil.rmtree(a.run_dir, ignore_errors=True)
    return 0


def stub_form(reason):
    return {"outcome": "not run", "error": reason, "tried": []}


def study_cells(a):
    out = []
    only = set(a.only.split(",")) if a.only else None
    configs = a.configs.split(",") if a.configs else data.CONFIGS
    for b in a.backends.split(","):
        reason = ENGINES[b].unavailable_reason()
        for key in datasets_of(a):
            for cfg in configs:
                fp = p(a.work, f"forms_{b}.{cfg}.{key}.json")
                forms = read_json(fp) if os.path.exists(fp) else {}
                for c in tc.cell_list([b], data.DATASETS[key]["scale"], configs=(cfg,)):
                    cls = tc.split_workload(c["workload"])[0]
                    if only and cls not in only:
                        continue
                    if reason:
                        f = stub_form(reason)
                    elif cls in tc.LOAD:
                        f = {"form": "ingest", "outcome": "answered"}
                    else:
                        f = forms.get(cls, {})
                    out.append((c, f))
    return out


def mkctx(a):
    return {"work": a.work, "data_root": a.data_root, "mem_gb": a.mem_gb, "nice": a.nice, "solo_cpus": a.solo_cpus, "slots": {"A": a.slot_a, "B": a.slot_b},
            "claim_cpus": a.solo_cpus, "run_name": a.run_name, "allow_foreign": a.allow_foreign, "gate_c": 70.0, "gate_wait_s": a.gate_wait_s}


def cmd_solo(a):
    cs = study_cells(a)
    ctx = mkctx(a)
    driver.static_rows(ctx, [(c, f) for c, f in cs if not f.get("form")])
    driver.solo_pass(ctx, [(c, bool(f.get("form"))) for c, f in cs], reps=a.reps)
    return 0


def cmd_plan(a):
    rows = core.read_rows(p(a.work, "rows.jsonl"))
    sched = core.build_schedule(analyze.solo_stats(rows))
    probs = core.schedule_check(sched)
    json.dump(sched, open(p(a.work, "schedule.json"), "w"), indent=1)
    print(f"schedule: {len(sched['units'])} units, {len(sched['cells'])} cells, {len(probs)} problems; schedule sha256 {core.sha256_file(p(a.work, 'schedule.json'))[:16]}")
    for x in probs[:10]:
        print("  " + x)
    return 1 if probs and not a.allow_problems else 0


def cmd_parallel(a):
    sched = read_json(p(a.work, "schedule.json"))
    cs = [c for c, f in study_cells(a)]
    ctx = mkctx(a)
    ctx["claim_cpus"] = f"{a.slot_a},{a.slot_b}"
    rounds = None
    if a.rounds:
        lo, _, hi = a.rounds.partition("-")
        rounds = (int(lo), int(hi or lo))
    driver.parallel_pass(ctx, sched, cs, rounds=rounds)
    return 0


def cmd_analyze(a):
    rows = core.read_rows(p(a.work, "rows.jsonl"))
    sched = read_json(p(a.work, "schedule.json")) if os.path.exists(p(a.work, "schedule.json")) else {"classes": {}}
    v = analyze.verdicts(rows, sched.get("classes"))
    json.dump(v, open(p(a.work, "verdicts.json"), "w"), indent=1, default=str)
    open(p(a.work, "verdicts.md"), "w").write(analyze.table(v))
    n = {}
    for c in v["cells"].values():
        n[c["verdict"]] = n.get(c["verdict"], 0) + 1
    print("verdicts", n, "classes", v["classes"], "A/A clean", v["aa_clean"])
    return 0


# ---------------------------------------------------------------- smoke

def outcome_table(rows, backends):
    """Cells x engines: the outcome of the one run of each cell (static rows included), generated from the rows file. Relevance figures of a scored class are
    printed beside the outcome (smoke data, never a result)."""
    first = {}
    for r in rows:
        if r.get("mode") in ("solo", "static") and r.get("role") in ("data", "static"):
            first.setdefault((r["scale"], r["workload"], r["durability_class"], r["backend"]), r)
    cells = sorted({(s, w, d) for s, w, d, _ in first})
    lines = ["| scale | cell | class | " + " | ".join(backends) + " |", "|---|---|---|" + "---|" * len(backends)]
    for s, w, d in cells:
        cols = []
        for b in backends:
            r = first.get((s, w, d, b))
            if r is None:
                cols.append("no row")
                continue
            o = r.get("outcome", "?")
            if r.get("form") and r.get("form_outcome") == "rewrite":
                o += f" ({r['form']})"
            if r.get("class_flag"):
                o += f" [{r['class_flag']}]"
            if r.get("ndcg_cut_10") is not None:
                o += f" nDCG@10 {r['ndcg_cut_10']:.3f} recall@100 {r['recall_100']:.3f}"
            if o.split(" ")[0] not in ("answered",) and r.get("error"):
                o += f": {str(r['error'])[:60]}"
            cols.append(o)
        lines.append(f"| {s} | {w} | {d} | " + " | ".join(cols) + " |")
    return "\n".join(lines)


def cmd_smoke(a):
    """Every step on a tiny synthetic data root: every cell once per engine (through the same child process as a study run), then the table of outcomes."""
    work = os.path.abspath(a.work)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    root = p(work, "data")
    data.write_synthetic(root, "tiny", n_docs=a.n_docs)
    sub = argparse.Namespace(data_root=root, work=p(work, "study"), cpus=a.cpus, mem_gb=a.mem_gb, profile="tiny", solo_cpus=a.cpus, slot_a=a.slot_a, slot_b=a.slot_b,
                             nice=19, run_name="smoke", allow_foreign=True, gate_wait_s=1, backends=a.backends, only=a.only, reps=1, rounds="", allow_problems=True,
                             datasets=",".join(DATASET_KEYS), configs=a.configs, mode="bulk", durability="relaxed", config="aligned", dataset="nq")
    os.makedirs(sub.work)
    cmd_check_data(sub)
    if cmd_prepare(sub):
        return 1
    for b in a.backends.split(","):
        if ENGINES[b].unavailable_reason():
            print(f"{b}: skipped, {ENGINES[b].unavailable_reason()}")
            continue
        sub.backend = b
        for cfg in (a.configs.split(",") if a.configs else data.CONFIGS):
            for key in DATASET_KEYS:
                sub.config, sub.dataset = cfg, key
                try:
                    cmd_load(sub)
                    cmd_qualify(sub)
                    if key == "nq":
                        cmd_capabilities(sub)
                        cmd_modes(sub)
                except Exception as e:
                    print(f"{b} {cfg} {key}: {type(e).__name__}: {str(e)[:300]}")
    cmd_solo(sub)
    rows = core.read_rows(p(sub.work, "rows.jsonl"))
    table = outcome_table(rows, a.backends.split(","))
    open(p(sub.work, "smoke_outcomes.md"), "w").write(table + "\n")
    print("\nOutcomes of one run of each cell (smoke data, never a result of the study):\n")
    print(table)
    if a.parallel:
        cmd_plan(sub)
        cmd_parallel(sub)
        cmd_analyze(sub)
    return 0


def parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(sp, study=False):
        sp.add_argument("--data-root", required=True, help="a data root: one folder per dataset (BEIR layout) and inputs.json")
        sp.add_argument("--work", required=True, help="the study folder: stores, forms, params, rows, schedule, verdicts")
        sp.add_argument("--cpus", default="0-5")
        sp.add_argument("--mem-gb", type=int, default=24)
        sp.add_argument("--profile", default="small", choices=sorted(data.PROFILES))
        if study:
            sp.add_argument("--backends", default=",".join(BACKENDS))
            sp.add_argument("--datasets", default=",".join(DATASET_KEYS), help="comma list of dataset keys (nq, hotpotqa, cohere)")
            sp.add_argument("--configs", default="", help="comma list of configurations (aligned, vendor); default both")
            sp.add_argument("--only", default="", help="comma list of classes to keep (smoke)")
            sp.add_argument("--solo-cpus", default="0-11")
            sp.add_argument("--slot-a", default="0-5")
            sp.add_argument("--slot-b", default="6-11")
            sp.add_argument("--nice", type=int, default=None)
            sp.add_argument("--run-name", default="unnamed")
            sp.add_argument("--allow-foreign", action="store_true", help="smoke only: do not void runs for containers of other users")
            sp.add_argument("--gate-wait-s", type=int, default=900)
            sp.add_argument("--rounds", default="", help="parallel only: the rounds A-B of the schedule (default all)")

    def target(sp):
        sp.add_argument("--backend", required=True, choices=list(te.ENGINES))
        sp.add_argument("--config", default="aligned", choices=data.CONFIGS)
        sp.add_argument("--dataset", default="nq", choices=sorted(data.DATASETS))

    s = sub.add_parser("make-inputs"); s.add_argument("--data-root", required=True); s.add_argument("--synthetic", action="store_true")
    s.add_argument("--zip", action="append", help="KEY=PATH of a BEIR zip that is already on disk")
    s.add_argument("--adopt", action="append", help="KEY of a dataset folder that is already unpacked in the data root")
    s.add_argument("--profile", default="small", choices=sorted(data.PROFILES)); s.add_argument("--seed", type=int, default=data.SEED)
    s.add_argument("--n-docs", type=int, default=200); s.set_defaults(f=cmd_make_inputs)
    s = sub.add_parser("check-data"); common(s); s.set_defaults(f=cmd_check_data)
    s = sub.add_parser("prepare"); common(s); s.set_defaults(f=cmd_prepare)
    s = sub.add_parser("load"); common(s); target(s); s.add_argument("--mode", default="bulk", choices=te.INGEST_MODES)
    s.add_argument("--durability", default="relaxed", choices=("relaxed", "strict"), help="the class of a transactional load (a bulk load takes none)"); s.set_defaults(f=cmd_load)
    s = sub.add_parser("modes"); common(s); target(s); s.set_defaults(f=cmd_modes)
    s = sub.add_parser("qualify"); common(s); target(s); s.set_defaults(f=cmd_qualify)
    s = sub.add_parser("capabilities"); common(s); target(s); s.set_defaults(f=cmd_capabilities)
    s = sub.add_parser("run-one"); common(s)
    s.add_argument("--cell-json", required=True); s.add_argument("--claim-cpus", required=True); s.add_argument("--run-dir", required=True); s.set_defaults(f=cmd_run_one)
    s = sub.add_parser("solo"); common(s, True); s.add_argument("--reps", type=int, default=core.N_RUNS); s.set_defaults(f=cmd_solo)
    s = sub.add_parser("plan"); common(s, True); s.add_argument("--allow-problems", action="store_true"); s.set_defaults(f=cmd_plan)
    s = sub.add_parser("parallel"); common(s, True); s.set_defaults(f=cmd_parallel)
    s = sub.add_parser("analyze"); common(s, True); s.set_defaults(f=cmd_analyze)
    s = sub.add_parser("smoke"); s.add_argument("--work", required=True); s.add_argument("--backends", default=",".join(BACKENDS))
    s.add_argument("--configs", default=""); s.add_argument("--cpus", default="0-5"); s.add_argument("--slot-a", default="0-2"); s.add_argument("--slot-b", default="3-5")
    s.add_argument("--mem-gb", type=int, default=2); s.add_argument("--n-docs", type=int, default=200)
    s.add_argument("--only", default="", help="comma list of classes to keep"); s.add_argument("--parallel", action="store_true"); s.set_defaults(f=cmd_smoke)
    return ap


def main(argv=None):
    setup()
    a = parser().parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
