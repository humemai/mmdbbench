#!/usr/bin/env python3
"""The graph lanes: one command for every step of the study (rules in PREREG-graph-lanes.md, steps in docs/reproduce-next.md, cell `graph_lanes`).

  make-synth   a stand-in data root (the five tables of `graph_data`): the smoke data of the lane, never a study input
  make-lsqb    a data root of LSQB (its own schema); with one, every command runs the nine LSQB cells and no other (`graph_lsqb`)
  make-snb-bi  a data root of LDBC SNB BI (`graph_snb_bi`): every command then runs BI1 to BI20
  make-snb     a data root of LDBC SNB Interactive v1 (the whole schema, `graph_snb`): every command then runs IC1 to IC14, IS1 to IS7 and INS1 to INS8
  make-ldbc    a data root from the pinned LDBC SNB Interactive v1 SF1 files (`graph_ldbc`), whole or the N best-connected persons
  check-data   verify the data root against its SHA-256 manifest (`inputs.json`)
  prepare      draw the seeded bindings and compute the expected answers (the oracle, in Python, from the files)
  print-queries  the SQL text of each cell (the text of the reference engines)
  options      the analytics option of each engine of the roster, its arms and what each needs (`graph_options`, #272)
  load         bulk-load one engine once into a store (the state the read cells run on)
  qualify      untimed: pick each cell's form per engine and check its answer against the oracle (writes forms_<engine>.json); check that the loaded
               state equals the manifest (writes load_<engine>.json)
  solo / plan / parallel / analyze   the passes of the table lanes, unchanged (table_driver, table_core, table_analyze), over these cells
  run-one      (internal) one run in this process, prints one ROW line
  smoke        every step on a tiny stand-in data root: every cell once per engine, then the cells and outcomes table

Run with the engines' packages in one environment, for example
  uv run --no-project --with sqlean.py==3.55.0 python -I graph_lanes/graph_cli.py ...
"""

import argparse
import gzip
import importlib.util
import fcntl
import glob
import json
import multiprocessing
import os
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
EXP = os.path.dirname(HERE)
for p_ in (HERE, TL, EXP):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import client_runner  # noqa: E402
import graph_cells as gc  # noqa: E402
import graph_data as data  # noqa: E402
import graph_engines as ge  # noqa: E402
import graph_lsqb as lsqb  # noqa: E402
import graph_snb as snb  # noqa: E402
import graph_snb_bi as snb_bi  # noqa: E402
import snb_data  # noqa: E402
import graph_writes as writes  # noqa: E402
import graph_options as options  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
import vendor_memory  # noqa: E402
import bounded_class as bc  # noqa: E402
import time_limits  # noqa: E402
import pagecache  # noqa: E402
import smoke_check  # noqa: E402


def setup():
    """Tell the shared harness this lane family before anything reads a cell id: rows say graph_lanes/1, graph OLTP is the OLTP lane of the schedule (as the
    table lanes: more runs per side), the A/A control pools over the two lanes, and the driver starts this file for a run. Called by `main`, never at import,
    so a test session that also imports the table lanes keeps their settings."""
    core.HARNESS = gc.HARNESS
    core.use_lanes((gc.LANE_OLTP, gc.LANE_OLAP), (gc.LANE_OLTP,))
    driver.CLI = os.path.abspath(__file__)


ENGINES = {**ge.ENGINES, **ge.STUBS}
lsqb.add_reference(ge.GraphSQLite)
snb.add_reference(ge.GraphSQLite)
snb_bi.add_reference(ge.GraphSQLite)
SUITES = {lsqb.SUITE: lsqb, snb.SUITE: snb, snb_bi.SUITE: snb_bi}  # the suites with a data root of their own


def _number(text):
    float(text)  # argparse reports the ValueError; the text is kept as written
    return text


def suite_of(root):
    own = snb.suite_of(root)
    return own if own in (snb.SUITE, snb_bi.SUITE) else lsqb.suite_of(root)


BACKENDS = list(ge.ENGINES) + list(ge.STUBS)


CLIENT_DELETES = "client_deletes.json.gz"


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
    cls = ENGINES[name]
    suite = SUITES.get(suite_of(getattr(a, "data_root", "")))
    if suite:
        if name not in suite.ENGINES:
            raise SystemExit(f"{name}: the {suite.SUITE} suite is not built for this database in this kit")
        cls = suite.ENGINES[name]
    eng = cls(cpus=a.cpus, mem_gb=a.mem_gb, durability=durability)
    if getattr(a, "data_root", None) and getattr(a, "profile", None):
        eng.wait_s = core.load_cap_s(scale_of(a)) + time_limits.STOP_S
    return eng


def scale_of(a):
    if suite_of(a.data_root) == snb_bi.SUITE:
        return snb_bi.scale_name(a.data_root, a.profile)
    if suite_of(a.data_root) == snb.SUITE:
        return snb.scale_name(a.data_root, a.profile)
    return lsqb.scale_name(a.data_root, a.profile)


def check(a):
    man = read_json(p(a.data_root, "inputs.json"))
    probs = core.verify_inputs(a.data_root, man)
    return man, probs


def cmd_make_synth(a):
    make = SUITES[a.suite].generate if a.suite in SUITES else data.generate
    man = make(a.data_root, a.profile)
    print(f"{a.data_root}: stand-in, profile {a.profile}, {man['tables']}")
    return 0


def cmd_make_ldbc(a):
    import graph_ldbc

    man = graph_ldbc.build(a.snb_dir, a.data_root, a.max_persons or None)
    print(f"{a.data_root}: LDBC {man['generator']['selection']}, {man['tables']}")
    return 0


