#!/usr/bin/env python3
"""The cross-model lane: one command for every step of the study (rules in PREREG-cross-model-lane.md, design 3.10 of docs/next-design.md).

  generate     the data root of a profile: the stand-in (smoke, micro) or, with `--profile small --sources DIR`, the registered Caselaw and CourtListener join built from
               the public files of datasets/manifest.json (cross_model_real.py; a missing source is an error that names it)
  join-report  measure the join on an edge file (shares of cases with an edge, degree distribution); no data root needed
  check-data   verify the data root against its SHA-256 manifest (`inputs.json`); `--deep` also re-reads the files and checks the row hashes
  prepare      draw the seeded bindings of CM01 to CM12 and compute the exact top-10 (top-100 for CM12) of every vector step (the oracle)
  load         bulk-load one engine once into a store (the state the read cells run on)
  qualify      untimed: pick each operation's form per engine and check its answer (a write operation by its post-state on a copy), run the CM10 atomicity trial, check that
               the bulk-loaded state equals the manifest, read back the setting of each class and count the `fsync` calls against commits
  solo / plan / parallel / analyze   the passes of the table lanes, unchanged (table_driver, table_core, table_analyze), over these cells
  run-one      (internal) one run in this process, prints one ROW line
  smoke        every step on a tiny stand-in data root, then the cells and outcomes table

Run with the engines' packages in one environment, for example
  uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.55.0 python -I cross_model_lane/cross_model_cli.py ...
"""

import argparse
import gzip
import hashlib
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

import cross_model_cells as cc  # noqa: E402
import client_runner  # noqa: E402  (experiments/, on the path since the import above)
import cross_model_data as data  # noqa: E402
import cross_model_effort as ceff  # noqa: E402
import cross_model_engines as ce  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
import vendor_memory  # noqa: E402

EXP = os.path.dirname(HERE)
if EXP not in sys.path:
    sys.path.insert(0, EXP)
import bounded_class as bc  # noqa: E402
import pagecache  # noqa: E402
import smoke_check  # noqa: E402
from vector_lane import index_settings  # noqa: E402


def setup():
    """Tell the shared harness this lane family before anything reads a cell id: rows say cross_model_lane/1, no lane is an OLTP lane (one stream, no concurrent clients:
    n=5 for every cell), and the driver starts this file for a run. Called by `main`, never at import."""
    core.HARNESS = cc.HARNESS
    core.use_lanes((cc.LANE_READ, cc.LANE_WRITE), ())
    driver.CLI = os.path.abspath(__file__)


ENGINES = {**ce.ENGINES, **ce.STUBS}
BACKENDS = list(ce.ENGINES) + list(ce.STUBS)


def p(work, *a):
    return os.path.join(work, *a)


def read_json(path, gz=False):
    with gzip.open(path, "rt") if gz else open(path) as fh:
        return json.load(fh)


def split_digest(params, golden):
    payload = json.dumps([params, golden], sort_keys=True).encode()
    return hashlib.sha256(payload).hexdigest()


def prepared(work, *, qualify=False):
    params = read_json(p(work, "params.json"))
    golden = read_json(p(work, "golden.json.gz"), gz=True)
    split = params.pop("split_sha256", None)
    if split is not None or "tuning" in params or "tuning" in golden:
        if split != split_digest(params, golden) or "tuning" not in params or "tuning" not in golden:
            raise SystemExit("invalid cross-model tuning split")
        params["split_sha256"] = split
        tuning, answers = params.pop("tuning"), golden.pop("tuning")
        if qualify:
            params.update(tuning)
            golden.update(answers)
    return params, golden


def without_operations(forms):
    """The forms file of a study whose indexes were built with other settings (#1315), without what it found of any operation: vector steps, the writes whose state is
    checked by a vector search, and the rest, all on a store that is built again."""
    return {k: v for k, v in forms.items() if k.startswith("_")}


