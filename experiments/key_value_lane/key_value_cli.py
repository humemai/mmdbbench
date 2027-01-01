#!/usr/bin/env python3
"""The key-value lane: one command for every step of the study (rules in PREREG-key-value-lane.md, steps in docs/reproduce-next.md, cell `key_value_lane`).

  make-inputs  generate the request traces of workloads A to F for a profile into a data root, with `inputs.json` (bytes and SHA-256 of every trace)
  check-data   verify the data root against its SHA-256 manifest
  prepare      read the traces back, check them against the manifest and write `params.json` (trace hashes, operation counts, the digest of the load)
  load         load one engine once into a store by its documented bulk path, and check the digest of the loaded table
  integrity    untimed: every record of a loaded store against the data-integrity template, and its digest against the load's
  qualify      untimed: pick each operation's form per engine and check its answer (writes forms_<engine>.json)
  sync-check   untimed: count sync calls (strace) against commits of one engine at one class: well under one per commit at bounded, at least one at strict (design 3.0)
  solo / plan / parallel / analyze   the passes of the table lanes, unchanged (table_driver, table_core, table_analyze), over these cells
  run-one      (internal) one run in this process, prints one ROW line

A client of a timed run is a process (spawn), one engine session each; `--client-mode threads` is an opt-in that is not used for registered numbers.
  smoke        every step on a tiny data root: every cell once per engine, then the cells and outcomes table

Run with the engines' packages in one environment, for example
  uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.55.0 --with redis==8.2.1 python -I key_value_lane/key_value_cli.py ...
"""

import argparse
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

import bounded_class as bc  # noqa: E402
import pagecache  # noqa: E402
import smoke_check  # noqa: E402
import key_value_cells as kc  # noqa: E402
import key_value_data as data  # noqa: E402
import key_value_durability as kd  # noqa: E402
import key_value_engines as ke  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402


def setup():
    """Tell the shared harness this lane before anything reads a cell id: rows say key_value_lane/1, every cell of the lane is an OLTP cell (20 runs per side, as the
    table lanes' registration), and the driver starts this file for a run. Called by `main`, never at import, so a test session that also imports the table
    lanes keeps their settings."""
    core.HARNESS = kc.HARNESS
    core.use_lanes((kc.LANE,), (kc.LANE,))
    driver.CLI = os.path.abspath(__file__)


ENGINES = {**ke.ENGINES, **ke.STUBS}
BACKENDS = list(ke.ENGINES) + list(ke.STUBS)


def p(work, *a):
    return os.path.join(work, *a)


def read_json(path):
    with open(path) as fh:
        return json.load(fh)


def make_engine(name, a, durability=None):
    durability = durability or getattr(a, "durability", kd.DEFAULT_CLASS)
    if durability not in kd.CLASSES:
        raise SystemExit(
            f"durability class {durability!r} is not registered: the classes are {', '.join(kd.CLASSES)} (design 3.0); pass one of them or leave the option out for `{kd.DEFAULT_CLASS}`"
        )
    return (
        ENGINES[name](cpus=a.cpus, mem_gb=a.mem_gb, durability=durability)
        if not getattr(ENGINES[name], "STUB", False)
        else ENGINES[name](cpus=a.cpus, mem_gb=a.mem_gb)
    )


def workloads_of(a):
    """The workload letters of the cells: `--workloads`, else the timed design (all six, so `--only` can name any letter). A letter outside A to F, or an `--only` letter that `--workloads` leaves out, is refused: a run never silently has no cells."""
    given = tuple(x for x in str(getattr(a, "workloads", "")).split(",") if x)
    only = tuple(x for x in str(getattr(a, "only", "")).split(",") if x)
    bad = [x for x in given + only if x not in data.RUN_ORDER]
    if bad:
        sys.exit(f"unknown workload letter(s) {','.join(bad)}: the workloads are {','.join(sorted(data.RUN_ORDER))}")
    if given:
        missing = [x for x in only if x not in given]
        if missing:
            sys.exit(f"--only {','.join(missing)} is not in --workloads {','.join(given)}: no cell would run")
        return given
    return kc.TIMED_WORKLOADS


def clients_of(a):
    return tuple(int(x) for x in str(getattr(a, "clients", "")).split(",") if x) or kc.CLIENT_COUNTS