def cmd_make_lsqb(a):
    man = lsqb.build(a.lsqb_dir, a.data_root, a.sf)
    print(f"{a.data_root}: LSQB SF{a.sf}, {man['tables']}")
    return 0


def cmd_make_snb_bi(a):
    man = snb_bi.build(a.snapshot, a.parameters, a.data_root, a.sf, a.per_variant)
    print(f"{a.data_root}: LDBC SNB BI SF{a.sf}, {man['tables']}")
    return 0


def cmd_make_snb(a):
    man = snb_data.build(a.snb_dir, a.validation, a.data_root, a.sf, a.per_query, a.upto)
    print(f"{a.data_root}: LDBC SNB Interactive v1 SF{a.sf}, {man['tables']}")
    return 0


def cmd_check_data(a):
    man, probs = check(a)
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
    if suite_of(a.data_root) == snb.SUITE:
        params, golden = snb.draw_params(a.data_root, a.work)
    elif suite_of(a.data_root) == snb_bi.SUITE:
        params, golden = snb_bi.draw_params(a.data_root, a.work)
    elif suite_of(a.data_root) == lsqb.SUITE:
        params, golden = lsqb.draw_params(a.data_root)
    else:
        params, golden = data.draw_params(data.read_tables(a.data_root), a.profile)
    params["profile"] = a.profile
    # the long delete lists go to a file of their own, which only the delete cells with clients read: no other cell pays their memory
    if "client_deletes" in params:
        with gzip.open(p(a.work, CLIENT_DELETES), "wt") as fh:
            json.dump([params.pop("client_deletes"), golden.pop("client_deletes")], fh)
    params["answers_sha256"] = data.answers_sha256(golden)
    params["inputs_sha256"] = core.sha256_file(p(a.data_root, "inputs.json"))
    params["tables"] = man["tables"]
    params["generator"] = man["generator"]
    json.dump(params, open(p(a.work, "params.json"), "w"), sort_keys=True)
    with gzip.open(p(a.work, "golden.json.gz"), "wt") as fh:
        json.dump(golden, fh)
    print(
        f"prepared {len(golden)} cells, {sum(len(v) for v in golden.values())} bindings and operations, answers sha256 {params['answers_sha256'][:16]}"
    )
    return 0


def cmd_print_queries(a):
    if a.data_root:
        try:
            with open(p(a.data_root, "inputs.json")) as fh:
                json.load(fh)["generator"]
        except (OSError, TypeError, KeyError, ValueError) as err:
            print(f"{a.data_root} has no readable inputs.json ({err!r}): nothing is printed")
            return 1
    out = [
        "# SQL text of the graph cells",
        "",
        "Written by us from the logical definitions (`graph_lanes/graph_cells.py`).",
        "",
    ]
    for q in gc.QUERIES:
        c = gc.BY_ID[q]
        out += [f"## {q} {c['name']} ({c['lane']})", "", c["logical"], "", "```sql", ge.sql_text(q), "```", ""]
    suite = suite_of(a.data_root) if a.data_root else None
    mine = SUITES.get(suite)
    text = mine.query_texts() if mine else "\n".join(out)
    if a.out:
        open(a.out, "w").write(text)
    else:
        print(text)
    return 0


def cmd_options(a):
    probs = options.problems()
    print(options.markdown())
    for x in probs:
        print("PROBLEM " + x)
    return 1 if probs else 0


def cmd_load(a):
    """One load with its index build, under the limit of its size (`core.load_supervised`), enforced from outside the process that loads."""
    return core.load_supervised(a.work, a.backend, p(a.work, "store", a.backend), scale_of(a), lambda: _load_body(a))


def _load_body(a):
    _, probs = check(a)
    if probs:
        print("inputs differ from their manifest, nothing is loaded:\n  " + "\n  ".join(probs))
        return 1
    eng = make_engine(a.backend, a)
    core.track_resources(eng)
    store = p(a.work, "store", a.backend)
    for name in (f"forms_{a.backend}.json", f"qualify_partial_{a.backend}.json"):
        if os.path.exists(p(a.work, name)):  # checked on the store that this load replaces
            os.remove(p(a.work, name))
    info = eng.load(a.data_root, store)
    core.memory_peak.stage("check")  # what follows is the harness's own work
    man = read_json(p(a.data_root, "inputs.json"))
    want = {t: v["rows"] for t, v in man["tables"].items()}
    info.update(
        {
            "backend": a.backend,
            "scale": scale_of(a),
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


QUALIFY_CAPPED = (
    gc.CAPPED_EXIT
)  # exit code of the qualify child that wrote an over-cap form (the table lanes' `os._exit(3)`)
QUALIFY_NO_CHECKPOINT = gc.NO_CHECKPOINT_EXIT  # the child could not confirm that checkpoint: not restarted

QUALIFY_LOCKED = 5  # another qualify of this work folder and backend is running
QUALIFY_CODES = {
    QUALIFY_LOCKED: "another qualify of this folder and engine is running",
    1: "the store's settings differ from the registration (or the child failed)",
    QUALIFY_NO_CHECKPOINT: "a form passed the cap and the checkpoint was not confirmed, so qualify was not restarted",
}


def classify(eng):
    return lambda e: "syntax" if eng.is_syntax_error(e) else "error"


def cmd_readback(a):
    """Untimed: the class applied at open and read back from the running engine on the loaded store, at `bounded` and, where the engine has a check cell, at `strict` (#330).
    Writes `durability_readback_<backend>.json`; exit 1 when a class read back differs from the class applied. The work folder's lock is held, as `qualify` holds it."""
    try:
        lock = _lock(a.work)
    except OSError as e:
        print(f"{a.backend}: cannot take the lock {_lock_path(a.work)} ({e}); not started", flush=True)
        return 1
    try:
        classes = [bc.BOUNDED] + ([bc.STRICT] if bc.has_check_cell(ENGINES[a.backend].DESIGN_ROW) else [])
        name = a.backend + (f".{a.only_class}" if a.only_class else "")  # an engine that reads one class per process
        return core.check_supervised(
            a.work,
            "readback",
            name,
            scale_of(a),
            lambda: bc.readback_classes(
                p(a.work, f"durability_readback_{a.backend}.json"),
                classes,
                lambda cls: core.tracked(make_engine(a.backend, a, cls)),
                lambda eng, run_dir: eng.open(p(a.work, "store", a.backend), run_dir, False),
                lambda cls: p(a.work, "run", f"readback-{a.backend}-{cls}"),
                a.only_class,
            ),
        )
    finally:
        lock.close()


SMOKE_LOCK_ENV = "MMDB_SMOKE_HOLDS_LOCK"  # the lock a smoke holds, told to its step in another container


def _lock_mount(a):
    """The lock file of the work folder, which sits beside it, for a step that runs in a container (`core.STEP_FILES`). A symlink there is refused before the
    container starts, as `_lock` refuses it: inside, the step would lock a file of its own."""
    path = _lock_path(a.work)
    try:
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o666))
    except OSError as e:
        raise SystemExit(f"cannot use the lock file {path}: {e}") from None
    return path