def read_forms(path, split):
    forms = read_json(path) if os.path.exists(path) else {}
    expected = {"sha256": split} if split else None
    if set(forms) - {"_index_settings"} and forms.get("_split_sha256") != expected:
        raise SystemExit(f"{path}: cached forms belong to a different tuning split")
    if forms and forms.get("_index_settings") != FORMS_SETTINGS:
        forms = without_operations(forms)
    return forms


def stamp_forms(path):
    """Before the check starts: drop from the file what was found on other vector index settings, and mark the file with the present ones, so that what the
    supervisor adds for a query it had to end belongs to them too."""
    forms = read_json(path) if os.path.exists(path) else {}
    if forms.get("_index_settings") != FORMS_SETTINGS:
        forms = without_operations(forms)
        core.write_json_atomic(path, {**forms, "_index_settings": FORMS_SETTINGS})


FORMS_SETTINGS = {"tag": index_settings.TAG}  # the entry `_index_settings` of a forms file


def check_store(store):
    """A store's vector index belongs to the settings it was built under (#1315): one built under others, or with no load record to say under which, is never read."""
    path = os.path.join(store, "load.json")
    if not os.path.exists(path) or read_json(path).get("index_settings") != index_settings.TAG:
        raise SystemExit(f"{store}: built under other vector index settings than {index_settings.TAG}, load it again")


def drop_old_forms(a):
    """Before a check: `stamp_forms`, after the store and the tuning split were looked at, so that a check that is refused leaves the file as it is."""
    check_store(p(a.work, "store", a.backend))
    fpath, ppath = p(a.work, f"forms_{a.backend}.json"), p(a.work, "params.json")
    read_forms(fpath, read_json(ppath).get("split_sha256") if os.path.exists(ppath) else None)
    stamp_forms(fpath)


def open_or_close(eng, *args):
    """`eng.open(*args)`, and the engine is closed when the open raises: a served engine has started its container by then, and nothing else would stop it (#883)."""
    try:
        eng.open(*args)
    except BaseException:
        try:
            eng.close()
        except Exception:
            pass
        raise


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


def cmd_generate(a):
    man = data.generate(a.data_root, a.profile, a.seed, standin_flag=a.standin, sources=a.sources)
    print(
        f"{a.data_root}: {man['generator']['kind']} generator, profile {a.profile}, {man['tables']['records']['rows']} records, {man['tables']['edges']['rows']} edges"
    )
    for line in man.get("stages", []):
        print("  " + line)
    return 0


def cmd_join_report(a):
    import cross_model_real as real

    arr_a, arr_b = real.read_edges(a.edges, a.rows)
    rep = real.join_report(arr_a, arr_b, a.rows)
    probs = real.check_report(rep, a.expect_edges)
    rep["problems"] = probs
    text = json.dumps(rep, indent=1, sort_keys=True)
    if a.out:
        with open(a.out, "w") as fh:
            fh.write(text + "\n")
    print(text)
    return 1 if probs else 0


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
    disjoint = getattr(a, "disjoint_tuning", False)
    if disjoint and os.listdir(a.work):
        raise SystemExit("disjoint tuning requires a fresh work directory")
    params_path = p(a.work, "params.json")
    if os.path.exists(params_path):
        try:
            previous = read_json(params_path)
        except json.JSONDecodeError:
            # A legacy first prepare could leave a partial file. Never replace
            # unknown bindings alongside existing forms, answers or results.
            if set(os.listdir(a.work)) != {"params.json"}:
                raise SystemExit("damaged parameters alongside existing data, use a fresh work directory") from None
        else:
            if "split_sha256" in previous or "tuning" in previous:
                raise SystemExit("refusing to overwrite an existing disjoint tuning split")
    params, golden = data.draw_params(a.data_root, man["profile"], disjoint_tuning=disjoint)
    params["inputs_sha256"] = core.sha256_file(p(a.data_root, "inputs.json"))
    params["tables"] = man["tables"]
    params["generator"] = {k: man["generator"].get(k) for k in ("kind", "name", "seed", "n", "dim")}
    if disjoint:
        params["split_sha256"] = split_digest(params, golden)
        print("disjoint tuning split", params["split_sha256"])
    with open(params_path + ".tmp", "w") as fh:
        json.dump(params, fh, sort_keys=True)
    os.replace(params_path + ".tmp", params_path)
    with gzip.open(p(a.work, "golden.json.gz"), "wt") as fh:
        json.dump(golden, fh)
    print(
        f"prepared {len(data.READ_OPS) + len(data.WRITE_OPS)} operations with {params['k']} results per vector step ({data.CM12_K} for CM12), answers sha256 {params['answers_sha256'][:16]}"
    )
    return 0