def check(a):
    man = read_json(p(a.data_root, "inputs.json"))
    return man, core.verify_inputs(a.data_root, man)


def cmd_make_inputs(a):
    man = data.write_inputs(a.data_root, a.profile, seed=a.seed)
    print(
        f"data root {a.data_root}: {len(man['files'])} traces, {man['recordcount']} records, {man['operationcount']} operations (+{man['warm']} warm) each"
    )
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
    traces = {}
    for w in man["workloads"]:
        rel = os.path.relpath(data.trace_path(a.data_root, w), a.data_root)
        t = data.read_trace(p(a.data_root, rel))
        h = t.header
        if (h["recordcount"], h["operationcount"], h["seed"], h["workload"]) != (
            man["recordcount"],
            man["operationcount"],
            man["seed"],
            w,
        ):
            print(f"trace {w} does not match its manifest")
            return 1
        traces[w] = {
            "file": rel,
            "sha256": man["files"][rel]["sha256"],
            "length": len(t),
            "ops": data.op_counts(t),
            "expected_count": data.expected_count(t),
        }
    params = {
        "profile": man["profile"],
        "seed": man["seed"],
        "recordcount": man["recordcount"],
        "operationcount": man["operationcount"],
        "warm": man["warm"],
        "traces": traces,
        "load_digest": data.expected_load_digest(man["recordcount"]),
        "inputs_sha256": core.sha256_file(p(a.data_root, "inputs.json")),
    }
    json.dump(params, open(p(a.work, "params.json"), "w"), sort_keys=True, indent=1)
    print("prepared", {w: t["ops"] for w, t in traces.items()}, "load digest", params["load_digest"]["digest"][:16])
    return 0


def cmd_load(a):
    """One load with its index build, under the limit of its size (`core.load_supervised`), enforced from outside the process that loads."""
    return core.load_supervised(a.work, a.backend, p(a.work, "store", a.backend), kc.SCALE, lambda: _load_body(a))


def _load_body(a):
    _, probs = check(a)
    if probs:
        print("inputs differ from their manifest, nothing is loaded:\n  " + "\n  ".join(probs))
        return 1
    params = read_json(p(a.work, "params.json"))
    eng = make_engine(a.backend, a)
    core.track_resources(eng)
    why = ENGINES[a.backend].unavailable_reason()
    if why:
        stale = p(a.work, "store", a.backend, "load.json")
        if os.path.exists(
            stale
        ):  # an earlier load's record is not this load's outcome: integrity must see "not loaded"
            os.remove(stale)
        print(f"{a.backend}: skipped, {why}")
        return 0
    # the state the runs use is the bulk load, checked against the digest the generator gives
    store = p(a.work, "store", a.backend)
    info = eng.load(a.data_root, store)
    core.memory_peak.stage("check")  # what follows is the harness's own work
    info["digest_ok"] = (
        info.get("digest") == params["load_digest"]["digest"]
        and info.get("digest_rows") == params["load_digest"]["rows"]
    )
    info.update(
        {"backend": a.backend, "scale": kc.SCALE, "inputs_sha256": params["inputs_sha256"], "ts_utc": core.now_utc()}
    )
    core.write_load(store, info, eng)
    print(
        a.backend,
        "loaded by",
        info["ingest_path"],
        "in",
        round(info["build_s"], 1),
        "s",
        info["rows"],
        "digest",
        "equal to the oracle's" if info["digest_ok"] else "DIFFERS",
    )
    return 0 if info["digest_ok"] else 1


def cmd_integrity(a):
    """Every record of the loaded store against the template of YCSB's `dataintegrity=true`, and the digest against the oracle's. The scan runs under the load limit of
    its size (`core.check_supervised`), enforced from outside: a store that cannot be scanned in time is on file as `check_over_cap_integrity_<backend>.json`."""
    return core.check_supervised(a.work, "integrity", a.backend, kc.SCALE, lambda: _integrity_body(a))


