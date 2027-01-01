#!/usr/bin/env python3
"""The text-search lane: one command for every step of the study (rules in PREREG-text-search-lane.md, steps in docs/reproduce-next.md, cell `text_search_lane`).

  make-inputs  a data root: a synthetic BEIR-shaped one (--synthetic, tests and smoke only), or the BEIR zips that the caller already holds (--zip KEY=PATH, md5 checked
               against the design's), or files already unpacked (--adopt KEY); writes `inputs.json` (SHA-256 of every file). Nothing is downloaded
  check-data   verify the data root against its SHA-256 manifest
  prepare      per dataset: the seeded query lists, the expected sets, the load digest, the documents of the write cells and the passage set of the hybrid class (`hybrid_set/`, #887) (writes params.json)
  load         load one engine once into a store by its documented bulk path, in a configuration, and check the count and digest of the loaded state against the oracle's
  qualify      untimed: pick each class's form per engine and configuration and check its answer (writes forms_<engine>.<config>.<dataset>.json)
  t02-apart    one engine on a loaded store: the T02 top k and the count of all matches of the first questions, each timed apart, twice, and each under the cap of one query
               (writes t02_apart.<engine>.<config>.<dataset>.json; a diagnostic of #794, never a result)
  capabilities untimed: BM25 parameter control, analyzer choice, an engine's own fusion (works or cannot)
  readback     untimed: the engine opened at `bounded` and at `strict` on a loaded store, each setting read back from the running engine (any engine, served ones too)
  durability   untimed: at each class (`bounded`, and `strict` for an engine that has a setting that loosens the commit) the setting read back from the running engine, and the count of
               `fsync` and `fdatasync` calls against commits in a short pass of single-document inserts under `strace` (writes durability_<engine>.json); `not run` where no tracer runs
  solo / plan / parallel / analyze   the passes of the table lanes, unchanged (table_driver, table_core, table_analyze), over these cells
  run-one      (internal) one run in this process, prints one ROW line
  smoke        every step on a tiny synthetic data root: every cell once per engine, then the cells and outcomes table

Run with the engines' packages in one environment, for example
  uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.55.0 python -I text_search_lane/text_search_cli.py ...
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import text_search_cells as tc  # noqa: E402
import text_search_data as data  # noqa: E402
import text_search_engines as te  # noqa: E402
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


def setup():
    """Tell the shared harness this lane before anything reads a cell id: rows say text_search_lane/1, the write cells of `text_search_write` are the lane's OLTP cells (20 runs per
    side as the table lanes' registration), the query and load cells run n=5 per side, and the driver starts this file for a run. Called by `main`, never at
    import, so a test session that also imports the table lanes keeps their settings."""
    core.HARNESS = tc.HARNESS
    core.use_lanes((tc.LANE_QUERY, tc.LANE_LOAD, tc.LANE_WRITE), (tc.LANE_WRITE,))
    driver.CLI = os.path.abspath(__file__)


ENGINES = {**te.ENGINES, **te.STUBS}
BACKENDS = list(te.ENGINES) + list(te.STUBS)
DATASET_KEYS = (
    "nq",
    "cohere",
)  # the small size; HotpotQA and the large Cohere prefix are not part of this kit's first study


def p(work, *a):
    return os.path.join(work, *a)


def read_json(path):
    with open(path) as fh:
        return json.load(fh)


def stub(name):
    return getattr(ENGINES[name], "STUB", False)


def make_engine(name, a, durability=None, config=None, dataset=None):
    if stub(name):
        return ENGINES[name](cpus=a.cpus, mem_gb=a.mem_gb)
    return ENGINES[name](
        cpus=a.cpus,
        mem_gb=a.mem_gb,
        durability=durability or getattr(a, "durability", bc.DEFAULT_CLASS),
        config=config or getattr(a, "config", "aligned"),
        dataset=dataset or getattr(a, "dataset", "nq"),
    )


def store_of(work, dataset, backend, config, vectors=False):
    """The store of an engine, a configuration and a dataset. The hybrid class (T08) has a store of its own, `<backend>.<config>.vec`: the text side again with the vectors and their index,
    so that a vector build over the limit costs T08 only and never the NQ store of T02."""
    return p(work, "store", dataset, f"{backend}.{config}" + (".vec" if vectors else ""))


def store_of_cell(work, cell):
    """The store a cell opens (a mixed pass checks it is on disk before it plans); a bulk-load cell builds a fresh one and opens none."""
    if tc.is_load(cell):
        return None
    cls, cfg = tc.split_workload(cell["workload"])
    return store_of(work, data.BY_SCALE[cell["scale"]], cell["backend"], cfg, cls == "T08")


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
        ds["vectors"] = {
            "dim": ds["vectors"]["dim"],
            "corpus": p(a.data_root, ds["vectors"]["corpus"]),
            "queries": p(a.data_root, ds["vectors"]["queries"]),
            "exclude_rows": sorted({b["qvec"] for b in (ds.get("bindings", {}).get("T08") or [])}),
        }
    ds["hybrid_passages"] = data.DATASETS[key].get("hybrid_passages")
    if ds.get("hybrid"):
        ds["hybrid"] = dict(ds["hybrid"], **{k: p(a.work, ds["hybrid"][k]) for k in ("root", "corpus", "vectors")})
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
    print(
        f"data root {a.data_root}: {len(man['files'])} files, datasets {sorted(man['datasets'])}, synthetic {man['synthetic']}"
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
    prof = data.PROFILES[a.profile]
    out = {
        "profile": a.profile,
        "profile_params": prof,
        "seed": data.SEED,
        "inputs_sha256": core.sha256_file(p(a.data_root, "inputs.json")),
        "datasets": {},
    }
    for key in man["datasets"]:
        d = data.DATASETS[key]
        corpus = p(a.data_root, key, data.CORPUS)
        ids, df, piv = data.corpus_stats(corpus, data.SEED, 4 * prof["per_class"] + 10)
        queries, qrels = [], None
        if d["scored"]:
            qrels = data.read_qrels(p(a.data_root, key, data.QRELS))
            queries = [
                (row, qid, text)
                for row, (qid, text) in enumerate(data.read_queries(p(a.data_root, key, data.QUERIES)))
                if qid in qrels
            ]
        sample = data.scored_sample(
            queries
        )  # T02 and T08 time and score these (mmdbbench#857), the same for every engine
        drawn = data.draw_bindings(ids, df, piv, data.SEED, prof, sample)
        bind = {c: (drawn[c] if c in d["classes"] else []) for c in data.CLASS_OPS}
        exp = data.expected_sets(
            corpus, ids, df, bind, data.SEED, prof["sample"], prof["floor"], prof["per_class"]
        )  # T03 and T06: the candidates become the bindings that reach the floor
        entry = {
            "scale": d["scale"],
            "classes": d["classes"],
            "documents": len(ids),
            "bindings": {c: bind[c] for c in d["classes"]},
            "expected": {c: exp[c] for c in d["classes"] if c in exp},
            "digest": data.expected_digest(corpus),
            "insert_docs": data.insert_docs(corpus, prof["inserts"]),
            "change_docs": data.change_docs(corpus, df, prof["t09_ops"] + 8),  # T10, T11; 8 spares for `qualify`
            "profile_params": prof,
            "match_counts": {c: [e["total"] for e in exp[c]] for c in data.FLOOR_CLASSES if c in d["classes"]},
            "judged_queries": len(qrels) if qrels is not None else 0,
        }
        if d["scored"]:
            entry["scored_sample"] = {
                "n": len(sample),
                "judged_total": len(qrels),
                "sha256": data.sample_sha256([q[1] for q in sample]),
            }
        vec = man["datasets"][key].get("vectors_corpus")
        if vec:
            entry["vectors"] = {
                "corpus": vec,
                "queries": man["datasets"][key]["vectors_queries"],
                "dim": os.path.getsize(p(a.data_root, vec)) // 4 // len(ids),
            }
        if vec and d.get("hybrid_passages") and "T08" in d["classes"]:
            entry["hybrid"] = data.make_hybrid_set(
                a.work,
                key,
                corpus,
                p(a.data_root, vec),
                entry["vectors"]["dim"],
                ids,
                qrels,
                prof.get("hybrid_passages", d["hybrid_passages"]),
            )
            print(key, "T08 set", {k: entry["hybrid"][k] for k in ("judged_passages", *data.SET_FIELDS)})
        out["datasets"][key] = entry
        print(key, {c: len(b) for c, b in entry["bindings"].items()}, "documents", len(ids))
    json.dump(out, open(p(a.work, "params.json"), "w"), sort_keys=True)
    return 0


def cmd_load(a):
    """One load with its index build, under the limit of its size (`core.load_supervised`), enforced from outside the process that loads."""
    vec = bool(getattr(a, "vectors", False))
    name = f"{a.backend}.{a.config}.{a.dataset}" + (".vec" if vec else "")
    return core.load_supervised(
        a.work,
        name,
        store_of(a.work, a.dataset, a.backend, a.config, vec),
        data.DATASETS[a.dataset]["scale"],
        lambda: _load_body(a),
    )


def _load_body(a):
    core.disarm_cap()  # the load clock is armed by `Engine.load` around the load itself: the harness's own hashing of the inputs, the reading of the corpus and the state digest are outside the limit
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
    core.track_resources(eng)
    vec = bool(getattr(a, "vectors", False))
    store = store_of(a.work, a.dataset, a.backend, a.config, vec)
    ds = ds_ctx(a, params, a.dataset)
    if vec and not (ds.get("vectors") and "T08" in ds["classes"]):
        print(f"{a.dataset}: no vectors in the data root, no hybrid store to build: T08 stays `not run`")
        return 0
    if vec and not eng.has_vectors():
        print(f"{a.backend}: this adapter has no vector index, no hybrid store to build: T08 is `cannot express`")
        return 0
    want, root = params["datasets"][a.dataset]["digest"], a.data_root
    if vec:  # the hybrid store holds the T08 set of the data set, checked before it is read
        ds = data.hybrid_view(ds)
        h = ds.get("hybrid")
        if h:
            found = (core.sha256_file(h["corpus"]), core.sha256_file(h["vectors"]))
            if found != (h["corpus_sha256"], h["vectors_sha256"]):
                print("the files of the T08 set differ from params.json, nothing is loaded: run `prepare` again")
                return 1
            want, root = ds["digest"], ds["set_root"]
    info = eng.load(root, store, vectors=ds.get("vectors") if vec else None)
    core.memory_peak.stage("check")  # what follows is the harness's own work
    if vec and ds["vectors"].get("passage_set"):
        info["passage_set"] = ds["vectors"]["passage_set"]
    info["digest_ok"] = info["digest"] == want["digest"] and info["digest_rows"] == want["rows"]
    info.update({"backend": a.backend, "inputs_sha256": params["inputs_sha256"], "ts_utc": core.now_utc()})
    core.write_load(store, info, eng)
    print(
        a.backend,
        a.config,
        "loaded in",
        round(info["build_s"], 2),
        "s (index",
        round(info["index_build_s"], 2),
        "s)",
        info["rows"],
        "digest",
        "equal to the oracle's" if info["digest_ok"] else "DIFFERS",
    )
    return 0 if info["digest_ok"] else 1


def classify(eng):
    return lambda e: "syntax" if eng.is_syntax_error(e) else "error"


def drop_old_forms(a):
    """Before a check: the entries that were made on another load of the store or with other bindings or expected sets are dropped, right or wrong ones, so `qualify` does those
    classes again. What each entry was made on is in `qualified_on_<name>.json`; an entry with no such record is dropped too."""
    name = f"{a.backend}.{a.config}.{a.dataset}"
    ds = ds_ctx(a, read_json(p(a.work, "params.json")), a.dataset)
    now = {}
    for cls in [*data.classes_of(a.dataset, a.config), *tc.write_classes(a.backend)]:
        store = store_of(a.work, a.dataset, a.backend, a.config)
        hybrid = store_of(a.work, a.dataset, a.backend, a.config, True)
        if cls == "T08" and os.path.exists(p(hybrid, "load.json")):
            store = hybrid
        try:
            now[cls] = data.sets_sha256(store, None, ds["bindings"].get(cls), ds["expected"].get(cls))
        except FileNotFoundError:
            now[cls] = None  # a store with no load id: nothing says what an entry was made on
    fpath, opath = p(a.work, f"forms_{name}.json"), p(a.work, f"qualified_on_{name}.json")
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    was = read_json(opath) if os.path.exists(opath) else {}
    kept = {c: f for c, f in forms.items() if now.get(c) and was.get(c) == now[c]}
    if kept != forms:
        core.write_json_atomic(fpath, kept)
    core.write_json_atomic(opath, now)


def cmd_qualify(a):
    """The untimed check, under the cap of one query (`core.CAP_S`) that a second process enforces: a query that is over it is on file as `over cap` and the check goes on with the next. An engine whose load passed its limit has nothing to check."""
    name = f"{a.backend}.{a.config}.{a.dataset}"
    core.load_over_cap_for_qualify(a.work, name + ".vec")  # an earlier run's, of the hybrid store
    if core.load_over_cap_for_qualify(a.work, name):
        print(name, "load over cap: no queries to check")
        return 0
    drop_old_forms(a)
    return core.qualify_supervised(
        a.work,
        name,
        p(a.work, f"forms_{a.backend}.{a.config}.{a.dataset}.json"),
        lambda: _qualify_body(a),
        label=f"{a.backend} {a.config} {a.dataset}",
        scale=data.DATASETS[a.dataset]["scale"],
    )


def _qualify_body(a):
    params = read_json(p(a.work, "params.json"))
    ds = ds_ctx(a, params, a.dataset)
    fpath = p(a.work, f"forms_{a.backend}.{a.config}.{a.dataset}.json")
    forms = read_json(fpath) if os.path.exists(fpath) else {}
    eng = make_engine(a.backend, a)
    name = f"{a.backend}.{a.config}.{a.dataset}"
    run_dir = p(a.work, "run", "qualify-" + name)  # its own: a check of another dataset may run beside it
    scale = data.DATASETS[a.dataset]["scale"]
    core.open_loaded(
        eng,
        lambda: eng.open(store_of(a.work, a.dataset, a.backend, a.config), run_dir, True),
        a.work,
        name,
        scale=scale,
    )
    ok, bad = eng.settings_ok()
    if not ok:
        print("settings differ:", bad)
        return 1
    for cls in [c for c in data.classes_of(a.dataset, a.config) if c != "T08"] + tc.write_classes(a.backend):
        if cls in forms:
            continue  # done, on this store and these params (`drop_old_forms`)
        forms[cls] = tc.qualify_class(eng, cls, ds, classify(eng), store_of(a.work, a.dataset, a.backend, a.config))
        core.write_json_atomic(fpath, forms)
        print(a.backend, a.config, cls, forms[cls]["outcome"], forms[cls].get("form", ""))
        core.reopen_after_kill(forms[cls], eng)
    no_vector_index = "T08" in ds["classes"] and "T08" not in forms and not eng.has_vectors()
    if no_vector_index:  # the engine's documented language has no vector top-k: `cannot express`, whatever was built
        forms["T08"] = tc.qualify_class(eng, "T08", ds, classify(eng), store_of(a.work, a.dataset, a.backend, a.config))
        core.write_json_atomic(fpath, forms)
        print(a.backend, a.config, "T08", forms["T08"]["outcome"], forms["T08"].get("form", ""))
    eng.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    if (
        "T08" in ds["classes"] and "T08" not in forms
    ):  # the hybrid class is opened on its own store, built by `load --vectors`
        vstore = store_of(a.work, a.dataset, a.backend, a.config, True)
        if os.path.exists(p(vstore, "load.json")):
            eng = make_engine(a.backend, a)
            vdir = p(a.work, "run", "qualify-vec-" + name)
            core.open_loaded(eng, lambda: eng.open(vstore, vdir, True), a.work, name + ".vec", scale=scale)
            try:
                forms["T08"] = tc.qualify_class(eng, "T08", ds, classify(eng), vstore)
            finally:
                eng.close()
                shutil.rmtree(vdir, ignore_errors=True)
        else:
            forms["T08"] = stub_form(
                "the hybrid store was not built: the converted vectors are not in the data root, so T08 is not run"
            )
        core.write_json_atomic(fpath, forms)
        print(a.backend, a.config, "T08", forms["T08"]["outcome"], forms["T08"].get("form", ""))
    return 0


def sample_check(sample_scores, all_scores, sample_ids, all_ids):
    """The comparison of the scores of the sample with those of every judged question (mmdbbench#857): both sets of figures and their differences."""
    out = {
        "sample_queries": len(sample_ids),
        "all_queries": len(all_ids),
        "sample_sha256": data.sample_sha256(sample_ids),
    }
    for k in ("ndcg_cut_10", "recall_100"):
        out[k] = {"sample": sample_scores[k], "all": all_scores[k], "difference": sample_scores[k] - all_scores[k]}
    return out


def cmd_t02_apart(a):
    """The check of `qualify` puts the T02 top k and the count of all matches under one cap, so a query over it does not say which of the two is slow (#794).
    This times them apart on the first `--questions` questions: all the top k first, then all the counts. Each part of each question runs twice in a row (`first`,
    `second`), so that the top k and the count are both read warm in `second`; `fresh_process` marks a run that was the first query of its process (also after a
    restart for a query over the cap). Each run has the cap of one query, enforced from outside as in `qualify`, and is written as it ends; a query that raises is
    on file as `error` and the next one runs. The store is the one `load` left; the form is the engine's own `q_or` and `count_hits`."""
    name = f"{a.backend}.{a.config}.{a.dataset}"
    out_path = p(a.work, f"t02_apart.{name}.json")
    if a.questions < 1:
        raise SystemExit("--questions must be at least 1")
    if core.load_over_cap(a.work, name):
        print(name, "load over cap: no queries to time")
        return 0
    why = ENGINES[a.backend].unavailable_reason()
    if why:
        print(f"{a.backend}: skipped, {why}")
        return 0
    binds = ds_ctx(a, read_json(p(a.work, "params.json")), a.dataset)["bindings"].get("T02", [])[: a.questions]
    if not binds:
        raise SystemExit(f"{a.dataset} has no T02 questions: nothing to time")
    jobs = [(part, b, turn) for part in ("top", "count") for b in binds for turn in ("first", "second")]
    if os.path.exists(out_path):
        os.remove(out_path)

    def body():
        done = read_json(out_path) if os.path.exists(out_path) else {}
        eng = make_engine(a.backend, a)
        run_dir = p(a.work, "run", "t02-apart-" + a.backend)
        fresh = True
        try:
            core.open_loaded(
                eng,
                lambda: eng.open(store_of(a.work, a.dataset, a.backend, a.config), run_dir, True),
                a.work,
                name,
                into=out_path,  # a diagnostic: in its own file, never the engine's result
                key="open",
            )
            for part, b, turn in jobs:
                key = f"{part} {b['qid']} {turn}"
                if key in done:
                    continue
                core.arm_query(key, part, eng)
                t0 = time.perf_counter()
                try:
                    got = len(eng.q_or(b)["ids"]) if part == "top" else eng.count_hits(b)
                    rec = {"seconds": time.perf_counter() - t0, "returned" if part == "top" else "matches": got}
                except Exception as e:  # HTTP 500, out of heap, a dead server: on file, and the next query runs
                    rec = {"outcome": core.stopped_outcome(fallback="error"), "error": f"{type(e).__name__}: {e}"[:500]}
                core.disarm_query()
                done[key] = {**rec, "k": b["k"], "fresh_process": fresh}
                fresh = False
                core.write_json_atomic(out_path, done)
                core.reopen_after_kill(done[key], eng)
        finally:
            try:
                eng.close()
            except Exception as e:  # a dead engine: the run folder still goes
                print(f"{name}: close failed: {type(e).__name__}: {e}")
            finally:
                shutil.rmtree(run_dir, ignore_errors=True)
        return 0

    def took(rec):
        if rec is None:
            return "not run"
        if rec.get("outcome") == "over cap":
            return f"over the cap of {core.CAP_S} s"
        if rec.get("outcome") == "out of memory":
            return "out of memory"
        text = f"error ({rec['error']})" if rec.get("outcome") == "error" else f"{rec['seconds']:.3f} s"
        return text + (" [fresh process]" if rec["fresh_process"] else "")

    rc = core.qualify_supervised(
        a.work,
        "t02-apart-" + name,
        out_path,
        body,
        label=name,
        scale=data.DATASETS[a.dataset]["scale"],
        into=out_path,  # a diagnostic: in its own file, never the engine's result
        key="open",
    )
    done = read_json(out_path) if os.path.exists(out_path) else {}
    if "open" in done:
        print(f"{name}: {done['open']['outcome']}, {done['open']['error']}")
    for part, b, turn in jobs:
        if turn == "second":
            key = f"{part} {b['qid']}"
            first, second = done.get(f"{key} first"), done.get(f"{key} second")
            matches = f", {second['matches']:,} matches" if second and "matches" in second else ""
            print(f"{name} {key}: {took(second)} (first {took(first)}){matches}")
    return rc


def cmd_sample_check(a):
    """Once, on one fast engine (untimed): the top 100 of EVERY judged question of the dataset, scored over the fixed sample and over all of them, side by side.
    It runs the whole judged set once (3,452 searches for NQ), so choose an engine that answers in milliseconds; nothing here is timed or a result."""
    name = f"{a.backend}.{a.config}.{a.dataset}"
    scale = data.DATASETS[a.dataset]["scale"]
    return core.check_supervised(a.work, "sample-check", name, scale, lambda: _sample_check_body(a))


def _sample_check_body(a):
    params = read_json(p(a.work, "params.json"))
    ds = ds_ctx(a, params, a.dataset)
    fp = p(a.work, f"forms_{a.backend}.{a.config}.{a.dataset}.json")
    form = (read_json(fp).get("T02") or {}).get("form") if os.path.exists(fp) else None
    if not form:
        print(f"no qualified T02 form for {a.backend} {a.config} {a.dataset}: run `qualify` first")
        return 1
    qrels = data.read_qrels(p(a.data_root, a.dataset, data.QRELS))
    queries = [
        (row, qid, text)
        for row, (qid, text) in enumerate(data.read_queries(p(a.data_root, a.dataset, data.QUERIES)))
        if qid in qrels
    ]
    sample = [b["qid"] for b in ds["bindings"]["T02"]]
    eng = core.tracked(make_engine(a.backend, a))
    run_dir = p(a.work, "run", "sample-check-" + a.backend)
    eng.open(store_of(a.work, a.dataset, a.backend, a.config), run_dir, True)
    try:
        run = {
            qid: tc.call_form(eng, form, {"op": "or", "terms": data.dedupe(data.tokenize(text)), "k": 100, "qid": qid})[
                "ids"
            ]
            for _, qid, text in queries
        }
    finally:
        eng.close()
        shutil.rmtree(run_dir, ignore_errors=True)
    all_ids = [q[1] for q in queries]
    out = sample_check(data.evaluate(run, {q: qrels[q] for q in sample}), data.evaluate(run, qrels), sample, all_ids)
    out.update({"backend": a.backend, "config": a.config, "dataset": a.dataset, "form": form})
    core.write_json_atomic(p(a.work, f"sample_check_{a.backend}.{a.config}.{a.dataset}.json"), out)
    print(json.dumps(out, indent=1))
    return 0


def cmd_capabilities(a):
    """The capability rows of an engine, read on a copy of its loaded NQ store. An engine whose load passed its limit has no store to open,
    so it has no capability rows: the step says so and goes on, as `qualify` does. The read runs under the load limit of 1 h at the small size (`core.check_supervised`)."""
    name = f"{a.backend}.{a.config}.{a.dataset}"
    if core.load_over_cap(a.work, name):
        print(name, "load over cap: no store to read the capabilities from")
        return 0
    return core.check_supervised(
        a.work, "capabilities", name, data.DATASETS[a.dataset]["scale"], lambda: _capabilities_body(a)
    )


def _capabilities_body(a):
    name = f"{a.backend}.{a.config}.{a.dataset}"
    if core.load_over_cap(a.work, name):  # also the smoke, which calls the body in its own child
        print(name, "load over cap: no store to read the capabilities from")
        return 0
    eng = make_engine(a.backend, a)
    core.track_resources(eng, begin_load=False)
    run_dir = p(a.work, "run", "caps-" + a.backend)
    eng.open(store_of(a.work, a.dataset, a.backend, a.config), run_dir, True)
    caps = tc.capability_rows(eng)
    eng.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    json.dump(caps, open(p(a.work, f"capabilities_{a.backend}.{a.config}.json"), "w"), indent=1)
    for k, v in caps.items():
        print(a.backend, a.config, k, v["status"], (v.get("statement") or v.get("error") or "")[:300])
    return 0


CHILD = """
import json, sys, time
sys.path[:0] = {paths!r}
import text_search_engines as te
e = te.ENGINES[{backend!r}](cpus={cpus!r}, mem_gb=1, durability={cls!r}, config="aligned", dataset="nq")
e.fresh = True
e.open(None, {run_dir!r}, True)
docs = [{{"id": "w%d" % i, "share": 0, "title": "t", "text": "w%d" % i, "marker": "w%d" % i}} for i in range({n})]
t0 = time.time()
for d in docs:
    e.commit_probe(d)
t1 = time.time()
print(json.dumps({{"t0": t0, "t1": t1}}))
e.close()
"""


# An in-process engine reads each class back in a process of its own: ArcadeDB's `txWalFlush` is an argument of the JVM (or of the native isolate), which starts once per process,
# so a second class opened in the same process keeps the setting of the first. The table and time series lanes do the same.
READBACK_CHILD = """
import json, sys
sys.path[:0] = {paths!r}
import text_search_engines as te
e = te.ENGINES[{backend!r}](cpus={cpus!r}, mem_gb=1, durability={cls!r}, config="aligned", dataset="nq")
e.fresh = True
e.open(None, {run_dir!r}, True)
ok, bad = e.settings_ok()
fields = e.durability_fields()
e.close()
print("READBACK" + json.dumps({{"ok": ok, "bad": bad, "fields": fields}}, default=str))
"""


def readback_in_child(backend, cls, run_dir, cpus):
    """(settings ok, differing settings, row fields) of a fresh store opened at `cls` in a new process. A child that fails ends the step: no read-back is never a pass."""
    code = READBACK_CHILD.format(paths=[HERE, TL, EXP], backend=backend, cls=cls, run_dir=run_dir, cpus=cpus)
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    lines = [x for x in r.stdout.splitlines() if "READBACK{" in x]
    if r.returncode or not lines:
        raise RuntimeError(f"the read-back of {backend} at {cls} failed: {r.stderr[-400:]}")
    d = json.loads(lines[-1].split("READBACK", 1)[1])
    return d["ok"], d["bad"], d["fields"]


def cmd_durability(a):
    """Per class: the setting read back from the running engine, and the durability calls per commit counted under a tracer (design 3.0). Untimed, under the load limit
    of 1 h at the small size (`core.check_supervised`): the read-back and tracer children are in the process group that is ended."""
    name = f"{a.backend}.{a.config}.{a.dataset}"
    return core.check_supervised(
        a.work, "durability", name, data.DATASETS[a.dataset]["scale"], lambda: _durability_body(a)
    )


def _durability_body(a):
    why = ENGINES[a.backend].unavailable_reason()
    if why:
        print(f"{a.backend}: skipped, {why}")
        return 0
    out, bad_any = {}, False
    classes = [bc.BOUNDED] + ([bc.STRICT] if bc.has_check_cell(data.ENGINE_DESIGN_ROW.get(a.backend)) else [])
    for cls in classes:
        run_dir = p(a.work, "run", f"dur-{a.backend}-{cls}")
        counted = None
        if ENGINES[a.backend].klass != "served":
            ok, bad, fields = readback_in_child(a.backend, cls, run_dir, a.cpus)
        else:
            eng = make_engine(a.backend, a, cls)
            core.track_resources(eng, begin_load=False)
            eng.fresh = True
            try:
                eng.open(
                    None, run_dir, True
                )  # inside the try: an open that fails after its server started (the class step) still stops it
                ok, bad = eng.settings_ok()
                fields = eng.durability_fields()
                if hasattr(eng, "server_sync_count"):  # a served engine that exposes its own counter
                    counted = eng.server_sync_count(
                        [
                            {"id": "w%d" % i, "share": 0, "title": "t", "text": "w%d" % i, "marker": "w%d" % i}
                            for i in range(a.commits)
                        ]
                    )
            finally:
                eng.close()  # a probe that raises (the statement timeout) still stops the server it started; its run directory stays as evidence
        shutil.rmtree(run_dir, ignore_errors=True)
        if counted is not None:
            pass
        elif (
            ENGINES[a.backend].klass == "served"
        ):  # its calls happen in a process the client tracer cannot see: zero there is not a count
            counted = {
                "status": "not run",
                "reason": f"{a.backend} is a served engine: its calls are counted on the server side by the durability audit (docs/durability-audit.md), not under the client tracer",
            }
        else:
            counted = bc.count_sync_calls(
                CHILD.format(
                    paths=[HERE, TL, EXP],
                    backend=a.backend,
                    cls=cls,
                    cpus=a.cpus,
                    run_dir=p(a.work, "run", f"dur-{a.backend}-{cls}-traced"),
                    n=a.commits,
                ),
                a.commits,
                p(a.work, "run", f"dur-{a.backend}-{cls}-trace"),
                cpus=a.cpus,
            )
        check = (
            bc.sync_check_for(data.ENGINE_DESIGN_ROW.get(a.backend), cls, counted["calls"], counted["commits"])
            if "calls" in counted
            else {"class": cls, **counted}
        )
        out[cls] = {"settings_ok": ok, "differs": bad, "row_fields": fields, "sync_count": counted, "sync_check": check}
        bad_any = bad_any or not ok or check["status"] == "failed"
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
        for d in ("", "-traced", "-trace"):
            shutil.rmtree(p(a.work, "run", f"dur-{a.backend}-{cls}{d}"), ignore_errors=True)
    json.dump(out, open(p(a.work, f"durability_{a.backend}.json"), "w"), indent=1, default=str)
    return 1 if bad_any else 0


def cmd_readback(a):
    """Untimed: the engine opened at each class on a loaded store, the setting asked of it compared with the setting read back from the running engine (design 3.0, 6.6).
    Works for a served engine too, which `durability` cannot count under a client-side tracer. Writes durability_readback_<engine>.json; exit 1 when a class differs."""
    name = f"{a.backend}.{a.config}.{a.dataset}"
    scale = data.DATASETS[a.dataset]["scale"]
    return core.check_supervised(a.work, "readback", name, scale, lambda: _readback_body(a))


def _readback_body(a):
    why = ENGINES[a.backend].unavailable_reason()
    if why:
        print(f"{a.backend}: skipped, {why}")
        return 0
    out, bad_any = {}, False
    for cls in bc.CLASSES:
        run_dir = p(a.work, "run", f"readback-{a.backend}-{cls}")
        eng = core.tracked(make_engine(a.backend, a, cls))
        eng.open(store_of(a.work, a.dataset, a.backend, a.config), run_dir, True)
        try:
            ok, bad = eng.settings_ok()
            fields = eng.durability_fields()
        finally:
            eng.close()
            shutil.rmtree(run_dir, ignore_errors=True)
        out[cls] = {"settings_ok": ok, "differs": bad, "row_fields": fields}
        bad_any = bad_any or not ok
        print(a.backend, cls, "settings read back", "ok" if ok else f"DIFFER {bad}", fields.get("durability_readback"))
    json.dump(out, open(p(a.work, f"durability_readback_{a.backend}.json"), "w"), indent=1, default=str)
    return 1 if bad_any else 0


def cmd_run_one(a):
    cell = json.loads(a.cell_json)
    cls, config = tc.split_workload(cell["workload"])
    key = data.BY_SCALE[cell["scale"]]
    eng = make_engine(
        cell["backend"], a, bc.class_of_cell(cell["durability_class"]), config, key
    )  # a read-only cell has no class: its engine is opened in the default
    fp = p(a.work, f"forms_{cell['backend']}.{config}.{key}.json")
    forms = read_json(fp) if os.path.exists(fp) else {}
    ds = ds_ctx(a, read_json(p(a.work, "params.json")), key)

    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)

    tc.execute(
        cell,
        eng,
        store_of(a.work, key, cell["backend"], config, cls == "T08"),
        a.run_dir,
        forms,
        ds,
        a.claim_cpus,
        emit,
        p(a.work, "runs"),
    )
    shutil.rmtree(a.run_dir, ignore_errors=True)
    return 0


