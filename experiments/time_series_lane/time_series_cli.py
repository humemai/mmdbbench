#!/usr/bin/env python3
"""The time-series lane: one command for every step of the study (rules in PREREG-time-series-lane.md, steps in docs/reproduce-next.md, cell `time_series_lane`).

  generate     the TSBS `devops` data as line protocol: the real `tsbs_generate_data` when it is on PATH (or `TSBS_GEN`), else the labelled stand-in
  shape-check  the schema of a line-protocol file against the stand-in's (what a first real run has to show)
  check-data   verify the data root against its SHA-256 manifest (`inputs.json`); `--deep` also re-reads the line protocol and checks the row hashes
  prepare      draw the seeded bindings of the 15 query types and compute the expected answers (the oracle)
  print-queries  the SQL text of each query type for the first binding (the text that is published beside the reference answers)
  load         bulk-load one engine once into a store (the state the read cells run on)
  qualify      untimed: pick each query's form per engine and check its answer; check that the bulk-loaded state equals the manifest; at each class (`bounded`, and
               `strict` for an engine that has a setting that loosens the commit) read back the setting from the running engine and count the `fsync` and `fdatasync` calls against
               commits in a short pass of single-row inserts under `strace` (writes durability_<engine>.json; `not run` where no tracer runs)
  solo / plan / parallel / analyze   the passes of the table lanes, unchanged (table_driver, table_core, table_analyze), over these cells
  run-one      (internal) one run in this process, prints one ROW line
  smoke        every step on a tiny stand-in data root: every cell once per engine, then the cells and outcomes table

Run with the engines' packages in one environment, for example
  uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.55.0 python -I time_series_lane/time_series_cli.py ...
"""

import argparse
import gzip
import importlib.util
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import time_series_cells as tc  # noqa: E402  (puts `experiments` on the path)
import client_runner  # noqa: E402
import time_series_data as data  # noqa: E402
import time_series_engines as te  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402

EXP = os.path.dirname(HERE)
if EXP not in sys.path:
    sys.path.insert(0, EXP)
import bounded_class as bc  # noqa: E402
import pagecache  # noqa: E402
import smoke_check  # noqa: E402


def setup():
    """Tell the shared harness this lane family before anything reads a cell id: rows say time_series_lane/1, no lane is an OLTP lane (design: n=5 for every cell),
    the A/A control pools over the two lanes, and the driver starts this file for a run. Called by `main`, never at import, so a test session that also
    imports the table lanes keeps their settings."""
    core.HARNESS = tc.HARNESS
    core.use_lanes((tc.LANE_QUERY, tc.LANE_INGEST, tc.LANE_WRITE), ())
    driver.CLI = os.path.abspath(__file__)


ENGINES = {**te.ENGINES, **te.STUBS}
BACKENDS = list(te.ENGINES) + list(te.STUBS)


def p(work, *a):
    return os.path.join(work, *a)


def read_json(path, gz=False):
    with gzip.open(path, "rt") if gz else open(path) as fh:
        return json.load(fh)


def make_engine(name, a, durability=None):
    durability = durability or getattr(a, "durability", bc.DEFAULT_CLASS)
    try:
        bc.check_class(durability)
    except ValueError as e:
        raise SystemExit(str(e))
    return ENGINES[name](cpus=a.cpus, mem_gb=a.mem_gb, durability=durability)


def check(a, deep=False):
    man = read_json(p(a.data_root, "inputs.json"))
    probs = core.verify_inputs(a.data_root, man)
    if deep and not probs:
        got = data.table_digests(data.files_of(a.data_root))
        for m in sorted(set(got) | set(man["tables"])):
            if got.get(m) != man["tables"].get(m):
                probs.append(
                    f"table {m}: rows and row hash {got.get(m)} differ from the manifest's {man['tables'].get(m)}"
                )
    return man, probs


def append_steps(profile):
    return data.PROFILES[profile]["append_warm"] + data.PROFILES[profile]["append_steps"]