def _integrity_body(a):
    # the load decides: no load.json means its load skipped, so there is nothing to check; a loaded engine
    # that is unreachable now owes the check, so that fails
    if not os.path.exists(p(a.work, "store", a.backend, "load.json")):
        print(f"{a.backend}: skipped, its load did not run")
        return 0
    why = ENGINES[a.backend].unavailable_reason()
    if why:
        print(f"{a.backend}: loaded, but unavailable now ({why}), integrity not run")
        return 1
    params = read_json(p(a.work, "params.json"))
    eng = make_engine(a.backend, a)
    core.track_resources(eng, begin_load=False)
    eng.open(p(a.work, "store", a.backend), p(a.work, "run", "integrity-" + a.backend), False)
    n, bad = 0, []
    for k, rec in eng.rows():
        n += 1
        ok, why = data.check_record(k, rec, params["seed"])
        if not ok and len(bad) < 5:
            bad.append(f"{k}: {why}")
    dig = eng.digest()
    eng.close()
    shutil.rmtree(p(a.work, "run", "integrity-" + a.backend), ignore_errors=True)
    same = dig == params["load_digest"]
    print(f"{a.backend}: {n} records, {len(bad)} wrong, digest {'equal' if same else 'DIFFERS'}")
    for x in bad:
        print("  " + x)
    return 0 if not bad and same and n == params["recordcount"] else 1


def classify(eng):
    return lambda e: "syntax" if eng.is_syntax_error(e) else "error"


def require_loaded(a, backend):
    """A backend whose load skipped has no store: say so, not a FileNotFoundError from opening it. A RuntimeError, so that `smoke` reports it and goes on to the next backend."""
    if not os.path.exists(p(a.work, "store", backend, "load.json")):
        why = ENGINES[backend].unavailable_reason()
        raise RuntimeError(
            f"{backend}: its load did not run (`load` printed '{backend}: skipped, <reason>'), so there is no store to open"
            + (f"; now: {why}" if why else "")
        )


def cmd_qualify(a):
    """The untimed check, under the cap of one query (`core.CAP_S`) that a second process enforces: a query that is over it is on file as `over cap` and the check goes on with the next. An engine whose load passed its limit has nothing to check."""
    name = a.backend
    if core.load_over_cap_for_qualify(a.work, name):
        print(name, "load over cap: no queries to check")
        return 0
    require_loaded(a, a.backend)  # here, not in the child: the caller gets the error itself
    return core.qualify_supervised(
        a.work,
        name,
        p(a.work, f"forms_{a.backend}.json"),
        lambda: _qualify_body(a),
        label=a.backend,
        scale=kc.SCALE,
    )


def _qualify_body(a):
    params = read_json(p(a.work, "params.json"))
    fpath = p(a.work, f"forms_{a.backend}.json")
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    eng = make_engine(a.backend, a)
    run_dir = p(a.work, "run", "qualify-" + a.backend)
    core.open_loaded(eng, lambda: eng.open(p(a.work, "store", a.backend), run_dir, True), a.work, a.backend)
    ok, bad = eng.settings_ok()
    if not ok:
        print("settings differ:", bad)
        return 1
    for kind in ke.KINDS:
        if kind in forms:
            continue
        forms[kind] = kc.qualify_kind(eng, kind, params["recordcount"], classify(eng), params["seed"])
        core.write_json_atomic(fpath, forms)
        print(a.backend, kind, forms[kind]["outcome"], forms[kind].get("form", ""))
        core.reopen_after_kill(forms[kind], eng)
    eng.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    return 0


def cmd_readback(a):
    """Untimed: the class applied at open and read back from the running engine on the loaded store, at every class the engine has a cell for (`bounded`, and `strict` where it
    has a check cell; #334). Writes `durability_readback_<backend>.json`; exit 1 when a class read back differs from the class applied."""
    require_loaded(a, a.backend)
    name = a.backend + (f".{a.only_class}" if a.only_class else "")  # an engine that reads one class per process
    return core.check_supervised(a.work, "readback", name, kc.SCALE, lambda: _readback_body(a))


def _readback_body(a):
    return bc.readback_classes(
        p(a.work, f"durability_readback_{a.backend}.json"),
        kd.classes_of(a.backend),
        lambda cls: core.tracked(make_engine(a.backend, a, cls)),
        lambda eng, run_dir: eng.open(p(a.work, "store", a.backend), run_dir, True),
        lambda cls: p(a.work, "run", f"readback-{a.backend}-{cls}"),
        a.only_class,
    )


