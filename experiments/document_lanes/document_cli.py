#!/usr/bin/env python3
"""The document lanes: one command for every step of the study (rules in PREREG-document-lanes.md, steps in docs/reproduce-next.md, cell `document_lanes`).

  make-inputs  build a data root from the sampling kit's small size, its id ranks and its pool (the loaded works and the insert set)
  make-synth   a synthetic data root of OpenAlex-shaped works (tests and smoke only, never a study input)
  check-data   verify the data root against its SHA-256 manifest (`inputs.json`)
  prepare      draw the seeded parameters and compute the expected answers (the oracle) and the original records of the touched keys
  load         load one engine once into a store
  qualify      untimed: pick each cell's form per engine and check its answer (writes forms_<engine>.json)
  capabilities untimed: replace a document, rollback, distinct nested values, join-like lookup, time to live, text search (works or cannot)
  durability   untimed: the setting read back at each class and the durability calls per commit under a tracer (design 3.0), in-process engines
  solo / plan / parallel / analyze   the passes of the table lanes, unchanged (table_driver, table_core, table_analyze), over these cells
  run-one      (internal) one run in this process, prints one ROW line
  smoke        every step on a tiny data root: every cell once per engine, then the cells and outcomes table

Run with the engines' packages in one environment, for example
  uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.55.0 --with arcadedb-jvm==26.12.1.post1 --with 'psycopg[binary]==3.3.11' --with python-arango==8.4.0 --with 'surrealdb[embedded]==3.0.0' --with elasticsearch==9.6.2 python -I document_lanes/document_cli.py ...
"""

import argparse
import gzip
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
EXP = os.path.dirname(HERE)
for p_ in (HERE, TL, EXP):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import document_cells as dc  # noqa: E402
import client_runner  # noqa: E402
import document_data as data  # noqa: E402
import document_engines as de  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
import table_engines as tengines  # noqa: E402
import bounded_class as bc  # noqa: E402
import pagecache  # noqa: E402
import smoke_check  # noqa: E402


def setup():
    """Tell the shared harness this lane family before anything reads a cell id: rows say document_lanes/1, the schedule gives the OLTP cells 20 runs per side
    (as the table lanes' registration), the A/A control pools over the two lanes, and the driver starts this file for a run. Called by `main`, never at
    import, so a test session that also imports the table lanes keeps their settings."""
    core.HARNESS = dc.HARNESS
    core.use_lanes((dc.LANE_OLAP, dc.LANE_OLTP), (dc.LANE_OLTP,))
    driver.CLI = os.path.abspath(__file__)


ENGINES = {**de.ENGINES, **de.STUBS}
BACKENDS = list(de.ENGINES) + list(de.STUBS)
SCALE = "openalex_small"


def p(work, *a):
    return os.path.join(work, *a)


def read_json(path, gz=False):
    with gzip.open(path, "rt") if gz else open(path) as fh:
        return json.load(fh)


def make_engine(name, a, durability=None):
    return ENGINES[name](
        cpus=a.cpus, mem_gb=a.mem_gb, durability=durability or getattr(a, "durability", tengines.CLASS_BOUNDED)
    )


def check(a):
    man = read_json(p(a.data_root, "inputs.json"))
    probs = core.verify_inputs(a.data_root, man)
    return man, probs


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
    params, golden = data.draw_params(
        data.files_of(a.data_root, "load"), data.files_of(a.data_root, "insert"), a.profile
    )
    params["inputs_sha256"] = core.sha256_file(p(a.data_root, "inputs.json"))
    json.dump(params, open(p(a.work, "params.json"), "w"), sort_keys=True)
    with gzip.open(p(a.work, "golden.json.gz"), "wt") as fh:
        json.dump(golden, fh)
    print(
        "prepared",
        {
            k: len(v) if isinstance(v, list) else (len(v["keys"]) if isinstance(v, dict) and "keys" in v else v)
            for k, v in params.items()
            if k[0] == "designed" and not k.startswith("expected")
        },
    )
    return 0