def cmd_generate(a):
    if a.adopt:
        man = data.adopt(
            a.data_root,
            a.scale,
            a.adopt,
            a.adopt_record,
            a.tsbs_commit,
            a.seed,
            a.timestamp_start,
            a.timestamp_end,
            a.log_interval,
            a.use_case,
        )
        man = data.make_append(a.data_root, man, append_steps(a.profile))
        print(
            f"{a.data_root}: adopted the data of {a.adopt}, {sum(t['rows'] for t in man['tables'].values())} points in {len(man['tables'])} measurements"
        )
        return 0
    man = data.generate(
        a.data_root,
        a.scale,
        a.seed,
        a.timestamp_start,
        a.timestamp_end,
        a.log_interval,
        a.use_case,
        a.tsbs_commit,
        a.standin,
    )
    man = data.make_append(a.data_root, man, append_steps(a.profile))
    g = man["generator"]
    print(
        f"{a.data_root}: {g['kind']} generator, {sum(t['rows'] for t in man['tables'].values())} points in {len(man['tables'])} measurements, {len(man['files'])} files"
    )
    print("command:", g["command"])
    return 0


def cmd_shape_check(a):
    rep = data.shape_report([a.file])
    print(json.dumps(rep["schema"], indent=1, sort_keys=True))
    print("differences from the stand-in:" + (" none" if not rep["differences"] else ""))
    for d in rep["differences"]:
        print("  " + d)
    return 0


def cmd_check_data(a):
    man, probs = check(a, a.deep)
    print(f"{a.data_root}: {len(man['files'])} files, {man['generator']['kind']} generator, {len(probs)} problems")
    for x in probs:
        print("  " + x)
    return 1 if probs else 0


def cmd_prepare(a):
    man, probs = check(a)
    if probs:
        print("inputs differ from their manifest, nothing is prepared:\n  " + "\n  ".join(probs))
        return 1
    os.makedirs(a.work, exist_ok=True)
    g = man["generator"]
    params, golden = data.draw_params(data.files_of(a.data_root), a.profile, g["log_interval"])
    params["inputs_sha256"] = core.sha256_file(p(a.data_root, "inputs.json"))
    params["tables"] = man["tables"]
    params["append"] = man.get("append")
    params["generator"] = {k: g.get(k) for k in ("kind", "name", "commit", "seed", "scale", "command")}
    json.dump(params, open(p(a.work, "params.json"), "w"), sort_keys=True)
    with gzip.open(p(a.work, "golden.json.gz"), "wt") as fh:
        json.dump(golden, fh)
    print(
        f"prepared {len(data.QUERY_IDS)} query types, {sum(len(v) for v in golden.values())} bindings, answers sha256 {params['answers_sha256'][:16]}"
    )
    return 0


def cmd_print_queries(a):
    params = read_json(p(a.work, "params.json"))
    out = [
        "# SQL text of the 15 devops query types",
        "",
        f"Written by us from the logical definitions (`time_series_lane/time_series_cells.py`); the same text runs on SQLite and DuckDB here and is the reference text for PostgreSQL. "
        f"Generator: {params['generator']['kind']}. First binding of each type, seed {params['seed']}.",
        "",
    ]
    for q in data.QUERY_IDS:
        out += [
            f"## {q}",
            "",
            tc.LOGICAL[q],
            "",
            "```sql",
            te.sql_text(q, params[q][0], params["cpu_fields"]),
            "```",
            "",
        ]
    text = "\n".join(out)
    if a.out:
        open(a.out, "w").write(text)
    else:
        print(text)
    return 0


def cmd_load(a):
    """One load with its index build, under the limit of its size (`core.load_supervised`), enforced from outside the process that loads."""
    return core.load_supervised(
        a.work, a.backend, p(a.work, "store", a.backend), tc.scale_name(a.profile), lambda: _load_body(a)
    )


def _load_body(a):
    _, probs = check(a)
    if probs:
        print("inputs differ from their manifest, nothing is loaded:\n  " + "\n  ".join(probs))
        return 1
    eng = make_engine(a.backend, a)
    core.track_resources(eng)
    store = p(a.work, "store", a.backend)
    info = eng.load(a.data_root, store)
    core.memory_peak.stage("check")  # what follows is the harness's own work
    man = read_json(p(a.data_root, "inputs.json"))
    want = {m: t["rows"] for m, t in man["tables"].items()}
    info.update(
        {
            "backend": a.backend,
            "scale": tc.scale_name(a.profile),
            "inputs_sha256": core.sha256_file(p(a.data_root, "inputs.json")),
            "ts_utc": core.now_utc(),
            "counts_equal_manifest": info["rows"] == want,
        }
    )
    core.write_load(store, info, eng)
    print(
        a.backend,
        "loaded in",
        round(info["build_s"], 1),
        "s",
        "counts match the manifest" if info["counts_equal_manifest"] else f"COUNTS DIFFER {info['rows']} vs {want}",
    )
    return 0 if info["counts_equal_manifest"] else 1