def cmd_run_one(a):
    cell = json.loads(a.cell_json)
    require_loaded(a, cell["backend"])
    eng = make_engine(
        cell["backend"], a, cell["durability_class"] if cell["durability_class"] in kd.CLASSES else kd.DEFAULT_CLASS
    )  # a read-only cell has no class: the default
    forms = (
        read_json(p(a.work, f"forms_{cell['backend']}.json"))
        if os.path.exists(p(a.work, f"forms_{cell['backend']}.json"))
        else {}
    )
    params = read_json(p(a.work, "params.json"))
    letter, _ = kc.split_workload(cell["workload"])
    tr = params["traces"][letter]
    trace = data.read_trace(p(a.data_root, tr["file"]))
    trace.header["sha256"] = tr["sha256"]
    oracle = data.Oracle(trace, params["seed"])

    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)

    kc.execute(
        cell,
        eng,
        p(a.work, "store", cell["backend"]),
        a.run_dir,
        forms,
        trace,
        oracle,
        a.claim_cpus,
        emit,
        params["seed"],
    )
    shutil.rmtree(a.run_dir, ignore_errors=True)
    return 0


def stub_form(reason):
    return {"outcome": "not run", "error": reason, "tried": []}


def study_cells(a):
    """The cells of the study with their forms; every cell of an engine whose load passed its limit carries the over-cap entry (no form: a static row)."""
    return core.with_load_over_cap(a.work, _study_cells(a))


def _study_cells(a):
    out = []
    only = set(a.only.split(",")) if a.only else None
    for b in a.backends.split(","):
        fp = p(a.work, f"forms_{b}.json")
        forms = read_json(fp) if os.path.exists(fp) else {}
        reason = ENGINES[b].unavailable_reason()
        # A kit that keeps one environment for each ArcadeDB wheel names the interpreter this engine's cells start in (`MMDB_CHILD_PYTHON`, #794). Its wheel is
        # then not in the environment that plans the pass, which must not drop the cells; `check_loaded` asserts the build in the interpreter that opens it.
        if driver.child_python({"backend": b}) != sys.executable:
            reason = None
        for c in kc.cell_list([b], kc.SCALE, clients_of(a), workloads_of(a)):
            letter = kc.split_workload(c["workload"])[0]
            if only and letter not in only:
                continue
            out.append((c, stub_form(reason) if reason else kc.workload_forms(forms, letter)))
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
        "smoke_check": getattr(a, "smoke_check", False),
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
    driver.solo_pass(ctx, [(c, bool(f.get("form"))) for c, f in cs if not kc.is_check(c)], reps=a.reps)
    driver.solo_pass(
        ctx, [(c, bool(f.get("form"))) for c, f in cs if kc.is_check(c)], reps=min(a.reps, kd.CHECK_REPS)
    )  # the check cell, n=3 under this `solo` command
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


# ---------------------------------------------------------------- sync-check: the count of sync calls against commits (design 3.0)

SYNC_CALLS = ("fsync", "fdatasync", "msync")


def strace_sync_calls(argv, out_path):
    """Run `argv` under strace and return the number of `fsync`, `fdatasync` and `msync` calls of the process and its children (the `-c` summary)."""
    import subprocess

    r = subprocess.run(
        ["strace", "-f", "-qq", "-c", "-e", "trace=" + ",".join(SYNC_CALLS), "-o", out_path, *argv],
        capture_output=True,
        text=True,
    )
    if r.returncode:
        raise RuntimeError(f"the traced command failed ({r.returncode}): {r.stderr.strip()[:300]}")
    total = 0
    for ln in open(out_path):
        parts = ln.split()
        if parts and parts[-1] in SYNC_CALLS and parts[3].isdigit():
            total += int(parts[3])
    return total


def cmd_sync_child(a):
    """(internal) open the engine on a copy of the store and commit `--commits` single-record updates, each with a changed value, then close. Run under strace by `sync-check`."""
    eng = make_engine(a.backend, a)
    run_dir = p(a.work, "run", f"sync-{a.backend}-{a.durability}")
    shutil.rmtree(run_dir, ignore_errors=True)
    eng.open(p(a.work, "store", a.backend), run_dir, True)
    try:
        sess = eng.session()
        for i in range(a.commits):
            key = data.key_name(i)
            sess.update(key, {data.FIELDS[3]: f"sync-check-{a.durability}-{i}".ljust(data.FIELD_LENGTH, "x")})
        sess.close()
    finally:
        eng.close()
        shutil.rmtree(run_dir, ignore_errors=True)
    return 0