def stub_form(reason):
    return {"outcome": "not run", "error": reason, "tried": []}


def study_cells(a):
    """The cells of the study with their forms; every cell of an engine whose load passed its limit carries the over-cap entry (no form: a static row)."""
    out = []
    for c, f in _study_cells(a):
        key = data.BY_SCALE[c["scale"]]
        cls, cfg = tc.split_workload(c["workload"])
        name = f"{c['backend']}.{cfg}.{key}"
        form = core.over_cap_form(a.work, name + (".vec" if cls == "T08" else ""), f)
        # `qualify` ends at a plain store that does not open, before it reaches the hybrid one
        if not form and cls == "T08" and (core.load_over_cap(a.work, name) or {}).get("step") == "qualify":
            form = core.over_cap_form(a.work, name, f)
        out.append((c, form or f))
    return out


def _study_cells(a):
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
    missing = pagecache.helper_problem(ENGINES, a.backends.split(","))
    if missing:
        print(missing)
        return 1
    work = os.path.abspath(a.work)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    root = p(work, "data")
    data.write_synthetic(root, "smoke", n_docs=a.n_docs)
    sub = argparse.Namespace(
        data_root=root,
        work=p(work, "study"),
        cpus=a.cpus,
        mem_gb=a.mem_gb,
        profile="smoke",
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
        allow_problems=True,
        datasets=",".join(DATASET_KEYS),
        configs=a.configs,
        durability=bc.DEFAULT_CLASS,
        config="aligned",
        dataset="nq",
        commits=300,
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
        counted = False
        for cfg in a.configs.split(",") if a.configs else data.CONFIGS:
            for key in DATASET_KEYS:
                sub.config, sub.dataset = cfg, key
                try:
                    sub.vectors = False
                    smoke_check.step(errors, b, "load", core.smoke_step(parser(), sub, "load", lambda: cmd_load(sub)))
                    if key == "nq":
                        sub.vectors = True
                        smoke_check.step(
                            errors,
                            b,
                            "load, hybrid store",
                            core.smoke_step(parser(), sub, "load", lambda: cmd_load(sub)),
                        )
                        sub.vectors = False
                    smoke_check.step(
                        errors,
                        f"{b} {cfg} {key}",
                        "qualify",
                        core.smoke_step(parser(), sub, "qualify", lambda: cmd_qualify(sub)),
                    )
                    if key == "nq":
                        smoke_check.step(
                            errors,
                            f"{b} {cfg}",
                            "capabilities",
                            core.smoke_step(
                                parser(),
                                sub,
                                "capabilities",
                                lambda: core.run_in_child(lambda: _capabilities_body(sub)),
                            ),
                        )  # in a child: an embedded engine's Java VM must not start in this process, which forks the next load (#862)
                        if not counted:  # the class does not depend on the configuration: one count per engine
                            smoke_check.step(
                                errors,
                                b,
                                "durability",
                                core.smoke_step(parser(), sub, "durability", lambda: _durability_body(sub)),
                            )
                            counted = True
                except Exception as e:
                    smoke_check.note(errors, f"{b} {cfg} {key}: {type(e).__name__}: {str(e)[:300]}")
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
        sp.add_argument(
            "--data-root", required=True, help="a data root: one folder per dataset (BEIR layout) and inputs.json"
        )
        sp.add_argument(
            "--work", required=True, help="the study folder: stores, forms, params, rows, schedule, verdicts"
        )
        sp.add_argument("--cpus", default="0-5")
        sp.add_argument("--mem-gb", type=int, default=24)
        sp.add_argument("--profile", default="small", choices=sorted(data.PROFILES))
        if study:
            sp.add_argument("--backends", default=",".join(BACKENDS))
            sp.add_argument(
                "--datasets", default=",".join(DATASET_KEYS), help="comma list of dataset keys (nq, hotpotqa, cohere)"
            )
            sp.add_argument(
                "--configs", default="", help="comma list of configurations (aligned, vendor); default both"
            )
            sp.add_argument("--only", default="", help="comma list of classes to keep (smoke)")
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

    def target(sp):
        sp.add_argument("--backend", required=True, choices=list(te.ENGINES))
        sp.add_argument("--config", default="aligned", choices=data.CONFIGS)
        sp.add_argument("--dataset", default="nq", choices=sorted(data.DATASETS))

    s = sub.add_parser("make-inputs")
    s.add_argument("--data-root", required=True)
    s.add_argument("--synthetic", action="store_true")
    s.add_argument("--zip", action="append", help="KEY=PATH of a BEIR zip that is already on disk")
    s.add_argument("--adopt", action="append", help="KEY of a dataset folder that is already unpacked in the data root")
    s.add_argument("--profile", default="small", choices=sorted(data.PROFILES))
    s.add_argument("--seed", type=int, default=data.SEED)
    s.add_argument("--n-docs", type=int, default=200)
    s.set_defaults(f=cmd_make_inputs)
    s = sub.add_parser("check-data")
    common(s)
    s.set_defaults(f=cmd_check_data)
    s = sub.add_parser("prepare")
    common(s)
    s.set_defaults(f=cmd_prepare)
    s = sub.add_parser("load")
    common(s)
    target(s)
    s.add_argument(
        "--durability",
        default=bc.DEFAULT_CLASS,
        choices=bc.CLASSES,
        help="the class the engine is configured in; the bulk path takes none, the setting is read back onto the row",
    )
    s.add_argument(
        "--vectors",
        action="store_true",
        help="build the hybrid store (T08): the text side again with the vectors and their index, into `<backend>.<config>.vec`; the plain load builds no vectors",
    )
    s.set_defaults(f=cmd_load)
    s = sub.add_parser("qualify")
    common(s)
    target(s)
    s.set_defaults(f=cmd_qualify)
    s = sub.add_parser(
        "sample-check",
        help="untimed, once on one fast engine: scores of the T02 sample against those of every judged question",
    )
    common(s)
    target(s)
    s.set_defaults(f=cmd_sample_check)
    s = sub.add_parser("t02-apart", help="time the T02 top k and the count of all matches apart, on a loaded store")
    common(s)
    target(s)
    s.add_argument("--questions", type=int, default=5)
    s.set_defaults(f=cmd_t02_apart)
    s = sub.add_parser("capabilities")
    common(s)
    target(s)
    s.set_defaults(f=cmd_capabilities)
    s = sub.add_parser("durability")
    common(s)
    target(s)
    s.add_argument("--commits", type=int, default=300)
    s.set_defaults(f=cmd_durability)
    s = sub.add_parser("readback")
    common(s)
    target(s)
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
    s.add_argument("--configs", default="")
    s.add_argument("--cpus", default="0-5")
    s.add_argument("--budget-gb", type=float, default=None)
    s.add_argument("--margin-mb", type=int, default=None)
    s.add_argument("--mem-gb", type=int, default=2)
    s.add_argument("--n-docs", type=int, default=200)
    s.add_argument("--only", default="", help="comma list of classes to keep")
    s.add_argument("--parallel", action="store_true")
    s.set_defaults(f=cmd_smoke)
    return ap


def main(argv=None):
    setup()
    a = parser().parse_args(argv)
    return core.run_step(a, argv)


if __name__ == "__main__":
    sys.exit(main())