def stub_form(eng_cls, q):
    if q in eng_cls.CANNOT:
        return {"outcome": "cannot express", "error": eng_cls.CANNOT[q], "tried": []}
    return {"outcome": "not run", "error": eng_cls.reason, "tried": []}


def classify(eng):
    return lambda e: "syntax" if eng.is_syntax_error(e) else "error"


CHILD = """
import json, sys, time
sys.path[:0] = {paths!r}
import time_series_engines as te
e = te.ENGINES[{backend!r}](cpus={cpus!r}, mem_gb=1, durability={cls!r})
e.fresh = True
e.open(None, {run_dir!r}, True)
e.probe_prepare() if hasattr(e, "probe_prepare") else e.cx.execute("CREATE TABLE ck (x INTEGER)")
t0 = time.time()
for i in range({n}):
    e.probe_commit(i) if hasattr(e, "probe_commit") and hasattr(e, "probe_prepare") else e.cx.execute("INSERT INTO ck VALUES (1)")
t1 = time.time()
print(json.dumps({{"t0": t0, "t1": t1}}))
e.close()
"""


# An engine whose class is a setting of the process (`PROCESS_START_CLASS`: ArcadeDB's `txWalFlush` is a JVM argument, and a JVM starts once) reads each class back in a process of its own.
READBACK_CHILD = """
import json, sys
sys.path[:0] = {paths!r}
import time_series_engines as te
e = te.ENGINES[{backend!r}](cpus={cpus!r}, mem_gb={mem_gb}, durability={cls!r})
e.fresh = True
e.open(None, {run_dir!r}, True)
ok, bad = e.settings_ok()
fields = e.durability_fields()
e.close()
print("READBACK" + json.dumps({{"ok": ok, "bad": bad, "fields": fields}}, default=str))
"""


def readback_in_child(a, cls, run):
    import subprocess

    code = READBACK_CHILD.format(
        paths=[HERE, TL, EXP], backend=a.backend, cls=cls, run_dir=run, cpus=a.cpus, mem_gb=max(a.mem_gb, 1)
    )
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    lines = [x for x in r.stdout.splitlines() if x.startswith("READBACK")]
    if r.returncode or not lines:
        raise SystemExit(f"the read-back of {a.backend} at {cls} failed: {r.stderr[-400:]}")
    d = json.loads(lines[-1][len("READBACK") :])
    return d["ok"], d["bad"], d["fields"]