def cmd_load(a):
    """One load with its index build, under the limit of its size (`core.load_supervised`), enforced from outside the process that loads."""
    return core.load_supervised(a.work, a.backend, p(a.work, "store", a.backend), SCALE, lambda: _load_body(a))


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
    info.update(
        {
            "backend": a.backend,
            "scale": SCALE,
            "inputs_sha256": core.sha256_file(p(a.data_root, "inputs.json")),
            "ts_utc": core.now_utc(),
        }
    )
    core.write_load(store, info, eng)
    print(a.backend, "loaded in", round(info["build_s"], 1), "s", info["rows"])
    return 0


def stub_form(eng_cls):
    return {"outcome": "not run", "error": eng_cls.reason, "tried": []}


def classify(eng):
    return lambda e: "syntax" if eng.is_syntax_error(e) else "error"


def cmd_qualify(a):
    """The untimed check, under the cap of one query (`core.CAP_S`) that a second process enforces: a query that is over it is on file as `over cap` and the check goes on with the next. An engine whose load passed its limit has nothing to check."""
    name = a.backend
    if core.load_over_cap_for_qualify(a.work, name):
        print(name, "load over cap: no queries to check")
        return 0
    return core.qualify_supervised(
        a.work, name, p(a.work, f"forms_{a.backend}.json"), lambda: _qualify_body(a), label=a.backend, scale=SCALE
    )


def _qualify_body(a):
    params = read_json(p(a.work, "params.json"))
    golden = read_json(p(a.work, "golden.json.gz"), gz=True)
    ins = data.files_of(a.data_root, "insert")
    fpath = p(a.work, f"forms_{a.backend}.json")
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    eng = make_engine(a.backend, a)
    run_dir = p(a.work, "run", "qualify-" + a.backend)
    core.open_loaded(eng, lambda: eng.open(p(a.work, "store", a.backend), run_dir, True), a.work, a.backend)
    ok, bad = eng.settings_ok()
    if not ok:
        print("settings differ:", bad)
        eng.close()
        return 1
    for wl in dc.QUALIFY_ORDER:
        if wl in forms:
            continue
        forms[wl] = dc.qualify_cell(eng, wl, params, golden, ins, params["profile"], classify(eng))
        core.write_json_atomic(fpath, forms)
        print(a.backend, wl, forms[wl]["outcome"], forms[wl].get("form", ""))
        core.reopen_after_kill(forms[wl], eng)
    eng.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    return 0


def cmd_capabilities(a):
    """The capability rows of an engine, read on its loaded store. An engine whose load passed its limit has no store to open, so it has no
    capability rows: the step says so and goes on, as `qualify` does. The read runs under the load limit of its size (`core.check_supervised`), enforced from outside."""
    if core.load_over_cap(a.work, a.backend):
        print(a.backend, "load over cap: no store to read the capabilities from")
        return 0
    return core.check_supervised(a.work, "capabilities", a.backend, SCALE, lambda: _capabilities_body(a))


def _capabilities_body(a):
    if core.load_over_cap(a.work, a.backend):  # also the smoke, which calls the body in its own child
        print(a.backend, "load over cap: no store to read the capabilities from")
        return 0
    params = read_json(p(a.work, "params.json"))
    golden = read_json(p(a.work, "golden.json.gz"), gz=True)
    eng = make_engine(a.backend, a)
    core.track_resources(eng, begin_load=False)
    run_dir = p(a.work, "run", "caps-" + a.backend)
    eng.open(p(a.work, "store", a.backend), run_dir, True)
    sample = golden[params["D01"]["keys"][0]]
    caps = dc.capability_rows(eng, sample)
    eng.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    json.dump(caps, open(p(a.work, f"capabilities_{a.backend}.json"), "w"), indent=1)
    for k, v in caps.items():
        print(a.backend, k, v["status"], (v.get("statement") or v.get("error") or "")[:90])
    return 0


def cmd_readback(a):
    """Untimed: the class applied at open and read back from the running engine on the loaded store, at `bounded` and, where the engine has a check cell, at `strict` (#329). Writes
    `durability_readback_<backend>.json`; exit 1 when a class read back differs from the class applied."""
    os.makedirs(a.work, exist_ok=True)
    name = a.backend + (f".{a.only_class}" if a.only_class else "")  # an engine that reads one class per process
    return core.check_supervised(a.work, "readback", name, SCALE, lambda: _readback_body(a))