def cmd_sync_check(a):
    """The count of `fsync` and `fdatasync` calls against commits, in a short untimed pass (the tracer is not under a timed pass): at `bounded` well under one per commit, at
    `strict` at least one or a group commit shown. The calls of opening the engine are taken off by tracing the same program with no commit. Written to `sync_check_<backend>_<class>.json`."""
    os.makedirs(a.work, exist_ok=True)
    return core.check_supervised(
        a.work, "sync-check", f"{a.backend}.{a.durability}", kc.SCALE, lambda: _sync_check_body(a)
    )


def _sync_check_body(a):
    why = ENGINES[a.backend].unavailable_reason()
    out = {"backend": a.backend, "durability_class": a.durability, "commits": a.commits, "ts_utc": core.now_utc()}
    if why or getattr(ENGINES[a.backend], "klass", "") == "served" or ENGINES[a.backend] is ke.KVRedis:
        out.update(
            {
                "outcome": "not run",
                "error": why
                or "a served engine: the tracer would have to attach to the server process, which this command does not do",
            }
        )
    elif shutil.which("strace") is None:
        out.update({"outcome": "not run", "error": "strace is not installed"})
    else:
        base = [
            sys.executable,
            "-I",
            os.path.abspath(__file__),
            "sync-child",
            "--data-root",
            a.data_root,
            "--work",
            a.work,
            "--backend",
            a.backend,
            "--durability",
            a.durability,
            "--cpus",
            a.cpus,
            "--mem-gb",
            str(a.mem_gb),
        ]
        zero = strace_sync_calls(base + ["--commits", "0"], p(a.work, "strace0.txt"))
        many = strace_sync_calls(base + ["--commits", str(a.commits)], p(a.work, "strace1.txt"))
        ok, text = kd.judge_sync_count(a.durability, many - zero, a.commits, group_commit=a.group_commit)
        out.update(
            {
                "outcome": "pass" if ok else "fail",
                "sync_calls_open_only": zero,
                "sync_calls": many,
                "sync_calls_per_commit": (many - zero) / a.commits,
                "text": text,
            }
        )
    json.dump(out, open(p(a.work, f"sync_check_{a.backend}_{a.durability}.json"), "w"), indent=1)
    print(a.backend, a.durability, out["outcome"], out.get("text") or out.get("error"))
    return 1 if out["outcome"] == "fail" else 0


# ---------------------------------------------------------------- smoke


def outcome_table(rows, backends):
    """Cells x engines: the outcome of the one run of each cell (static rows included), generated from the rows file."""
    first = {}
    for r in rows:
        if r.get("mode") in ("solo", "static") and r.get("role") in ("data", "static"):
            first.setdefault((r["workload"], r["durability_class"], r["backend"]), r)

    def order(x):
        return (data.RUN_ORDER.index(kc.split_workload(x[0])[0]), kc.split_workload(x[0])[1], x[1] == "strict")

    cells = sorted({(w, d) for w, d, _ in first}, key=order)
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
            if r.get("class_flag"):
                o += f" [{r['class_flag']}]"
            if o != "answered" and r.get("error"):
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
    root = p(work, "data")
    data.write_inputs(root, a.profile)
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
        smoke_check=True,
        allow_foreign=True,
        gate_wait_s=1,
        backends=a.backends,
        only=a.only,
        reps=1,
        rounds="",
        allow_problems=True,
        clients=a.clients,
        workloads=getattr(a, "workloads", ""),
        durability=kd.DEFAULT_CLASS,
    )
    os.makedirs(sub.work)
    errors = []
    cmd_check_data(sub)
    if cmd_prepare(sub):
        return 1
    for b in a.backends.split(","):
        if ENGINES[b].unavailable_reason():
            print(f"{b}: skipped, {ENGINES[b].unavailable_reason()}")
            continue
        sub.backend = b
        try:
            smoke_check.step(errors, b, "load", core.smoke_step(parser(), sub, "load", lambda: cmd_load(sub)))
            integrity = core.smoke_step(
                parser(), sub, "integrity", lambda: core.run_in_child(lambda: _integrity_body(sub))
            )  # in a child: an embedded engine's Java VM must not start in this process, which forks the next load (#862)
            smoke_check.step(errors, b, "integrity", integrity)
            smoke_check.step(errors, b, "qualify", core.smoke_step(parser(), sub, "qualify", lambda: cmd_qualify(sub)))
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