core.STEP_FILES.append(_lock_mount)


def cmd_qualify(a, held_lock=None):
    """Qualify under the cap of one execution. The work runs in a child process (`_qualify_once`): a form that passes the cap is written as `over cap` and
    ends the child (an embedded engine's query runs on the calling thread and cannot be stopped), and the loop starts a new child, which reopens the engine
    (`open` and `settings_ok` must accept the store the killed form left) and goes on with the next form. The lock of the work folder is held until this returns;
    smoke passes the lock it already holds (`held_lock`) and keeps its ownership."""
    if core.load_over_cap_for_qualify(a.work, a.backend):
        print(a.backend, "load over cap: no queries to check")
        return 0
    held_lock = held_lock or (os.environ.get(SMOKE_LOCK_ENV) == _lock_path(a.work) or None)
    try:
        lock = held_lock or _lock(a.work)
    except BlockingIOError:
        print(f"{a.backend}: another qualify or smoke holds {_lock_path(a.work)}; not started", flush=True)
        return QUALIFY_LOCKED
    except OSError as e:
        print(
            f"{a.backend}: cannot take the lock {_lock_path(a.work)} ({e.strerror}; a symlink is refused); not started",
            flush=True,
        )
        return 1
    try:
        return _qualify_loop(a)
    finally:
        if not held_lock:
            lock.close()


def _qualify_loop(a):
    ctx = multiprocessing.get_context("fork")  # this process opens no engine; the child does
    _release_killed(
        a
    )  # a record found under the lock belongs to a stopped run: its resources go before the first child can overwrite the record
    cap_s = getattr(a, "cap_s", None) or core.CAP_S
    ppath = p(a.work, f"qualify_partial_{a.backend}.json")
    fpath = p(a.work, f"forms_{a.backend}.json")
    scale = scale_of(a)
    limit_s = core.load_cap_s(scale)  # of each child; there is no limit on the whole check
    while True:
        _remove_running(a)  # a record left by a stopped run must never end a new child
        if os.path.exists(_opening_path(a)):
            os.remove(_opening_path(a))
        had, before = core.queries_on_file(fpath), core.kill_baseline()
        child = ctx.Process(target=_qualify_child, args=(a,))
        child.start()
        started = time.monotonic()
        killed = over_limit = False
        while True:
            child.join(min(1.0, limit_s))
            if child.exitcode is not None:
                break
            if _over_cap_form(a, cap_s) and _kill_over_cap(a, cap_s, child, ppath):
                killed = True
                break
            if time.monotonic() - started > limit_s:
                core._kill_group(child)
                over_limit = True
                break
        running = _read_running(a)
        _remove_running(a)
        if over_limit:
            mark = _opening_path(a)
            names = {}
            if os.path.exists(mark):  # a hang in the first open: its server is named in the mark only
                names = {k: v for k, v in read_json(mark).items() if k in core.RUN_ATTRS}
                os.remove(mark)
            outcome = core.stopped_outcome(names=[names.get("cname") or _server_name(a)], before=before)
            core.remove_server_detached(core.types_ns(names))
            _release_killed(a)
            rc = core.check_over_limit(outcome, fpath, had, limit_s, a.work, a.backend, scale)
            if rc == core.OVER_CAP_EXIT:
                continue
            return rc
        if child.exitcode and core.record_unopened(_opening_path(a)):
            _release_killed(a)
            return 0
        if not killed and child.exitcode != QUALIFY_CAPPED and child.exitcode and running and _killed_form(a, running):
            _write_json(
                ppath, {running["q"]: running["tried"] + [{"form": running["form"], "status": "out of memory"}]}
            )
            killed = True  # its own process was killed in that form: on file, and the check goes on
        if killed or child.exitcode == QUALIFY_CAPPED:
            _name_memory_end(a, ppath, running)  # before the server goes
        _release_killed(a)  # every exit but a clean one skipped the adapter's `close`, code 4 included
        if killed or child.exitcode == QUALIFY_CAPPED:
            for q, tried in read_json(ppath).items() if os.path.exists(ppath) else ():
                status = tried[-1]["status"]
                limit = f" ({getattr(a, 'cap_s', None) or core.CAP_S} s)" if status == "over cap" else ""
                print(
                    a.backend,
                    q,
                    "form",
                    tried[-1]["form"],
                    f"{status}{limit}, the engine is reopened for the next form",
                    flush=True,
                )
        else:
            return child.exitcode