def _readback_body(a):
    classes = [tengines.CLASS_BOUNDED] + ([tengines.CLASS_STRICT] if ENGINES[a.backend].has_check_cell() else [])
    return bc.readback_classes(
        p(a.work, f"durability_readback_{a.backend}.json"),
        classes,
        lambda cls: core.tracked(make_engine(a.backend, a, cls)),
        lambda eng, run_dir: eng.open(p(a.work, "store", a.backend), run_dir, True),
        lambda cls: p(a.work, "run", f"readback-{a.backend}-{cls}"),
        a.only_class,
    )


def cmd_durability(a):
    """Untimed: per class, the setting read back from the opened engine and the durability calls per commit under a tracer (design 3.0). In-process engines;
    the document engines are the table engines with another schema, so the probe is theirs."""
    os.makedirs(a.work, exist_ok=True)
    return core.check_supervised(a.work, "durability", a.backend, SCALE, lambda: _durability_body(a))


def _durability_body(a):
    if (
        de.ENGINES[a.backend].klass == "served"
    ):  # a served engine's calls are counted on the server side (docs/durability-audit.md), not under this tracer
        out = {
            "status": "not run",
            "reason": f"{a.backend} is a served engine: its calls are counted on the server side by the durability audit (docs/durability-audit.md), not under this tracer",
        }
    else:
        out = dc.tcells.durability_check(a.backend, a.cpus, a.work, a.commits)
    json.dump(out, open(p(a.work, f"durability_{a.backend}.json"), "w"), indent=1, default=str)
    return (
        1
        if any(
            not v.get("settings_ok", True) or v.get("sync_check", {}).get("status") == "failed"
            for v in out.values()
            if isinstance(v, dict)
        )
        else 0
    )


def cmd_run_one(a):
    cell = json.loads(a.cell_json)
    # the engine runs at the class of its cell; a read has no class and runs at the one class of the study
    eng = make_engine(cell["backend"], a, None if cell["durability_class"] == "-" else cell["durability_class"])
    fpath = p(a.work, f"forms_{cell['backend']}.json")
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    params = read_json(p(a.work, "params.json"))
    golden = read_json(p(a.work, "golden.json.gz"), gz=True)

    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)

    dc.execute(
        cell,
        eng,
        p(a.work, "store", cell["backend"]),
        a.run_dir,
        forms,
        params,
        golden,
        data.files_of(a.data_root, "insert"),
        params["profile"],
        a.claim_cpus,
        emit,
    )
    shutil.rmtree(a.run_dir, ignore_errors=True)
    return 0


def study_cells(a):
    """The cells of the study with their forms; every cell of an engine whose load passed its limit carries the over-cap entry (no form: a static row)."""
    return core.with_load_over_cap(a.work, _study_cells(a))


def _study_cells(a):
    out = []
    only = set(a.only.split(",")) if a.only else None
    for b in a.backends.split(","):
        fp = p(a.work, f"forms_{b}.json")
        forms = read_json(fp) if os.path.exists(fp) else {}
        for c in dc.cell_list([b], SCALE):
            if only and c["workload"] not in only:  # a filter names the cell ids, `D01.8clients` included
                continue
            f = (
                stub_form(ENGINES[b])
                if getattr(ENGINES[b], "STUB", False)
                else forms.get(client_runner.split(c["workload"])[0], {})
            )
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
    driver.solo_pass(ctx, [(c, bool(f.get("form"))) for c, f in cs], reps=a.reps, check_reps=core.CHECK_RUNS)
    return 0