def durability_record(a, commits=300):
    """Per class (design 3.0): the setting read back from the running engine, and the durability calls per commit counted under a tracer in a short untimed pass of
    single-row autocommit inserts through the engine's own connection. Returns ({class: record}, ok). `ok` is False when a read-back differs or a count fails its
    rule; a tracer that cannot run is `not run` with its reason, never a pass."""
    out, ok_all = {}, True
    key = data.ENGINE_DESIGN_ROW.get(a.backend)
    # the isolate of the native build of ArcadeDB reads its arguments from this variable, and an argument already there wins (`_arcadedb_import.apply_native`): this process
    # has made its isolate at the first class it opened, so a child that must start at the other class begins without the variable (the JVM build has no such variable)
    os.environ.pop("ARCADEDB_NATIVE_ISOLATE_ARGS", None)
    for cls in [bc.BOUNDED] + ([bc.STRICT] if bc.has_check_cell(key) else []):
        run = p(a.work, "run", f"dur-{a.backend}-{cls}")
        if getattr(ENGINES[a.backend], "PROCESS_START_CLASS", False):
            ok, bad, fields = readback_in_child(a, cls, run)
        else:
            e = make_engine(a.backend, a, cls)
            e.fresh = True
            e.open(None, run, True)
            ok, bad = e.settings_ok()
            fields = e.durability_fields()
            e.close()
        shutil.rmtree(run, ignore_errors=True)
        if getattr(ENGINES[a.backend], "klass", "") == "served":
            counted = {
                "status": "not run",
                "reason": "a served engine: its sync calls are counted on the server side by the durability audit (docs/durability-audit.md), the tracer of this kit follows a client process",
            }
            check = {"class": cls, **counted}
        else:
            counted = bc.count_sync_calls(
                CHILD.format(
                    paths=[HERE, TL, EXP], backend=a.backend, cls=cls, run_dir=run + "-traced", n=commits, cpus=a.cpus
                ),
                commits,
                run + "-trace",
                cpus=a.cpus,
            )
            check = (
                bc.sync_check_for(key, cls, counted["calls"], counted["commits"])
                if "calls" in counted
                else {"class": cls, **counted}
            )
        out[cls] = {
            "settings_ok": ok,
            "differs": bad,
            "readback": fields["durability_readback"],
            "row_fields": fields,
            "sync_count": counted,
            "sync_check": check,
        }
        ok_all = ok_all and ok and check["status"] != "failed"
        for d in ("-traced", "-trace"):
            shutil.rmtree(run + d, ignore_errors=True)
        print(
            a.backend,
            cls,
            "settings read back",
            "ok" if ok else f"DIFFER {bad}",
            "|",
            check["status"],
            check.get("calls_per_commit", ""),
            check.get("reason", ""),
        )
    return out, ok_all


def cmd_qualify(a):
    """The untimed check, under the cap of one query (`core.CAP_S`) that a second process enforces: a query that is over it is on file as `over cap` and the check goes on with the next. An engine whose load passed its limit has nothing to check."""
    name = a.backend
    if core.load_over_cap_for_qualify(a.work, name):
        print(name, "load over cap: no queries to check")
        return 0
    return core.qualify_supervised(
        a.work,
        name,
        p(a.work, f"forms_{a.backend}.json"),
        lambda: _qualify_body(a),
        label=a.backend,
        scale=tc.scale_name(a.profile),
    )


def _qualify_body(a):
    params = read_json(p(a.work, "params.json"))
    golden = read_json(p(a.work, "golden.json.gz"), gz=True)
    man = read_json(p(a.data_root, "inputs.json"))
    fpath = p(a.work, f"forms_{a.backend}.json")
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    eng = make_engine(a.backend, a)
    run_dir = p(a.work, "run", "qualify-" + a.backend)
    eng.fresh = False
    core.open_loaded(eng, lambda: eng.open(p(a.work, "store", a.backend), run_dir, False), a.work, a.backend)
    ok, bad = eng.settings_ok()
    if not ok:
        print("settings differ:", bad)
        return 1
    eng.fields = params["cpu_fields"]
    for q in tc.QUERIES:
        if q in forms:
            continue
        if (
            q in eng.CANNOT
        ):  # a query type that the engine's documented tooling cannot express (design 3.8): a result, never run
            forms[q] = stub_form(type(eng), q)
            core.write_json_atomic(fpath, forms)
            print(a.backend, q, forms[q]["outcome"])
            continue
        forms[q] = tc.qualify_query(eng, q, params, golden, classify(eng))
        core.write_json_atomic(fpath, forms)
        print(a.backend, q, forms[q]["outcome"], forms[q].get("form", ""))
        core.reopen_after_kill(forms[q], eng)
    eng.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    # the bulk-loaded state is the manifest's (design 3.0); the strict class is read back from the running engine
    load = tc.qualify_load(
        lambda d: make_engine(a.backend, a, d),
        data.files_of(a.data_root),
        params["profile"],
        man["tables"],
        p(a.work, "run", "load-" + a.backend),
    )
    load["bulk_path"] = eng.BULK_PATH
    json.dump(load, open(p(a.work, f"load_{a.backend}.json"), "w"), indent=1)
    print(
        a.backend,
        "bulk load: equal to the manifest" if load["equal_to_manifest"] else "BULK LOAD DIFFERS FROM THE MANIFEST",
    )
    dur, dur_ok = durability_record(a)
    json.dump(dur, open(p(a.work, f"durability_{a.backend}.json"), "w"), indent=1, default=str)
    shutil.rmtree(p(a.work, "run"), ignore_errors=True)
    return 0 if load["equal_to_manifest"] and dur_ok else 1