def _server_name(a):
    try:
        return read_json(_resources_path(a)).get("cname")
    except (FileNotFoundError, ValueError):
        return None


def _killed_form(a, running):
    """True when the form the ended child ran was killed for memory."""
    return (
        core.stopped_outcome(fallback="error", names=[_server_name(a)], before=running.get("before")) == "out of memory"
    )


def _name_memory_end(a, ppath, running=None):
    """The forms the child was stopped in are `out of memory`, not `over cap`, when its server was killed for memory (#952)."""
    try:
        partial = read_json(ppath)
    except (FileNotFoundError, ValueError):
        return
    for tried in partial.values():
        tried[-1]["status"] = core.stopped_outcome(
            fallback=tried[-1]["status"], names=[_server_name(a)], before=(running or {}).get("before")
        )
    _write_json(ppath, partial)


def _opening_path(a):
    return p(a.work, f"qualify_{a.backend}.opening")


def _running_path(a):
    return p(a.work, f"qualify_running_{a.backend}.json")


def _remove_running(a):
    try:
        os.remove(_running_path(a))
    except FileNotFoundError:
        pass


def _read_running(a):
    try:
        return read_json(_running_path(a))
    except (FileNotFoundError, ValueError):  # no form runs, or the file is not readable: nothing to act on
        return None


def _over_cap_form(a, cap_s):
    """The record of the form the child runs, when it has run longer than the cap plus the grace of the in-child timer; else None."""
    rec = _read_running(a)
    if (
        rec and time.monotonic() - rec["start"] > cap_s + gc.CAP_GRACE_S
    ):  # the monotonic clock is the same for parent and child, and a wall-clock step cannot end a form early
        return rec
    return None


def _wait_stopped(pid, timeout_s=5.0):
    """True once the process is in the stopped state (SIGSTOP is delivered asynchronously); False when it ended first or did not stop in time."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with open(f"/proc/{pid}/stat") as fh:
                state = fh.read().rpartition(")")[2].split()[0]
        except (FileNotFoundError, ProcessLookupError, IndexError):
            return False
        if state in ("T", "t"):
            return True
        if state in ("Z", "X"):
            return False
        time.sleep(0.01)
    return False


def _kill_over_cap(a, cap_s, child, ppath):
    """The in-child timer is a thread: an embedded engine that holds the GIL starves it (#721), so the parent ends the child. The child is stopped first and
    the record read again, so the form that is ended is the one that was over the cap (a form that returned in between is left alone); then it is killed and
    the partial is written as the child's callback would write it. Returns False when that form had ended. A child that was already ending at the cap (exit
    code 3) wrote the partial itself and the parent writes nothing."""
    os.kill(child.pid, signal.SIGSTOP)
    if not _wait_stopped(
        child.pid
    ):  # the child ended on its own meanwhile (the join loop reads its exit), or did not stop: it goes on
        try:
            os.kill(child.pid, signal.SIGCONT)
        except ProcessLookupError:
            pass
        return False
    rec = _over_cap_form(
        a, cap_s
    )  # read only once the child is stopped, so a form cannot end between this read and the kill
    if not rec:
        os.kill(child.pid, signal.SIGCONT)
        return False
    os.kill(child.pid, signal.SIGKILL)
    child.join()
    if child.exitcode != QUALIFY_CAPPED:
        _write_json(ppath, {rec["q"]: rec["tried"] + [{"form": rec["form"], "status": "over cap"}]})
    return True


def _load_child(a):
    """Body of the smoke's load process: the exit code is the load's own (non-zero when it failed or raised)."""
    try:
        rc = cmd_load(a) or 0
    except BaseException as e:  # noqa: BLE001 - the exit code is what the parent reads
        print(f"{a.backend}: load raised {type(e).__name__}: {str(e)[:300]}", flush=True)
        rc = 1
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(rc)


def _load_in_child(a):
    """The load of the smoke runs in a process of its own: it starts the engine (a JVM for ArcadeDB), and this process must open none, because the qualify children are forked from it and a forked JVM
    keeps one thread and waits for ever. Returns the child's exit code."""
    child = multiprocessing.get_context("fork").Process(target=_load_child, args=(a,))
    child.start()
    child.join()
    return child.exitcode


def _qualify_child(a):
    rc = _qualify_once(a) or 0
    sys.stdout.flush()  # os._exit skips the flush, and the lines of this child are what the caller counts
    sys.stderr.flush()
    os._exit(rc)


def _lock_path(work):
    return (
        os.path.abspath(work).rstrip("/") + ".qualify.lock"
    )  # next to the folder, never inside it: a smoke reset deletes the folder


def _lock(work):
    """The run's lock on a work folder, held while the returned file stays open (children inherit it). BlockingIOError when another run holds it."""
    os.makedirs(os.path.dirname(_lock_path(work)), exist_ok=True)
    fh = os.fdopen(
        os.open(_lock_path(work), os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o666), "w"
    )  # a symlink at the lock path is refused (ELOOP)
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BaseException:
        fh.close()
        raise
    return fh


def _write_json(path, obj):
    json.dump(obj, open(path + ".tmp", "w"), indent=1)
    os.replace(path + ".tmp", path)  # a reader never sees a half-written file


def _resources_path(a):
    return p(a.work, f"qualify_resources_{a.backend}.json")