def client_mode_arg(sp):
    sp.add_argument(
        "--client-mode",
        choices=kc.CLIENT_MODES,
        default=None,
        help=f"how a client runs (default: {kc.CLIENT_MODES[0]}, or ${kc.CLIENT_MODE_ENV}). threads is an opt-in and is not used for registered numbers",
    )


def parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(sp, study=False):
        sp.add_argument("--data-root", required=True, help="a data root: traces/ and inputs.json")
        sp.add_argument(
            "--work", required=True, help="the study folder: stores, forms, params, rows, schedule, verdicts"
        )
        sp.add_argument("--cpus", default="0-5")
        sp.add_argument("--mem-gb", type=int, default=24)
        sp.add_argument(
            "--clients",
            default=",".join(str(c) for c in kc.CLIENT_COUNTS),
            help="the client counts of the cells (the registered counts of PREREG section 5)",
        )
        sp.add_argument(
            "--workloads",
            default="",
            help="the workload letters of the cells (default: the timed design, all six, A to F)",
        )
        client_mode_arg(sp)
        if study:
            sp.add_argument("--backends", default=",".join(BACKENDS))
            sp.add_argument("--only", default="", help="comma list of workload letters to keep (smoke)")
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

    def backend(sp):
        sp.add_argument("--backend", required=True, choices=list(ke.ENGINES))

    s = sub.add_parser("make-inputs")
    s.add_argument("--data-root", required=True)
    s.add_argument("--profile", default="small", choices=sorted(data.PROFILES))
    s.add_argument("--seed", type=int, default=data.SEED)
    s.set_defaults(f=cmd_make_inputs)
    s = sub.add_parser("check-data")
    common(s)
    s.set_defaults(f=cmd_check_data)
    s = sub.add_parser("prepare")
    common(s)
    s.set_defaults(f=cmd_prepare)
    s = sub.add_parser("load")
    common(s)
    backend(s)
    s.add_argument(
        "--durability",
        default=kd.DEFAULT_CLASS,
        choices=kd.CLASSES,
        help="the class of the load and of the engine's setting; set explicitly and read back",
    )
    s.set_defaults(f=cmd_load)
    for nm, fn in (("sync-check", cmd_sync_check), ("sync-child", cmd_sync_child)):
        s = sub.add_parser(nm)
        common(s)
        backend(s)
        s.add_argument("--durability", default=kd.DEFAULT_CLASS, choices=kd.CLASSES)
        s.add_argument("--commits", type=int, default=300)
        s.add_argument(
            "--group-commit", action="store_true", help="the row shows that the engine acknowledges after a shared sync"
        )
        s.set_defaults(f=fn)
    s = sub.add_parser("integrity")
    common(s)
    backend(s)
    s.set_defaults(f=cmd_integrity)
    s = sub.add_parser("qualify")
    common(s)
    backend(s)
    s.set_defaults(f=cmd_qualify)
    s = sub.add_parser("readback")
    common(s)
    backend(s)
    s.add_argument("--only-class", default="", choices=["", *kd.CLASSES])
    s.set_defaults(f=cmd_readback)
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
    s.add_argument("--clients", default="1,4")
    s.add_argument("--workloads", default="", help="comma list of workload letters (default: all six, A to F)")
    client_mode_arg(s)
    s.add_argument("--only", default="", help="comma list of workload letters to keep")
    s.add_argument("--parallel", action="store_true")
    s.set_defaults(f=cmd_smoke)
    return ap


def main(argv=None):
    setup()
    a = parser().parse_args(argv)
    if getattr(a, "client_mode", None):
        os.environ[kc.CLIENT_MODE_ENV] = a.client_mode  # the run-one child processes of the drivers inherit it
    kc.client_mode()  # an unknown value stops here, not in the middle of a pass
    return core.run_step(a, argv)


if __name__ == "__main__":
    sys.exit(main())