def store_of_cell(work, cell):
    """The store a cell opens (a mixed pass checks it is on disk before it plans); an ingest cell builds a fresh one in its run folder and opens none."""
    return None if cell["workload"] in tc.INGEST else p(work, "store", cell["backend"])


def cmd_run_one(a):
    cell = json.loads(a.cell_json)
    eng = make_engine(
        cell["backend"], a, bc.class_of_cell(cell["durability_class"])
    )  # a read-only cell has no class: its engine is opened in the default
    fpath = p(a.work, f"forms_{cell['backend']}.json")
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    params = read_json(p(a.work, "params.json"))
    golden = read_json(p(a.work, "golden.json.gz"), gz=True)

    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)

    tc.execute(
        cell,
        eng,
        p(a.work, "store", cell["backend"]),
        a.run_dir,
        forms,
        params,
        golden,
        data.files_of(a.data_root),
        params["profile"],
        a.claim_cpus,
        emit,
        data.files_of(a.data_root, "append"),
    )
    shutil.rmtree(a.run_dir, ignore_errors=True)
    return 0


def study_cells(a):
    """The cells of the study with their forms; every cell of an engine whose load passed its limit carries the over-cap entry (no form: a static row)."""
    return core.with_load_over_cap(a.work, _study_cells(a))


def _study_cells(a):
    out = []
    only = set(a.only.split(",")) if a.only else None
    scale = tc.scale_name(a.profile)
    for b in a.backends.split(","):
        fp = p(a.work, f"forms_{b}.json")
        forms = read_json(fp) if os.path.exists(fp) else {}
        for c in tc.cell_list([b], scale):
            if only and c["workload"] not in only:  # a filter names the cell ids, `lastpoint.4clients` included
                continue
            w = tc.base_workload(c)
            if getattr(ENGINES[b], "STUB", False):
                f = stub_form(ENGINES[b], w)
            elif w in tc.INGEST:
                f = {
                    "form": "ingest",
                    "outcome": "answered",
                }  # a load has no form to qualify: its state is checked by `qualify`
            elif w == tc.APPEND:
                f = {"form": "append", "outcome": "answered"}  # checked after its own clock
            else:
                f = forms.get(w, {})
            out.append((c, f))
    return out


def mkctx(a):
    return {
        "work": a.work,
        "data_root": a.data_root,
        "mem_gb": a.mem_gb,
        "nice": a.nice,
        "solo_cpus": a.solo_cpus,
        "queue": {"budget_gb": a.budget_gb, "margin_mb": a.margin_mb},
        "no_cgroup": getattr(a, "no_cgroup", False),
        "claim_cpus": a.solo_cpus,
        "run_name": a.run_name,
        "served_backends": driver.served_of(
            ENGINES
        ),  # a served cell is charged for its client and its server in calibration (#678, #878)
        "allow_foreign": a.allow_foreign,
        "gate_c": 70.0,
        "gate_wait_s": a.gate_wait_s,
    }


def cmd_solo(a):
    missing = pagecache.helper_problem(ENGINES, a.backends.split(","))
    if missing:
        print(missing)
        return 1
    cs = study_cells(a)
    ctx = mkctx(a)
    driver.static_rows(ctx, [(c, f) for c, f in cs if not f.get("form")])
    driver.solo_pass(ctx, [(c, bool(f.get("form"))) for c, f in cs if not tc.is_check_cell(c)], reps=a.reps)
    check = [(c, bool(f.get("form"))) for c, f in cs if tc.is_check_cell(c)]
    if check:  # only the `strict` check cells, for the `solo` command (the mixed pass runs them like every other cell, design 3.0)
        driver.solo_pass(ctx, check, reps=tc.CHECK_REPS)
    return 0