def _gone(kind, name):
    """True only when docker lists no object of this exact name and exits 0 (the adapters' `close` ignores a failed removal, so the parent checks). A non-zero
    exit (docker unreachable) is unknown, which counts as present. The data of a server in the test's container is a folder, named by its path."""
    if os.path.isabs(name):
        return not os.path.exists(name)
    fmt = "{{.Names}}" if kind == "container" else "{{.Name}}"
    cmd = [
        "docker",
        kind,
        "ls",
        *(["-a"] if kind == "container" else []),
        "--filter",
        f"name=^{name}$",
        "--format",
        fmt,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode == 0 and name not in r.stdout.split()


def _release_killed(a):
    """A killed child skipped the adapter's `close`: its container and run volume stay. The child wrote their names right after `open`; the parent gives
    them to a fresh adapter object and calls the adapter's own `close`, before the next child starts. The record is deleted only when docker confirms
    that nothing it names is left; otherwise it stays and this fails loudly."""
    rpath = _resources_path(a)
    if not os.path.exists(rpath):
        return
    names = read_json(rpath)
    run = names.get("run_vol")  # a folder, for a server in the test's container: `close` removes it
    if run and os.path.isabs(run) and not os.path.realpath(run).startswith(os.path.realpath(p(a.work, "run")) + os.sep):
        raise RuntimeError(
            f"{a.backend}: the record {rpath} names a run folder outside this work folder ({run}): nothing was removed"
        )
    eng = make_engine(a.backend, a)
    for k, v in names.items():
        setattr(eng, k, v)
    err = None
    try:
        eng.close()
    except Exception as e:
        err = f"{type(e).__name__}: {e}"[:300]
    left = [
        n
        for k, kind in (("cname", "container"), ("volume", "volume"), ("run_vol", "volume"))
        if (n := names.get(k)) and not _gone(kind, n)
    ]
    if err or left:
        raise RuntimeError(
            f"{a.backend}: cleanup of the killed child's resources is not confirmed ({err or 'still present: ' + ', '.join(left)}); the record {rpath} is kept"
        )
    os.remove(rpath)


def _open_held(a, eng, run_dir):
    """A writable open of the loaded store, with the names of its server written as they appear: the parent removes them when it ends the child in the open."""
    opened = threading.Event()

    def note():
        held = {
            k: getattr(eng, k)
            for k in ("cname", "volume", "run_vol", "own_volume")
            if getattr(eng, k, None) is not None
        }
        if held:
            _write_json(_resources_path(a), held)

    def watch():
        while not opened.wait(0.2):
            note()

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    try:
        eng.open(p(a.work, "store", a.backend), run_dir, True)
    finally:
        opened.set()
        watcher.join()
    note()


def _qualify_once(a):
    cap_s = getattr(a, "cap_s", None) or core.CAP_S
    params = read_json(p(a.work, "params.json"))
    golden = read_json(p(a.work, "golden.json.gz"), gz=True)
    fpath = p(a.work, f"forms_{a.backend}.json")
    ppath = p(
        a.work, f"qualify_partial_{a.backend}.json"
    )  # forms already tried of the cell in progress, kept across the restart after an over-cap form
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    partial = read_json(ppath) if os.path.exists(ppath) else {}
    eng = make_engine(a.backend, a)
    run_dir = p(a.work, "run", "qualify-" + a.backend)
    core.open_loaded(
        eng,
        lambda: eng.open(p(a.work, "store", a.backend), run_dir, False),
        a.work,
        a.backend,
        mark=_opening_path(a),
    )
    held = {
        k: getattr(eng, k) for k in ("cname", "volume", "run_vol", "own_volume") if getattr(eng, k, None) is not None
    }
    if held:
        _write_json(
            _resources_path(a), held
        )  # a served engine's container and volume, for the parent to remove if this child is killed
    ok, bad = eng.settings_ok()
    if not ok:
        print("settings differ:", bad)
        return 1
    if "ops_root" in params:
        eng.close()
        _qualify_snb(a, params, forms, fpath, ppath, partial)
    for q in [q for q in gc.QUERIES + gc.LSQB + gc.BI if q in params]:
        if q in forms:
            continue

        def on_cap(tried, q=q):
            code = QUALIFY_NO_CHECKPOINT
            try:
                _write_json(ppath, {q: tried})
                gc.CHECKPOINT_WRITTEN.set()
                code = QUALIFY_CAPPED
            finally:
                os._exit(code)  # nothing here may block: the parent prints the diagnostic from the checkpoint

        def track(form, tried, q=q):
            if form is None:
                _remove_running(a)
            else:  # the parent ends the child when this form runs past the cap and the thread timer could not
                before = core.arm_kills([getattr(eng, "cname", None)])  # a kill from here on belongs to this form
                _write_json(
                    _running_path(a),
                    {"q": q, "form": form, "tried": tried, "start": time.monotonic(), "before": before},
                )

        forms[q] = gc.qualify_query(eng, q, params, golden, classify(eng), cap_s, on_cap, partial.get(q, ()), track)
        _write_json(fpath, forms)
        if os.path.exists(ppath):
            os.remove(ppath)
        print(a.backend, q, forms[q]["outcome"], forms[q].get("form", ""))
        for t in forms[q].get("tried", []):
            if t["status"] != "ok":
                print(
                    "   tried", t["form"], t["status"], t.get("error", "")
                )  # a form that failed stays in the log: it is the evidence of `rewrite` and `cannot express`
    if "ops_root" not in params:  # the SNB branch above already closed it
        eng.close()
    if writes.IDS[0] in params and hasattr(ENGINES[a.backend], "w_add") and not a.backend.endswith("_nogav"):
        _qualify_writes(a, params, golden, forms, fpath, ppath, partial, cap_s)
    shutil.rmtree(p(a.work, "run"), ignore_errors=True)
    load = read_json(p(a.work, "store", a.backend, "load.json"))
    json.dump(
        {
            "counts_equal_manifest": load["counts_equal_manifest"],
            "rows": load["rows"],
            "bulk_path": load.get("bulk_path"),
        },
        open(p(a.work, f"load_{a.backend}.json"), "w"),
        indent=1,
    )
    print(
        a.backend,
        "loaded state: equal to the manifest"
        if load["counts_equal_manifest"]
        else "LOADED STATE DIFFERS FROM THE MANIFEST",
    )
    return 0 if load["counts_equal_manifest"] else 1


def _qualify_snb(a, params, forms, fpath, ppath, partial):
    """The SNB suite is judged by one replay of its published operations on a writable copy (`snb.replay`), not query by query."""
    if all(q in forms for q in snb.IDS):
        return
    for (
        q,
        tried,
    ) in partial.items():  # a query that passed the cap or was killed: on file, and the replay goes on without it
        forms[q] = {
            "outcome": tried[-1]["status"],
            "error": f"the trial was stopped: {tried[-1]['status']}",
            "tried": tried,
        }
    eng = make_engine(a.backend, a)
    core.arm_kills()

    def track(q):
        if q is None:
            _remove_running(a)
            return
        before = core.arm_kills([getattr(eng, "cname", None)])
        _write_json(
            _running_path(a), {"q": q, "form": eng.QUERY_FORM, "tried": [], "start": time.monotonic(), "before": before}
        )

    try:
        _open_held(a, eng, p(a.work, "run", f"qualify-{a.backend}-replay"))
        forms.update(snb.replay(eng, params["ops_root"], eng.is_syntax_error, set(forms), track))
    finally:
        eng.close()
        _remove_running(a)
    _write_json(fpath, forms)
    if os.path.exists(ppath):
        os.remove(ppath)
    for q in snb.IDS:
        print(a.backend, q, forms[q]["outcome"], forms[q].get("why", ""), forms[q].get("error", ""))


def _qualify_writes(a, params, golden, forms, fpath, ppath, partial, cap_s):
    """The write cells, each tried on its own writable copy of the store (the loaded store is never written): the first operations, then the state. ArcadeDB
    runs them without the Graph Analytical View, as the timed run does."""
    for q in writes.IDS:
        if q in forms:
            continue
        ended = [t["status"] for t in partial.get(q, ()) if t["status"] in ("over cap", "out of memory")]
        if ended:
            forms[q] = {"outcome": ended[-1], "error": f"the trial was stopped: {ended[-1]}", "tried": partial[q]}
        else:
            eng = make_engine(a.backend, a)
            if getattr(eng, "ARM", None) == "on":
                eng.ARM = "off"

            def on_cap(q=q):
                code = QUALIFY_NO_CHECKPOINT
                try:
                    _write_json(ppath, {q: [{"form": "write", "status": "over cap"}]})
                    gc.CHECKPOINT_WRITTEN.set()
                    code = QUALIFY_CAPPED
                finally:
                    os._exit(code)

            try:  # the copy and the start of the engine are not the operations: outside the cap, as for the read cells
                core.arm_kills()
                _open_held(a, eng, p(a.work, "run", f"qualify-{a.backend}-{q}"))
                before = core.arm_kills([getattr(eng, "cname", None)])
                _write_json(
                    _running_path(a),
                    {"q": q, "form": "write", "tried": [], "start": time.monotonic(), "before": before},
                )
                with gc.tcells.Watchdog(cap_s, on_cap):
                    forms[q] = writes.trial(eng, q, params, golden, classify(eng))
                forms[q]["outcome"] = core.stopped_outcome(fallback=forms[q]["outcome"])  # before the server goes
            except Exception as e:  # noqa: BLE001 - a copy that does not open is the cell's result
                forms[q] = {
                    "outcome": core.stopped_outcome(fallback="error", names=[getattr(eng, "cname", None)]),
                    "error": f"{type(e).__name__}: {e}"[:500],
                }
            finally:
                eng.close()
                _remove_running(a)
        _write_json(fpath, forms)
        if os.path.exists(ppath):
            os.remove(ppath)
        print(a.backend, q, forms[q]["outcome"], forms[q].get("form", ""), forms[q].get("error", ""))


def cmd_run_one(a):
    cell = json.loads(a.cell_json)
    eng = make_engine(cell["backend"], a, bc.class_of_cell(cell["durability_class"]))
    fpath = p(a.work, f"forms_{cell['backend']}.json")
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    params = read_json(p(a.work, "params.json"))
    golden = read_json(p(a.work, "golden.json.gz"), gz=True)
    q, clients = client_runner.split(cell["workload"])
    if clients and q in ("G13", "G14") and os.path.exists(p(a.work, CLIENT_DELETES)):
        params["client_deletes"], golden["client_deletes"] = read_json(p(a.work, CLIENT_DELETES), gz=True)

    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)

    gc.execute(cell, eng, p(a.work, "store", cell["backend"]), a.run_dir, forms, params, golden, a.claim_cpus, emit)
    shutil.rmtree(a.run_dir, ignore_errors=True)
    return 0