def cmd_plan(a):
    rows = core.without_over_cap_loads(
        a.work, core.read_rows(p(a.work, "rows.jsonl"))
    )  # no cell of an engine whose load is over cap is queued
    sched = core.build_schedule(
        core.plan_stats(
            analyze.solo_stats(rows),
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
    aa = v["aa"] or {}
    ratio = f", ratio {aa['ratio']:.3f}" if "ratio" in aa else ""
    print("cells", len(v["cells"]), "A/A", aa.get("verdict", "none"), ratio.lstrip(", "))
    return 0


def cmd_make_synth(a):
    man = data.write_synthetic(a.data_root, a.n_load, a.n_insert, seed=a.seed)
    print(f"synthetic data root {a.data_root}: {len(man['files'])} files")
    return 0


def cmd_make_inputs(a):
    """The loaded works are the `--k` lowest ranks of the kit's pool, read from its small folder; the insert set is the next `--n-insert` ranks. A small file with only loaded works is
    linked; one that holds others too (a folder made for a larger size) is copied without them. The counts are checked, and `works` in inputs.json records `--k`."""
    import csv

    out = a.data_root
    os.makedirs(p(out, "load"), exist_ok=True)
    os.makedirs(p(out, "insert"), exist_ok=True)
    for old in data.files_of(out, "load"):
        os.unlink(old)  # a link or an earlier copy: the pool is not touched
    ranks = []
    with gzip.open(a.ids, "rt") as fh:
        rd = csv.reader(fh, delimiter="\t")
        next(rd)
        for i, h, part in rd:
            ranks.append((int(h, 16), i))
    ranks.sort()
    loaded = {i for _, i in ranks[: a.k]}
    n = 0
    for f in sorted(os.listdir(a.small)):
        if f.endswith(".jsonl.gz"):
            lines = list(data.iter_lines([p(a.small, f)]))
            keep = [ln for ln in lines if json.loads(ln)["id"] in loaded]
            n += len(keep)
            if len(keep) == len(lines):
                os.symlink(os.path.abspath(p(a.small, f)), p(out, "load", f))
            elif keep:
                with gzip.GzipFile(p(out, "load", f), "wb", mtime=0) as g:
                    g.writelines(ln + b"\n" for ln in keep)
    if n != a.k:
        print(f"the small folder gives {n} of the {a.k} works to load")
        return 1
    want = {i for _, i in ranks[a.k : a.k + a.n_insert]}
    got = []
    for f in sorted(os.listdir(a.pool)):
        if f.endswith(".jsonl.gz"):
            for ln in data.iter_lines([p(a.pool, f)]):
                if json.loads(ln)["id"] in want:
                    got.append((json.loads(ln)["id"], ln))
    got.sort(key=lambda t: t[0])
    if len(got) != a.n_insert:
        print(f"the pool gives {len(got)} of the {a.n_insert} works to insert")
        return 1
    with gzip.GzipFile(p(out, "insert", "inserts_0000.jsonl.gz"), "wb", mtime=0) as g:
        for _, ln in got:
            g.write(ln + b"\n")
    man = data.write_manifest(out, works=n)
    print(
        f"{len(man['files'])} files, {n} works to load, {len(got)} insert works (ranks {a.k + 1} to {a.k + a.n_insert} of the pool)"
    )
    return 0


# ---------------------------------------------------------------- smoke


def outcome_table(rows, backends):
    """Cells x engines: the outcome of the one run of each cell (static rows included), generated from the rows file."""
    first = {}
    for r in rows:
        if r.get("mode") in ("solo", "static") and r.get("role") in ("data", "static"):
            first.setdefault((r["workload"], r["durability_class"], r["backend"]), r)
    cells = [
        (w, d)
        for w, d in sorted(
            {(w, d) for w, d, _ in first},
            key=lambda x: (
                (dc.OLTP_READ + dc.OLAP + dc.OLTP_WRITE).index(client_runner.split(x[0])[0]) * 3
                + (x[1] == "strict")
                + client_runner.split(x[0])[1]
            ),
        )
    ]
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
            if r.get("scan"):
                o += " scan"
            if "is a stub" in str(r.get("error")):
                o = "stub"
            elif o not in ("answered", "answered scan") and r.get("error"):
                o += f": {str(r['error'])[:60]}"
            cols.append(o)
        lines.append(f"| {w} | {d} | " + " | ".join(cols) + " |")
    return "\n".join(lines)


def cmd_smoke(a):
    """Every step on a tiny data root: every cell once per engine (through the same child process as a study run), then the table of outcomes."""
    missing = pagecache.helper_problem(ENGINES, a.backends.split(","))
    if missing:
        print(missing)
        return 1
    work = os.path.abspath(a.work)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    root = a.pool or p(work, "data")
    if not a.pool:
        data.write_synthetic(root, a.n_load, a.n_insert)
    else:
        data.write_manifest(root)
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
        backends=a.backends,
        only=a.only,
        reps=1,
        allow_problems=True,
    )
    os.makedirs(sub.work)
    errors = []
    cmd_check_data(sub)
    if cmd_prepare(sub):
        return 1
    real = [b for b in a.backends.split(",") if not getattr(ENGINES[b], "STUB", False)]
    for b in real:
        sub.backend = b
        try:
            smoke_check.step(errors, b, "load", core.smoke_step(parser(), sub, "load", lambda: cmd_load(sub)))
            smoke_check.step(errors, b, "qualify", core.smoke_step(parser(), sub, "qualify", lambda: cmd_qualify(sub)))
            smoke_check.step(
                errors,
                b,
                "capabilities",
                core.smoke_step(
                    parser(), sub, "capabilities", lambda: core.run_in_child(lambda: _capabilities_body(sub))
                ),
            )  # in a child: an embedded engine's Java VM must not start in this process, which forks the next load (#862)
        except Exception as e:
            smoke_check.note(errors, f"{b}: {type(e).__name__}: {str(e)[:300]}")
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
        sp.add_argument("--data-root", required=True, help="a data root: load/, insert/ and inputs.json")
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

    s = sub.add_parser("check-data")
    common(s)
    s.set_defaults(f=cmd_check_data)
    s = sub.add_parser("prepare")
    common(s)
    s.set_defaults(f=cmd_prepare)
    s = sub.add_parser("load")
    common(s)
    s.add_argument("--backend", required=True, choices=list(de.ENGINES))
    s.set_defaults(f=cmd_load)
    s = sub.add_parser("qualify")
    common(s)
    s.add_argument("--backend", required=True, choices=list(de.ENGINES))
    s.set_defaults(f=cmd_qualify)
    s = sub.add_parser("capabilities")
    common(s)
    s.add_argument("--backend", required=True, choices=list(de.ENGINES))
    s.set_defaults(f=cmd_capabilities)
    s = sub.add_parser("readback")
    common(s)
    s.add_argument("--backend", required=True, choices=list(de.ENGINES))
    s.add_argument("--only-class", default="", choices=["", "bounded", "strict"])
    s.set_defaults(f=cmd_readback)
    s = sub.add_parser("durability")
    s.add_argument("--work", required=True)
    s.add_argument("--backend", required=True, choices=list(de.ENGINES))
    s.add_argument("--cpus", default="14,15")
    s.add_argument("--commits", type=int, default=300)
    s.add_argument("--mem-gb", type=int, default=24)  # the limit of the step's scope
    s.set_defaults(f=cmd_durability)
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
    s = sub.add_parser("make-synth")
    s.add_argument("--data-root", required=True)
    s.add_argument("--n-load", type=int, default=300)
    s.add_argument("--n-insert", type=int, default=100)
    s.add_argument("--seed", type=int, default=1)
    s.set_defaults(f=cmd_make_synth)
    s = sub.add_parser("make-inputs")
    s.add_argument("--data-root", required=True)
    s.add_argument("--small", required=True, help="the kit's small/ folder")
    s.add_argument("--pool", required=True, help="the kit's pool folder")
    s.add_argument("--ids", required=True, help="the kit's pool_ids.tsv.gz")
    s.add_argument("--k", type=int, default=500_000, help="works in the small size")
    s.add_argument("--n-insert", type=int, default=12_000)
    s.set_defaults(f=cmd_make_inputs)
    s = sub.add_parser("smoke")
    s.add_argument("--work", required=True)
    s.add_argument("--pool", default="", help="a data root (load/ and insert/) instead of the synthetic one")
    s.add_argument("--backends", default=",".join(BACKENDS))
    s.add_argument("--profile", default="smoke", choices=sorted(data.PROFILES))
    s.add_argument("--cpus", default="0-5")
    s.add_argument("--budget-gb", type=float, default=None)
    s.add_argument("--margin-mb", type=int, default=None)
    s.add_argument("--mem-gb", type=int, default=2)
    s.add_argument("--n-load", type=int, default=300)
    s.add_argument("--n-insert", type=int, default=100)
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