def cmd_plan(a):
    rows = core.read_rows(p(a.work, "rows.jsonl"))
    sched = core.build_schedule(
        core.plan_stats(
            analyze.solo_stats(core.without_over_cap_loads(a.work, rows)),
            lambda: [core.cell_id(c) for c, f in study_cells(a) if not f.get("load_over_cap") and bool(f.get("form"))],
            getattr(a, "peak_fallback_gb", None),
            calibration=core.calibration_stats(rows),
        ),
        **core.calibration_first_kwargs(getattr(a, "calibration_first_gb", None)),
        **core.sq.needed_kwargs(a),
    )
    probs = core.schedule_check(sched)
    json.dump(sched, open(p(a.work, "schedule.json"), "w"), indent=1)
    print(
        f"schedule: {len(sched['needed'])} queued cells, {len(sched['cells'])} cells, {len(probs)} problems; schedule sha256 {core.sha256_file(p(a.work, 'schedule.json'))[:16]}"
    )
    for x in probs[:10]:
        print("  " + x)
    return 1 if probs and not a.allow_problems else 0


def parallel_lane(a):
    """(ctx, schedule, cells) of this lane's parallel pass: what `driver.parallel_pass` takes, and what a mixed pass (experiments/mixed_pass.py) merges."""
    sched = read_json(p(a.work, "schedule.json"))
    cs = study_cells(a)
    ctx = mkctx(a)
    # a cell with no form is not run: the pass writes its row itself (`driver.write_static_rows`), as the solo command did (#878)
    ctx["static"] = [(c, f) for c, f in cs if not f.get("load_over_cap") and not (bool(f.get("form")))]
    return ctx, sched, [c for c, f in cs if not f.get("load_over_cap") and bool(f.get("form"))]


def cmd_parallel(a):
    driver.parallel_pass(*parallel_lane(a))
    return 0


def cmd_analyze(a):
    rows = core.read_rows(p(a.work, "rows.jsonl"))
    sched = read_json(p(a.work, "schedule.json")) if os.path.exists(p(a.work, "schedule.json")) else {"classes": {}}
    v = analyze.verdicts(rows, sched.get("classes"), sched)
    v["loads"] = core.load_records(a.work)
    v["loads_over_cap"], over_cap_md = core.over_cap_notes(
        a.work
    )  # an engine whose load passed its limit shows as over cap, not as missing
    json.dump(v, open(p(a.work, "verdicts.json"), "w"), indent=1, default=str)
    open(p(a.work, "verdicts.md"), "w").write(analyze.table(v) + over_cap_md)
    print("cells", len(v["cells"]), "A/A", analyze.aa_summary(v))
    return 0


# ---------------------------------------------------------------- smoke


def outcome_table(rows, backends):
    """Cells x engines: the outcome of the one run of each cell (static rows included), generated from the rows file."""
    first = {}
    for r in rows:
        if r.get("mode") in ("solo", "static") and r.get("role") in ("data", "static"):
            first.setdefault((r["workload"], r["durability_class"], r["backend"]), r)
    order = tc.QUERIES + tc.INGEST + [tc.APPEND]
    cells = sorted(
        {(w, d) for w, d, _ in first},
        key=lambda x: (order.index(client_runner.split(x[0])[0]), client_runner.split(x[0])[1], x[0], x[1]),
    )
    lines = ["| cell | class | " + " | ".join(backends) + " |", "|---|---|" + "---|" * len(backends)]
    for w, d in cells:
        cols = []
        for b in backends:
            r = first.get((w, d, b))
            if r is None:
                cols.append("no row")
                continue
            o = r.get("outcome", "?")
            if r.get("form") and r.get("form_outcome") == "rewrite":
                o += f" ({r['form']})"
            if r.get("durability_flag"):
                o += f" [{r['durability_flag']}]"
            if "is a stub" in str(r.get("error")) or "not written in this kit" in str(r.get("error")):
                o = "stub"
            elif o != "answered" and r.get("error"):
                o += f": {str(r['error'])[:60]}"
            cols.append(o)
        lines.append(f"| {w} | {d} | " + " | ".join(cols) + " |")
    return "\n".join(lines)


def installed(name):
    return {"duckdb": importlib.util.find_spec("duckdb") is not None}.get(name, True)