def study_cells(a):
    """The cells of the study with their forms; every cell of an engine whose load passed its limit carries the over-cap entry (no form: a static row)."""
    return core.with_load_over_cap(a.work, _study_cells(a))


def _study_cells(a):
    out = []
    only = set(a.only.split(",")) if a.only else None
    scale = scale_of(a)
    for b in a.backends.split(","):
        fp = p(a.work, f"forms_{b}.json")
        forms = read_json(fp) if os.path.exists(fp) else {}
        for c in gc.cell_list([b], scale):
            if only and c["workload"] not in only:  # a filter names the cell ids, `G01.4clients` included
                continue
            w = gc.base_workload(c)
            f = stub_form(ENGINES[b], w) if getattr(ENGINES[b], "STUB", False) else forms.get(w, {})
            out.append((c, f))
    return out


def mkctx(a):
    return {
        "work": a.work,
        "data_root": a.data_root,
        "mem_gb": a.mem_gb,
        "memory_floor": lambda backend: vendor_memory.neo4j_admission_mb(backend, a.mem_gb),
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
    driver.solo_pass(ctx, [(c, bool(f.get("form"))) for c, f in cs], reps=a.reps)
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


def outcome_table(rows, backends, cells=gc.ALL):
    """Cells x engines: the outcome of the one run of each cell (static rows included), generated from the rows file."""
    first = {}
    for r in rows:
        if r.get("mode") in ("solo", "static") and r.get("role") in ("data", "static"):
            first.setdefault((r["workload"], r["backend"]), r)
    lines = ["| cell | " + " | ".join(backends) + " |", "|---|" + "---|" * len(backends)]
    for q in cells:
        cols = []
        for b in backends:
            r = first.get((q, b))
            if r is None:
                cols.append("no row")
                continue
            o = r.get("outcome", "?")
            if r.get("form") and r.get("form_outcome") == "rewrite":
                o += f" ({r['form']})"
            if "is a stub" in str(r.get("error")):
                o = "stub"
            elif o != "answered" and r.get("error"):
                o += f": {str(r['error'])[:60]}"
            cols.append(o)
        lines.append(f"| {q} {gc.BY_ID[q]['name']} | " + " | ".join(cols) + " |")
    return "\n".join(lines)


def installed(name):
    """Whether the engine can run here: its Python package, and docker for a served engine."""
    served = getattr(ENGINES.get(name), "klass", "") == "served"
    pkg = {
        "humemdb_server": "humemdb",
        "neo4j": "neo4j",
        "arangodb": "arango",
        "ladybugdb": "ladybug",
        "surrealdb_embedded": "surrealdb",
        "surrealdb_server": "surrealdb",
    }.get(name)
    return (pkg is None or importlib.util.find_spec(pkg) is not None) and (
        not served or shutil.which("docker") is not None
    )


def cmd_smoke(a):
    """Every step on a tiny stand-in data root: every cell once per engine (through the same child process as a study run), then the table of outcomes.
    Smoke holds the lock of the folder it qualifies (`<work>/study`), the same lock a direct `qualify --work <work>/study` takes, for the whole smoke: the
    cleanup of a kept record, the reset and its own qualify calls are one lock domain. The lock file sits in the folder that is reset, so the reset keeps it."""
    # a smoke checks that every cell works, so a cell with a client count gets a short window; `MMDB_CLIENTS_RUN_S` still overrides it
    os.environ.setdefault(client_runner.RUN_ENV, "1")
    work = os.path.abspath(
        a.work
    )  # the one path the guard, the lock, the listing and the reset all use: `smoke/`, `smoke/.` and `smoke` are the same
    if os.path.islink(a.work) or os.path.islink(work):  # a reset would empty the link's target
        print(f"{a.work} is a symlink; the smoke work folder must be a real folder, nothing was changed", flush=True)
        return 1
    study = os.path.join(work, "study")
    try:
        lock = _lock(study)
    except BlockingIOError:
        print(f"another qualify or smoke holds {_lock_path(study)}; the smoke folder is not reset", flush=True)
        return 1
    except OSError as e:
        print(
            f"cannot take the lock {_lock_path(study)} ({e.strerror}; a symlink is refused); nothing was reset",
            flush=True,
        )
        return 1
    try:
        return _smoke(a, lock)
    finally:
        lock.close()


def _reset_folder(work, keep):
    """Empty `work` except the file `keep`. A symlink or a file is unlinked, never followed; a folder is removed, and a failure is raised."""
    for entry in os.listdir(work):
        full = os.path.join(work, entry)
        if full == keep:
            continue
        if os.path.islink(full) or not os.path.isdir(full):
            os.unlink(full)
        else:
            shutil.rmtree(full)


def _smoke(a, lock):
    work = os.path.abspath(a.work)
    backends = [
        b for b in a.backends.split(",") if b in ENGINES and (installed(b) or getattr(ENGINES.get(b), "STUB", False))
    ]
    missing = pagecache.helper_problem(ENGINES, backends)  # only what will run, before the reset below
    if missing:
        print(missing)
        return 1
    for rec in sorted(
        glob.glob(p(work, "study", "qualify_resources_*.json"))
    ):  # every record, selected or not: the reset below would orphan its resources
        b = os.path.basename(rec)[len("qualify_resources_") : -len(".json")]
        _release_killed(argparse.Namespace(work=p(work, "study"), backend=b, cpus=a.cpus, mem_gb=a.mem_gb))
    _reset_folder(
        work, _lock_path(p(work, "study"))
    )  # the lock file stays: unlinking a held lock would let a second run take a new one
    root = p(work, "data")
    (SUITES[a.suite].generate if a.suite in SUITES else data.generate)(root, a.profile)
    if a.suite in SUITES:
        backends = [b for b in backends if b in SUITES[a.suite].ENGINES]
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
        allow_problems=True,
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
        rc = 0
        try:
            rc = core.smoke_step(parser(), sub, "load", lambda: _load_in_child(sub))
            if rc:  # a failed or crashed load: the qualify would run on a missing or partial store
                print(f"{b}: load stopped with code {rc}")
                return 1
            # A database in one container qualifies in that container, which is told that this smoke holds the lock
            os.environ[SMOKE_LOCK_ENV] = _lock_path(sub.work)
            try:
                rc = core.smoke_step(parser(), sub, "qualify", lambda: cmd_qualify(sub, held_lock=lock))
            finally:
                del os.environ[SMOKE_LOCK_ENV]
        except Exception as e:  # a failed prerequisite: the solo pass would run on missing forms
            smoke_check.note(errors, f"{b}: qualify stopped: {type(e).__name__}: {str(e)[:300]}")
            return 1
        if rc:  # a status, not an exception: the solo pass would run on incomplete forms
            print(f"{b}: qualify stopped with code {rc}: {QUALIFY_CODES.get(rc, 'failed')}")
            return 1
    cmd_solo(sub)
    table = outcome_table(
        core.read_rows(p(sub.work, "rows.jsonl")),
        backends,
        {lsqb.SUITE: gc.LSQB, snb.SUITE: snb.IDS, snb_bi.SUITE: gc.BI}.get(a.suite, gc.ALL),
    )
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
            sp.add_argument("--only", default="", help="comma list of cells to keep (smoke)")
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

    s = sub.add_parser("make-synth")
    s.add_argument("--data-root", required=True)
    s.add_argument("--profile", default="smoke", choices=sorted(data.PROFILES))
    s.add_argument(
        "--suite",
        default="lanes",
        choices=["lanes", *SUITES],
        help="lsqb, snb, or snb_bi: that suite's schema and cells",
    )
    s.set_defaults(f=cmd_make_synth)
    s = sub.add_parser("make-lsqb")
    s.add_argument("--data-root", required=True)
    s.add_argument("--lsqb-dir", required=True, help="an unpacked LSQB social-network-sf<N>-projected-fk folder")
    s.add_argument("--sf", required=True, choices=sorted(lsqb.EXPECTED), help="picks LSQB's expected counts")
    s.set_defaults(f=cmd_make_lsqb)
    s = sub.add_parser("make-snb")
    s.add_argument("--data-root", required=True)
    s.add_argument(
        "--snb-dir",
        required=True,
        help="an unpacked social_network-sf<N>-CsvCompositeMergeForeign-LongDateFormatter folder",
    )
    s.add_argument(
        "--validation", required=True, help="the published validation_params-sf<N>.csv of the same scale factor"
    )
    s.add_argument("--sf", required=True, type=_number, help="the scale factor of both, such as 0.1 or 1")
    s.add_argument("--per-query", type=int, default=20, help="published reads checked for each read query")
    s.add_argument("--upto", type=int, default=50_000, help="the operations of the validation file that are replayed")
    s.set_defaults(f=cmd_make_snb)
    s = sub.add_parser("make-snb-bi")
    s.add_argument("--data-root", required=True)
    s.add_argument(
        "--snapshot",
        required=True,
        help="the `initial_snapshot` folder of an unpacked bi-sf<N>-composite-merged-fk archive",
    )
    s.add_argument(
        "--parameters", required=True, help="the unpacked `parameters-sf<N>` folder of the published BI parameters"
    )
    s.add_argument("--sf", required=True, type=_number, help="the scale factor of both, such as 0.1 or 1")
    s.add_argument("--per-variant", type=int, default=5, help="bindings of each parameter file")
    s.set_defaults(f=cmd_make_snb_bi)
    s = sub.add_parser("make-ldbc")
    s.add_argument("--data-root", required=True)
    s.add_argument(
        "--snb-dir",
        required=True,
        help="the unpacked social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter folder",
    )
    s.add_argument(
        "--max-persons",
        type=int,
        default=0,
        help="keep the N best-connected persons and what hangs on them (0: the whole graph)",
    )
    s.set_defaults(f=cmd_make_ldbc)
    s = sub.add_parser("check-data")
    common(s)
    s.set_defaults(f=cmd_check_data)
    s = sub.add_parser("prepare")
    common(s)
    s.set_defaults(f=cmd_prepare)
    s = sub.add_parser("print-queries")
    s.add_argument("--out", default="")
    s.add_argument(
        "--data-root", default="", help="print the texts of this data root's suite (without it: the lane's SQL)"
    )
    s.set_defaults(f=cmd_print_queries)
    s = sub.add_parser("options")
    s.set_defaults(f=cmd_options)
    s = sub.add_parser("load")
    common(s)
    s.add_argument("--backend", required=True, choices=list(ge.ENGINES))
    s.set_defaults(f=cmd_load)
    s = sub.add_parser("qualify")
    common(s)
    s.add_argument("--backend", required=True, choices=list(ge.ENGINES))
    s.add_argument(
        "--cap-s",
        type=float,
        default=core.CAP_S,
        help="the cap of one form (the shared 300 s of PREREG section 6; a test sets it short)",
    )
    s.set_defaults(f=cmd_qualify)
    s = sub.add_parser("readback")
    common(s)
    s.add_argument("--backend", required=True, choices=list(ge.ENGINES))
    s.add_argument("--only-class", default="", choices=["", *bc.CLASSES])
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
    s.add_argument("--suite", default="lanes", choices=["lanes", *SUITES])
    s.add_argument("--backends", default=",".join(BACKENDS))
    s.add_argument("--profile", default="smoke", choices=sorted(data.PROFILES))
    s.add_argument("--cpus", default="0-5")
    s.add_argument("--budget-gb", type=float, default=None)
    s.add_argument("--margin-mb", type=int, default=None)
    s.add_argument("--mem-gb", type=int, default=2)
    s.add_argument("--only", default="", help="comma list of cells to keep")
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