def cmd_load(a):
    """One load with its index build, under the limit of its size (`core.load_supervised`), enforced from outside the process that loads."""
    return core.load_supervised(
        a.work,
        a.backend,
        p(a.work, "store", a.backend),
        cc.scale_name(getattr(a, "profile", None) or "small"),
        lambda: _load_body(a),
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
    info["index_settings"] = index_settings.TAG
    core.memory_peak.stage("check")  # what follows is the harness's own work
    man = read_json(p(a.data_root, "inputs.json"))
    want = {m: t["rows"] for m, t in man["tables"].items()}
    info.update(
        {
            "backend": a.backend,
            "scale": cc.scale_name(man["profile"]),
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


def stub_form(eng_cls, op):
    if op in eng_cls.CANNOT:
        return {"outcome": "cannot express", "error": eng_cls.CANNOT[op], "tried": []}
    return {"outcome": "not run", "error": eng_cls.reason, "tried": []}


def classify(eng):
    return lambda e: "syntax" if eng.is_syntax_error(e) else "error"


CHILD = """
import json, sys, time
sys.path[:0] = {paths!r}
import cross_model_engines as ce
e = ce.ENGINES[{backend!r}](cpus={cpus!r}, mem_gb=1, durability={cls!r})
e.probe_open({run_dir!r})
t0 = time.time()
for i in range({n}):
    e.probe_commit(i)
t1 = time.time()
print(json.dumps({{"t0": t0, "t1": t1}}))
"""


def durability_record(a, commits=300):
    """Per class (design 3.0): the setting read back from the running engine, and the durability calls per commit counted under a tracer in a short untimed pass of
    single-row commits. Returns ({class: record}, ok). `ok` is False when a read-back differs or a count fails its rule; a tracer that cannot run is `not run` with its
    reason, never a pass."""
    out, ok_all = {}, True
    key = cc.ENGINE_DESIGN_ROW.get(a.backend)
    if (
        key is None
    ):  # a composed stack has no row of 6.6 of its own (its check cell is the SQLite member's, so both classes are read back): the class is read back, and no sync call is counted
        return {}, not bc.readback_classes(
            p(a.work, f"durability_readback_{a.backend}.json"),
            [bc.BOUNDED, bc.STRICT],
            lambda cls: make_engine(a.backend, a, cls),
            lambda eng, run_dir: open_or_close(eng, p(a.work, "store", a.backend), run_dir, False),
            lambda cls: p(runs_of(a), f"readback-{cls}"),
        )
    for cls in [bc.BOUNDED] + ([bc.STRICT] if bc.has_check_cell(key) else []):
        run = p(runs_of(a), f"dur-{cls}")
        e = make_engine(a.backend, a, cls)
        if getattr(ENGINES[a.backend], "klass", "") == "served":
            open_or_close(
                e, p(a.work, "store", a.backend), run + "-open", True
            )  # a served engine has no in-process probe: its class is read back from a run on a copy of the store
        else:
            e.probe_open(run + "-open")
        ok, bad = e.settings_ok()
        fields = e.durability_fields()
        e.close()
        shutil.rmtree(run + "-open", ignore_errors=True)
        if getattr(ENGINES[a.backend], "klass", "") == "served":
            check_ = {
                "class": cls,
                "status": "not run",
                "reason": "a served engine: its sync calls are counted on the server side by the durability audit (docs/durability-audit.md)",
            }
            counted = check_
        else:
            counted = bc.count_sync_calls(
                CHILD.format(
                    paths=[HERE, TL, EXP], backend=a.backend, cls=cls, run_dir=run + "-traced", n=commits, cpus=a.cpus
                ),
                commits,
                run + "-trace",
                cpus=a.cpus,
            )
            check_ = (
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
            "sync_check": check_,
        }
        ok_all = ok_all and ok and check_["status"] != "failed"
        for d in ("-traced", "-trace"):
            shutil.rmtree(run + d, ignore_errors=True)
        print(
            a.backend,
            cls,
            "settings read back",
            "ok" if ok else f"DIFFER {bad}",
            "|",
            check_["status"],
            check_.get("calls_per_commit", ""),
            check_.get("reason", ""),
        )
    return out, ok_all


def runs_of(a):
    """The folder of the working copies of one engine's check: its own, because the checks of several engines can run at once in one work folder."""
    return p(a.work, "run", a.backend)


def cmd_qualify(a):
    """The untimed check, under the cap of one query (`core.CAP_S`) that a second process enforces: a query that is over it is on file as `over cap` and the check goes on with the next. An engine whose load passed its limit has nothing to check."""
    name = a.backend
    if core.load_over_cap_for_qualify(a.work, name):
        print(name, "load over cap: no queries to check")
        return 0
    drop_old_forms(a)
    return core.qualify_supervised(
        a.work,
        name,
        p(a.work, f"forms_{a.backend}.json"),
        lambda: _qualify_body(a),
        label=a.backend,
        scale=cc.scale_name(getattr(a, "profile", None) or "small"),
    )


def _qualify_body(a):
    params, golden = prepared(a.work, qualify=True)
    man = read_json(p(a.data_root, "inputs.json"))
    fpath = p(a.work, f"forms_{a.backend}.json")
    split = params.get("split_sha256")
    forms = read_forms(fpath, split)
    forms["_index_settings"] = FORMS_SETTINGS
    if split and "_split_sha256" not in forms:
        # The watchdog can save an outcome before the first form check returns.
        forms["_split_sha256"] = {"sha256": split}
        core.write_json_atomic(fpath, forms)
    grader = cc.Grader(a.data_root, params, golden)
    store = p(a.work, "store", a.backend)
    check_store(store)
    eng = make_engine(a.backend, a)
    runs = runs_of(a)
    shutil.rmtree(runs, ignore_errors=True)  # what an ended process of this check left
    run_dir = p(runs, "qualify")
    core.open_loaded(eng, lambda: eng.open(store, run_dir, False), a.work, a.backend)
    ok, bad = eng.settings_ok()
    if not ok:
        print("settings differ:", bad)
        return 1
    eng.dim = params["dim"]
    counter = [0]

    cur_effort = [
        None
    ]  # the effort record of the operation being qualified: a writable copy runs the vector step of CM07 at it

    def open_writable():
        counter[0] += 1
        e = make_engine(a.backend, a)
        open_or_close(e, store, p(runs, f"qualify-w{counter[0]}"), True)
        e.dim = params["dim"]
        ceff.apply(e, cur_effort[0])
        return e

    for op in cc.OPS:
        if op in forms and (
            op not in ceff.VECTOR_OPS
            or "effort" in forms[op]
            or forms[op].get("outcome") in ("over cap", "out of memory")
        ):  # a form file from before the effort ladder is qualified again
            continue
        _ = grader.corpus  # read now, once per process: else its first query would read it inside its time limit
        # the search effort first (recall only, untimed), then the form check at the chosen effort
        cur_effort[0] = ceff.qualify_effort(eng, op, forms, params, golden)
        if cur_effort[0] and cur_effort[0].get("mode") == "ladder":
            print(
                a.backend,
                op,
                "effort",
                cur_effort[0]["knob"],
                "chosen",
                cur_effort[0]["chosen"],
                "reached" if cur_effort[0]["reached"] else "NOT REACHED",
                "mean recall",
                round(cur_effort[0]["chosen_recall_mean"], 4),
                "worst binding",
                round(cur_effort[0]["chosen_recall_min"], 4),
            )
        if (cur_effort[0] or {}).get(
            "outcome"
        ) == "out of memory":  # the search itself lost the server: no form to check
            forms[op] = {
                "outcome": "out of memory",
                "error": cur_effort[0]["error"],
                "tried": [],
                "effort": cur_effort[0],
            }
            core.write_json_atomic(fpath, forms)
            print(a.backend, op, forms[op]["outcome"])
            if "from" not in cur_effort[0]:  # a follower searched nothing: its server was not lost now
                core.reopen_after_kill(forms[op], eng)
            continue
        fallback = (cur_effort[0] or {}).get("mode") == "exact_fallback"
        forms[op] = cc.qualify_op(
            eng, op, params, grader, classify(eng), open_writable, [cur_effort[0]["method"]] if fallback else None
        )
        if cur_effort[0] is not None:
            forms[op]["effort"] = cur_effort[0]
            if (
                cur_effort[0].get("mode") == "ladder"
                and not cur_effort[0]["reached"]
                and forms[op]["outcome"] in ("answered", "rewrite")
            ):
                # no rung reaches the floor on the mean: the cell stays `wrong` (the form check judges one binding and cannot see it)
                forms[op].update(
                    outcome="wrong",
                    note=f"the mean recall@{data.op_k(op)} is under {cur_effort[0]['floor']} at every rung",
                )
            if cur_effort[0].get("mode") == "error" and forms[op]["outcome"] in ("answered", "rewrite"):
                # the form answers, at the default effort and under no recall floor: no form is kept, so no timed cell runs it
                forms[op] = {
                    "outcome": "error",
                    "error": cur_effort[0]["error"],
                    "tried": forms[op].get("tried", []),
                    "effort": cur_effort[0],
                }
        core.write_json_atomic(fpath, forms)
        print(a.backend, op, forms[op]["outcome"], forms[op].get("form", ""))
        core.reopen_after_kill(forms[op], eng)
        for t_ in (
            forms[op].get("tried", [])[:-1] if forms[op]["outcome"] == "rewrite" else []
        ):  # the forms that were tried first and not accepted, with what the engine answered
            print("   tried", t_.get("form"), t_.get("status"), (t_.get("error") or t_.get("note") or "")[:300])
        if op in cc.WRITES:
            core.go_on_in_a_new_process(eng)
    state = eng.state_digests()
    if (
        hasattr(eng, "clock") and hasattr(eng.clock, "inside")
    ):  # the composed stacks: the time in our glue against the time in the three engines (design 3.10), over the qualify calls
        gs = eng.run_stats()
        print(
            f"{a.backend} glue share {gs['glue_share']:.3f} (glue {gs['glue_s']:.2f} s of {gs['op_s']:.2f} s in the operations, qualify calls on the smoke profile)"
            if gs["glue_share"] is not None
            else f"{a.backend} glue share not measured"
        )
    eng.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    if cc.TRIAL not in forms:

        def trial_engine():
            e = make_engine(a.backend, a)
            open_or_close(e, store, p(runs, "qualify-trial"), True)
            return e

        forms[cc.TRIAL] = cc.qualify_trial(trial_engine, params)
        core.write_json_atomic(fpath, forms)
        print(a.backend, cc.TRIAL, forms[cc.TRIAL]["outcome"], "torn", forms[cc.TRIAL].get("torn"))
    equal = state == {m: {"rows": t["rows"], "row_hash": t["row_hash"]} for m, t in man["tables"].items()}
    load = {"digests": state, "equal_to_manifest": equal, "bulk_path": eng.BULK_PATH}
    json.dump(load, open(p(a.work, f"load_{a.backend}.json"), "w"), indent=1)
    print(a.backend, "loaded state: equal to the manifest" if equal else "LOADED STATE DIFFERS FROM THE MANIFEST")
    dur, dur_ok = durability_record(a)
    json.dump(dur, open(p(a.work, f"durability_{a.backend}.json"), "w"), indent=1, default=str)
    shutil.rmtree(runs, ignore_errors=True)
    return 0 if equal and dur_ok else 1


def cmd_run_one(a):
    cell = json.loads(a.cell_json)
    eng = make_engine(
        cell["backend"], a, bc.class_of_cell(cell["durability_class"])
    )  # a read-only cell has no class: its engine is opened in the default
    fpath = p(a.work, f"forms_{cell['backend']}.json")
    params, golden = prepared(a.work)
    forms = read_forms(fpath, params.get("split_sha256"))

    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)

    check_store(p(a.work, "store", cell["backend"]))
    cc.execute(
        cell,
        eng,
        p(a.work, "store", cell["backend"]),
        a.run_dir,
        forms,
        params,
        cc.Grader(a.data_root, params, golden),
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
    man = read_json(p(a.data_root, "inputs.json"))
    scale = cc.scale_name(man["profile"])
    params_path = p(a.work, "params.json")
    split = read_json(params_path).get("split_sha256") if os.path.exists(params_path) else None
    for b in a.backends.split(","):
        fp = p(a.work, f"forms_{b}.json")
        forms = read_forms(fp, split)
        for c in cc.cell_list([b], scale):
            if only and c["workload"] not in only:
                continue
            w = client_runner.split(c["workload"])[0]  # a client count shares the form of its operation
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
    driver.static_rows(ctx, [(c, f) for c, f in cs if not f.get("method")])
    driver.solo_pass(ctx, [(c, bool(f.get("method"))) for c, f in cs if not cc.is_check_cell(c)], reps=a.reps)
    check_cells = [(c, bool(f.get("method"))) for c, f in cs if cc.is_check_cell(c)]
    if check_cells:  # only the `strict` check cell, for the `solo` command (the mixed pass runs it like every other cell, design 3.0)
        driver.solo_pass(ctx, check_cells, reps=cc.CHECK_REPS)
    return 0


def cmd_plan(a):
    params_path = p(a.work, "params.json")
    if os.path.exists(params_path) and "split_sha256" in read_json(params_path):
        params, _ = prepared(a.work)
        for backend in a.backends.split(","):
            read_forms(p(a.work, f"forms_{backend}.json"), params["split_sha256"])
    rows = core.read_rows(p(a.work, "rows.jsonl"))
    sched = core.build_schedule(
        core.plan_stats(
            analyze.solo_stats(core.without_over_cap_loads(a.work, rows)),
            lambda: [core.cell_id(c) for c, f in study_cells(a) if not f.get("load_over_cap") and f.get("method")],
            getattr(a, "peak_fallback_gb", None),
            calibration=core.calibration_stats(rows),
        ),
        **core.calibration_first_kwargs(getattr(a, "calibration_first_gb", None)),
        **core.sq.needed_kwargs(a),
    )  # as the graph lane's plan: the pass has no solo runs, so a cell with no solo peak is queued at the fallback cap and calibrated first (#883)
    probs = core.schedule_check(sched)
    json.dump(sched, open(p(a.work, "schedule.json"), "w"), indent=1)
    print(
        f"schedule: {len(sched['needed'])} queued cells, {len(sched['cells'])} cells, {len(probs)} problems; schedule sha256 {core.sha256_file(p(a.work, 'schedule.json'))[:16]}"
    )
    for x in probs[:10]:
        print("  " + x)
    return 1 if probs and not a.allow_problems else 0


def store_of_cell(work, cell):
    """Reject stale SurrealDB stores during the mixed pass preflight."""
    backend = cell["backend"]
    store = p(work, "store", backend)
    if backend in (ce.CmSurreal.name, ce.CmSurrealEmbedded.name) and os.path.isdir(store):
        try:
            ce.CmSurreal._check_hnsw_load(store)
        except (OSError, ValueError, RuntimeError) as exc:
            raise core.sq.QueueError(f"{store}: {exc}") from exc
    return store


def parallel_lane(a):
    """(ctx, schedule, cells) of this lane's parallel pass: what `driver.parallel_pass` takes, and what a mixed pass (experiments/mixed_pass.py) merges."""
    sched = read_json(p(a.work, "schedule.json"))
    cs = study_cells(a)
    ctx = mkctx(a)
    ctx["static"] = [(c, f) for c, f in cs if not f.get("load_over_cap") and not f.get("method")]
    return ctx, sched, [c for c, f in cs if not f.get("load_over_cap") and f.get("method")]


def cmd_parallel(a):
    ctx, schedule, cells = parallel_lane(a)
    for cell in cells:
        if core.cell_id(cell) in schedule["needed"]:
            store_of_cell(a.work, cell)
    driver.parallel_pass(ctx, schedule, cells)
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
    cells = sorted(
        {(w, d) for w, d, _ in first},
        key=lambda x: (
            cc.OPS.index(client_runner.split(x[0])[0]),
            client_runner.counted(x[0]),
            client_runner.split(x[0])[1],
            x[1],
        ),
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
            if r.get("form"):
                o += f" ({r['form']})"
            if r.get("durability_flag"):
                o += f" [{r['durability_flag']}]"
            if "is a stub" in str(r.get("error")):
                o = "stub"
            elif r.get("outcome") != "answered" and r.get("error"):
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
    os.environ.setdefault(client_runner.RUN_ENV, "1")  # a smoke checks the client cells, it does not time them
    work = os.path.abspath(a.work)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    root = p(work, "data")
    data.generate(root, a.profile)
    backends = [
        b for b in a.backends.split(",") if b in ENGINES and installed(b) or getattr(ENGINES.get(b), "STUB", False)
    ]
    sub = argparse.Namespace(
        data_root=root,
        work=p(work, "study"),
        cpus=a.cpus,
        mem_gb=a.mem_gb,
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
        except Exception as e:  # noqa: BLE001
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
    s.add_argument("--profile", default="smoke", choices=sorted(data.PROFILES))
    s.add_argument("--seed", type=int, default=data.GEN_SEED)
    s.add_argument("--standin", action="store_true", help="required for the stand-in profiles (smoke, micro)")
    s.add_argument(
        "--sources",
        default=None,
        help="profile small: the folder with the public source files (cross_model_real.SOURCES names them)",
    )
    s.set_defaults(f=cmd_generate)
    s = sub.add_parser("join-report")
    s.add_argument(
        "--edges", required=True, help="edges_1000000.u32: little-endian uint32 pairs (citing row, cited row)"
    )
    s.add_argument("--rows", type=int, default=1_000_000, help="the number of cases (the prefix)")
    s.add_argument("--expect-edges", type=int, default=None, help="the pinned row count of the file")
    s.add_argument("--out", default=None)
    s.set_defaults(f=cmd_join_report)
    s = sub.add_parser("check-data")
    common(s)
    s.add_argument("--deep", action="store_true", help="also re-read the data and compare the row hashes")
    s.set_defaults(f=cmd_check_data)
    s = sub.add_parser("prepare")
    common(s)
    s.add_argument(
        "--disjoint-tuning", action="store_true", help="use separate tuning queries in a fresh work directory"
    )
    s.set_defaults(f=cmd_prepare)
    s = sub.add_parser("load")
    common(s)
    s.add_argument("--backend", required=True, choices=list(ce.ENGINES))
    s.set_defaults(f=cmd_load)
    s = sub.add_parser("qualify")
    common(s)
    s.add_argument("--backend", required=True, choices=list(ce.ENGINES))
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
    core.sq.add_needed_args(s)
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
    s.add_argument("--profile", default="smoke", choices=["smoke", "micro"])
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