def cmd_smoke(a):
    """Every step on a tiny stand-in data root: every cell once per engine (through the same child process as a study run), then the table of outcomes."""
    missing = pagecache.helper_problem(ENGINES, a.backends.split(","))
    if missing:
        print(missing)
        return 1
    # a smoke checks that every cell works, so a cell with a client count gets a short window; `MMDB_CLIENTS_RUN_S` still overrides it
    os.environ.setdefault(client_runner.RUN_ENV, "1")
    work = os.path.abspath(a.work)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    root = p(work, "data")
    man = data.generate(
        root, data.PROFILES[a.profile]["scale"], interval=data.PROFILES[a.profile]["interval"], standin=True
    )
    data.make_append(root, man, append_steps(a.profile))
    backends = [
        b for b in a.backends.split(",") if b in ENGINES and installed(b) or getattr(ENGINES.get(b), "STUB", False)
    ]
    sub = argparse.Namespace(
        data_root=root,
        work=p(work, "study"),
        cpus=a.cpus,
        mem_gb=a.mem_gb,
        profile=a.profile,
        solo_cpus=a.cpus,
        budget_gb=a.budget_gb,
        margin_mb=a.margin_mb,
        no_cgroup=getattr(a, "no_cgroup", False),
        nice=19,
        run_name="smoke",
        allow_foreign=True,
        gate_wait_s=1,
        backends=",".join(backends),
        only=a.only,
        reps=1,
        rounds="",
        allow_problems=True,
        deep=True,
    )
    os.makedirs(sub.work)
    errors = []
    cmd_check_data(sub)
    if cmd_prepare(sub):
        return 1
    for b in backends:
        if getattr(ENGINES[b], "STUB", False):
            continue
        sub.backend = b
        try:
            smoke_check.step(errors, b, "load", core.smoke_step(parser(), sub, "load", lambda: cmd_load(sub)))
            smoke_check.step(errors, b, "qualify", core.smoke_step(parser(), sub, "qualify", lambda: cmd_qualify(sub)))
        except Exception as e:
            smoke_check.note(errors, f"{b}: {type(e).__name__}: {str(e)[:300]}")
    cmd_solo(sub)
    rows = core.read_rows(p(sub.work, "rows.jsonl"))
    table = outcome_table(rows, backends)
    open(p(sub.work, "smoke_outcomes.md"), "w").write(table + "\n")
    print("\nOutcomes of one run of each cell (stand-in smoke data, never a result of the study):\n")
    print(table)
    if a.parallel:
        cmd_plan(sub)
        cmd_parallel(sub)
        cmd_analyze(sub)
    return smoke_check.finish(
        smoke_check.problems(
            core.read_rows(p(sub.work, "rows.jsonl")),
            [c for c, _ in study_cells(sub)],
            core.cell_id,
            smoke_check.declared_not_run(ENGINES, a.backends.split(",")),
            errors,
        )
    )


def parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(sp, study=False):
        sp.add_argument("--data-root", required=True, help="a data root: load/ and inputs.json")
        sp.add_argument(
            "--work", required=True, help="the study folder: stores, forms, params, rows, schedule, verdicts"
        )
        sp.add_argument("--cpus", default="0-5")
        sp.add_argument("--mem-gb", type=int, default=24)
        sp.add_argument("--profile", default="small", choices=sorted(data.PROFILES))
        if study:
            sp.add_argument("--backends", default=",".join(BACKENDS))
            sp.add_argument("--only", default="", help="comma list of workloads to keep (smoke)")
            sp.add_argument("--solo-cpus", default="0-11")
            sp.add_argument(
                "--budget-gb",
                type=float,
                default=None,
                help="parallel: the memory budget of the host in GiB, no default",
            )
            sp.add_argument(
                "--margin-mb",
                type=int,
                default=None,
                help="parallel: MiB added to the solo peak of a cell for its memory need, no default",
            )
            sp.add_argument(
                "--peak-fallback-gb",
                type=float,
                default=None,
                help="plan: a cell with no measured solo peak is queued at this memory cap (GiB) instead of staying solo only; the schedule records `peak_source`",
            )
            core.sq.add_needed_args(sp)
            sp.add_argument(
                "--calibration-first-gb",
                type=float,
                default=None,
                help="plan: with --peak-fallback-gb, a cell with no measured peak is first calibrated at this smaller memory cap (GiB) so several calibration runs fit the budget at once; a run that goes over it is calibrated again at the fallback cap. Without it every such cell is calibrated at the fallback cap",
            )
            sp.add_argument("--no-cgroup", action="store_true", help="smoke only: no cgroup memory limit per run")
            sp.add_argument("--nice", type=int, default=None)
            sp.add_argument("--run-name", default="unnamed")
            sp.add_argument(
                "--allow-foreign",
                action="store_true",
                help="smoke only: do not void runs for containers of other users",
            )
            sp.add_argument("--gate-wait-s", type=int, default=900)

    s = sub.add_parser("generate")
    s.add_argument("--data-root", required=True)
    s.add_argument(
        "--profile", default="small", choices=sorted(data.PROFILES), help="how many time steps `append/` holds"
    )
    s.add_argument("--scale", type=int, default=100, help="the number of hosts (TSBS --scale)")
    s.add_argument("--seed", type=int, default=data.GEN_SEED)
    s.add_argument("--use-case", default=data.USE_CASE, choices=sorted(data.USE_CASES))
    s.add_argument("--timestamp-start", default=data.START)
    s.add_argument("--timestamp-end", default=data.END)
    s.add_argument("--log-interval", default=data.INTERVAL)
    s.add_argument(
        "--tsbs-commit",
        default=None,
        help="the pinned commit of tsbs_generate_data (required when the real binary runs)",
    )
    s.add_argument(
        "--adopt",
        default=None,
        help="a data kit folder (with load/) made by the real generator: use its data without the binary; needs --adopt-record and --tsbs-commit",
    )
    s.add_argument(
        "--adopt-record", default=None, help="the kit's tsbs_result.json: its commit, command and SHA-256 must match"
    )
    s.add_argument(
        "--standin",
        action="store_true",
        help="write the stand-in even when the real binary is on PATH (tests and smoke only)",
    )
    s.set_defaults(f=cmd_generate)
    s = sub.add_parser("shape-check")
    s.add_argument("--file", required=True, help="a .lp.gz file")
    s.set_defaults(f=cmd_shape_check)
    s = sub.add_parser("check-data")
    common(s)
    s.add_argument("--deep", action="store_true", help="also re-read the data and compare the row hashes")
    s.set_defaults(f=cmd_check_data)
    s = sub.add_parser("prepare")
    common(s)
    s.set_defaults(f=cmd_prepare)
    s = sub.add_parser("print-queries")
    s.add_argument("--work", required=True)
    s.add_argument("--out", default="")
    s.set_defaults(f=cmd_print_queries)
    s = sub.add_parser("load")
    common(s)
    s.add_argument("--backend", required=True, choices=list(te.ENGINES))
    s.set_defaults(f=cmd_load)
    s = sub.add_parser("qualify")
    common(s)
    s.add_argument("--backend", required=True, choices=list(te.ENGINES))
    s.set_defaults(f=cmd_qualify)
    s = sub.add_parser("run-one")
    common(s)
    s.add_argument("--cell-json", required=True)
    s.add_argument("--claim-cpus", required=True)
    s.add_argument("--run-dir", required=True)
    s.set_defaults(f=cmd_run_one)
    s = sub.add_parser("solo")
    common(s, True)
    s.add_argument("--reps", type=int, default=core.N_RUNS)
    s.set_defaults(f=cmd_solo)
    s = sub.add_parser("plan")
    common(s, True)
    s.add_argument("--allow-problems", action="store_true")
    s.set_defaults(f=cmd_plan)
    s = sub.add_parser("parallel")
    common(s, True)
    s.set_defaults(f=cmd_parallel)
    s = sub.add_parser("analyze")
    common(s, True)
    s.set_defaults(f=cmd_analyze)
    s = sub.add_parser("smoke")
    s.add_argument("--work", required=True)
    s.add_argument("--backends", default=",".join(BACKENDS))
    s.add_argument("--profile", default="smoke", choices=sorted(data.PROFILES))
    s.add_argument("--cpus", default="0-5")
    s.add_argument("--budget-gb", type=float, default=None)
    s.add_argument("--margin-mb", type=int, default=None)
    s.add_argument("--mem-gb", type=int, default=2)
    s.add_argument("--only", default="", help="comma list of workloads to keep")
    s.add_argument(
        "--parallel", action="store_true", help="also plan, run the parallel pass and analyze (slow: every cell again)"
    )
    s.set_defaults(f=cmd_smoke)
    return ap


def main(argv=None):
    setup()
    a = parser().parse_args(argv)
    return core.run_step(a, argv)


if __name__ == "__main__":
    sys.exit(main())
