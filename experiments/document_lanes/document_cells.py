"""The cells of the document lanes (design 3.3 and 3.4, queries D01 to D21) as data, and the executor of one run.

A cell is (backend, lane, scale, workload, durability class), the key format of the table lanes (`table_core.cell_id`). Reads have no durability class (`-`),
writes run in the one class, `bounded`, and D02 also runs once at `strict` (the check cell, small size only). The logical definitions below are the design page's own words; a definition the page leaves open is marked
`question` and listed in the pull request, not decided here.
"""

import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import document_data as data  # noqa: E402
import table_cells as tcells  # noqa: E402
import table_core as core  # noqa: E402
import table_engines as tengines  # noqa: E402
import client_runner  # noqa: E402
import hostjob  # noqa: E402
import humemdb_engine  # noqa: E402
import memory_peak  # noqa: E402

HARNESS = "document_lanes/1"
LANE_OLTP, LANE_OLAP = "document_oltp", "document_olap"

# id, lane, kind, name, logical definition (design page), how the answer is compared, evidence, question (None when the page is complete)
CELLS = [
    (
        "D01",
        LANE_OLTP,
        "read",
        "read by key",
        "the whole work with `id` K",
        "one document, or empty",
        "code, designed",
        None,
    ),
    (
        "D02",
        LANE_OLTP,
        "write",
        "insert one",
        "insert one new work, taken from outside the loaded subset",
        "state: read back by D01 equals the input",
        "code, designed",
        "the source of the new works is the next ranks of the seeded pool beyond the loaded size (the page says 'a proposal')",
    ),
    (
        "D03",
        LANE_OLTP,
        "write",
        "insert batch",
        "insert 1,000 new works in one call or one transaction",
        "state: count of the ids and a checksum of their ids",
        "code",
        None,
    ),
    (
        "D04a",
        LANE_OLTP,
        "write",
        "partial update, top-level and nested",
        "for key K set `open_access.oa_status` and `cited_by_count`, siblings unchanged",
        "state: the whole document read back",
        "code",
        "the page has one cell D04 with two parameter sets; here each set is a cell, so each has its own verdict",
    ),
    (
        "D04b",
        LANE_OLTP,
        "write",
        "partial update, element of an array",
        "for key K set `authorships[i].is_corresponding` for one element",
        "state: the whole document read back",
        "designed",
        "which element i (here the first) and the new value (here the flipped one) are not defined",
    ),
    (
        "D05",
        LANE_OLTP,
        "write",
        "array append and increment",
        "for key K append one element to `keywords` and add 1 to `cited_by_count` in one update",
        "state: the whole document read back",
        "survey",
        "the shape of the appended element is not defined (here an object like the existing keywords)",
    ),
    (
        "D06",
        LANE_OLTP,
        "write",
        "upsert by key",
        "for a key that exists in half the cases, set `cited_by_count` and `type`, creating the work if absent",
        "state: the whole document; listed fields set, others kept",
        "code",
        "what 'creating the work' creates (here: `id`, `cited_by_count` and `type` only) and where the absent keys come from (here: works of the insert set)",
    ),
    (
        "D07a",
        LANE_OLTP,
        "write",
        "delete by filter",
        "delete the works matching a predicate on `publication_year`, `type` and `cited_by_count` chosen to match 10 to 30 works",
        "matched count, then state: none of the matched works remain, others unchanged",
        "code",
        "the predicate form (here: year equal, type equal, `cited_by_count` at least C) and the target count at small sizes with few combinations",
    ),
    (
        "D07b",
        LANE_OLTP,
        "write",
        "delete by key",
        "second parameter set of D07: delete by key",
        "state: the work is gone, others unchanged",
        "code",
        "see D04a: a cell per parameter set",
    ),
    (
        "D20",
        LANE_OLTP,
        "write",
        "update by filter",
        "set `open_access.oa_status` on every work matching a predicate of the form of D07a, siblings unchanged",
        "matched count, then state: every matched work read back",
        "code",
        None,
    ),
    (
        "D21",
        LANE_OLTP,
        "write",
        "replace by key",
        "replace the whole work of key K by a new version, creating it if absent; fields that the new version lacks are gone",
        "state: the whole document read back",
        "code",
        None,
    ),
    (
        "D08",
        LANE_OLAP,
        "read",
        "equality filter, ranked",
        "works with `type` T and `publication_year` Y, by `cited_by_count` descending then id, first 20",
        "ordered list of ids",
        "code",
        None,
    ),
    (
        "D09",
        LANE_OLAP,
        "read",
        "numeric range",
        "works with `cited_by_count` from LO (included) to HI (excluded), by id, first 100",
        "ordered list of ids",
        "code",
        "how LO and HI are drawn (here: a window of 2 percent of the works by rank of `cited_by_count`)",
    ),
    (
        "D10",
        LANE_OLAP,
        "read",
        "nested filter, nested projection",
        "works with `open_access.oa_status` S and `publication_year` at least Y, by id, first 100; return `id`, `oa_status` and `cited_by_count`",
        "ordered list of three-field objects",
        "designed",
        None,
    ),
    (
        "D11",
        LANE_OLAP,
        "read",
        "array membership",
        "works whose `topics` contain the identifier T, by id, first 100",
        "ordered list of ids",
        "designed",
        "`topics` or `concepts` is fixed at freeze (here `topics`)",
    ),
    (
        "D12",
        LANE_OLAP,
        "read",
        "group and aggregate",
        "per `type`: count, `sum(cited_by_count)`, `avg(cited_by_count)`, by `type`",
        "ordered rows; count and sum exact, average within 1e-9 relative",
        "survey, designed",
        None,
    ),
    (
        "D13",
        LANE_OLAP,
        "read",
        "prefix or regex filter",
        "works whose DOI (inside `ids`) starts with a given prefix, anchored, by id, first 100",
        "ordered list of ids",
        "survey",
        "the prefix (here: `https://doi.org/10.NNNN/`, a registrant of the loaded works)",
    ),
    (
        "D14",
        LANE_OLAP,
        "read",
        "unnest and group",
        "per element of `topics`, grouped by the topic id: count of works and `sum(cited_by_count)`, by count descending then id, first 20",
        "ordered rows",
        "designed",
        None,
    ),
    (
        "D15",
        LANE_OLAP,
        "read",
        "several conditions on one array element",
        "works where one element of `authorships` has `is_corresponding` true and country C in `countries`, by id, first 100",
        "ordered list of ids",
        "code",
        None,
    ),
    (
        "D16",
        LANE_OLAP,
        "read",
        "join through references",
        "the distinct works of the loaded set that are in `referenced_works` of a work of year Y, grouped by their `type`: count, by count descending then type",
        "ordered rows",
        "designed",
        None,
    ),
    (
        "D17",
        LANE_OLAP,
        "read",
        "count distinct per group",
        "per `type`, the number of distinct `primary_location.source.id` (works without a source are left out), by number descending then type",
        "ordered rows",
        "designed",
        None,
    ),
    (
        "D18",
        LANE_OLAP,
        "read",
        "group by a date bucket",
        "works with `publication_date` from LO (included) to HI (excluded), per month and `type`: count, by month, count descending, type",
        "ordered rows",
        "designed",
        None,
    ),
    (
        "D19",
        LANE_OLAP,
        "read",
        "count by filter",
        "the number of works with `open_access.oa_status` S and `publication_year` at least Y",
        "one integer",
        "code",
        None,
    ),
]
BY_ID = {
    c[0]: dict(zip(("id", "lane", "kind", "name", "logical", "compare", "evidence", "question"), c)) for c in CELLS
}
OLTP_READ = ["D01"]
OLTP_WRITE = ["D02", "D03", "D04a", "D04b", "D05", "D06", "D07a", "D07b", "D20", "D21"]
OLAP = ["D08", "D09", "D10", "D11", "D12", "D13", "D14", "D15", "D16", "D17", "D18", "D19"]
WRITES = set(OLTP_WRITE)

# Capabilities (design 3.3 and 3.4): reported as works or cannot with the statement, never timed.
CAPABILITIES = ["replace_document", "txn_rollback", "nested_distinct", "join_like", "time_to_live", "text_search"]

ARGS = {
    "D01": lambda o: (o,),
    "D02": lambda o: (o,),
    "D03": lambda o: (o,),
    "D08": lambda o: (o["type"], o["year"]),
    "D09": lambda o: (o["lo"], o["hi"]),
    "D10": lambda o: (o["status"], o["year"]),
    "D11": lambda o: (o["topic"],),
    "D12": lambda o: (),
    "D13": lambda o: (o["prefix"],),
    "D14": lambda o: (),
    "D15": lambda o: (o["country"],),
    "D16": lambda o: (o["year"],),
    "D17": lambda o: (),
    "D18": lambda o: (o["lo"], o["hi"]),
    "D19": lambda o: (o["status"], o["year"]),
    "D04a": lambda o: (o["key"], o["status"], o["cited_by_count"]),
    "D04b": lambda o: (o["key"], o["i"], o["value"]),
    "D05": lambda o: (o["key"], o["keyword"]),
    "D06": lambda o: (o["key"], o["cited_by_count"], o["type"]),
    "D07a": lambda o: (o["year"], o["type"], o["cbc_min"]),
    "D20": lambda o: (o["year"], o["type"], o["cbc_min"], o["status"]),
    "D21": lambda o: (o["key"], o["doc"]),
    "D07b": lambda o: (o["key"],),
}


# The smallest write operation of the lane family also runs once at `strict`, beside its `bounded` twin (design 3.0, the check cell).
CHECK_WORKLOAD = "D02"


def has_check_cell(backend, scale):
    """The check cell is small size only, for an engine class of this lane that has a relaxed setting to compare with. The class is asked here, not in the table
    lanes' registry: an engine that is not a table-lane engine (ArangoDB) has no class there. A stub has no check cell."""
    import document_engines as de

    cls = de.ENGINES.get(backend)
    return (
        cls.has_check_cell() and not scale.endswith("_large")
        if cls is not None
        else tcells.has_check_cell(backend, scale)
    )


# The cells that also run with several clients (`client_runner.CLIENT_COUNTS`, mmdbbench#898, #1065): every read, analytical ones included, and change by key
# (the partial update of top-level and nested fields).
CLIENT_WORKLOADS = ("D01", *OLAP, "D04a")


def cell_list(backends, scale):
    """Every cell for the given engines: reads have no class (`-`), writes run at `bounded`, and D02 also at `strict` for an engine that has a relaxed setting
    to compare with (an engine that is stricter than the class, or a stub, has only the one cell)."""
    out = []
    for b in backends:
        for w in OLTP_READ + OLAP:
            one = {"backend": b, "lane": BY_ID[w]["lane"], "scale": scale, "workload": w, "durability_class": "-"}
            if (
                w in OLAP
            ):  # the cold time and the latency of one query after another; the counts below give the throughput
                out.append(one)
            if w in CLIENT_WORKLOADS:
                out += [{**one, "workload": client_runner.with_clients(w, n)} for n in client_runner.CLIENT_COUNTS]
        for w in OLTP_WRITE:
            one = {
                "backend": b,
                "lane": LANE_OLTP,
                "scale": scale,
                "workload": w,
                "durability_class": tengines.CLASS_BOUNDED,
            }
            if w in CLIENT_WORKLOADS:
                out += [{**one, "workload": client_runner.with_clients(w, n)} for n in client_runner.CLIENT_COUNTS]
            else:
                out.append(one)
            if w == CHECK_WORKLOAD and has_check_cell(b, scale):
                out.append(
                    {
                        "backend": b,
                        "lane": LANE_OLTP,
                        "scale": scale,
                        "workload": w,
                        "durability_class": tengines.CLASS_STRICT,
                    }
                )
    return out


def is_write(cell):
    return client_runner.split(cell["workload"])[0] in WRITES


def forms_of(eng, wl):
    return eng.FORMS.get(wl, [wl.lower()])


def prepared(eng, wl, op):
    """The arguments of one operation as the engine's form takes them (`DocBase.prepare`): the conversion of the inputs, done before the clock (humemai/mmdbbench#880)."""
    args = ARGS[wl](op)
    return tuple(eng.prepare(wl, args)) if hasattr(eng, "prepare") else tuple(args)


def invoke(eng, form, args):
    """The timed part: the form on prepared arguments."""
    return getattr(eng, form)(*args)


def answer_of(eng, wl, r):
    """The engine's reply as the lane compares it (`DocBase.normalize`), taken after the clock has stopped."""
    return eng.normalize(wl, r) if hasattr(eng, "normalize") else r


def call(eng, form, wl, op):
    """Prepare, call and normalise in one step, for the untimed paths (qualify, the capability probes)."""
    return answer_of(eng, wl, invoke(eng, form, prepared(eng, wl, op)))


def read(eng, key):
    """One work for the untimed checks."""
    return eng.read(key) if hasattr(eng, "read") else eng.d01(key)


def insert_docs(files, n):
    out = []
    for _, d, _ in data.iter_docs(files):
        out.append(d)
        if len(out) >= n:
            break
    if len(out) < n:
        raise SystemExit(f"the insert set holds {len(out)} works, {n} are needed")
    return out


# ---------------------------------------------------------------- what one run does


def ops_of(wl, params, profile, insert_files):
    """(warm ops, timed ops) of an OLTP cell. Keys are disjoint inside a cell, warm first."""
    p, n = data.PROFILES[profile], data.sizes(profile)
    if wl == "D01":
        ops, k = params["D01"]["keys"], p["ops"]
    elif wl == "D02":
        ops, k = insert_docs(insert_files, n["keys"]), p["ops"]
    elif wl == "D03":
        docs = insert_docs(insert_files, n["inserts"])
        b = p["batch"]
        ops, k = [docs[i * b : (i + 1) * b] for i in range(p["batches"] + data.warm_of(p["batches"]))], p["batches"]
    elif wl == "D07a":
        ops, k = params["D07a"], p["d07a_ops"]
    elif wl == "D20":
        ops, k = params["D20"]["ops"], p["d07a_ops"]
    else:
        ops, k = params[wl]["ops"], p["ops"]
    w = data.warm_of(k)
    return ops[:w], ops[w : w + k]


def check_state(eng, wl, params, golden, ops, before, counts):
    """(ok, note) from reads taken after the clock stopped (design 3.3: the answer of a write is the state). `counts` are the matched counts of D07a and D20."""
    if wl == "D02":
        miss = [d["id"] for d in ops if not data.equal(read(eng, d["id"]), d)]
        return not miss, f"{len(miss)} works read back differ" if miss else ""
    if wl == "D03":
        ids = [d["id"] for batch in ops for d in batch]
        have = eng.present_ids(ids)
        ok = len(have) == len(ids) and data.ids_checksum(have) == data.ids_checksum(ids)
        return ok, "" if ok else f"{len(have)} of {len(ids)} ids present"
    if wl == "D07a":
        want = [len(params["expected_d07a"][j]) for j in range(len(ops))]
        got = [int(c) for c in counts]
        left = eng.present_ids([i for j in range(len(ops)) for i in params["expected_d07a"][j]])
        ok = got == want and not left and eng.count() == before - sum(want)
        return ok, "" if ok else f"matched {got} expected {want}, {len(left)} matched works remain"
    if wl == "D20":
        want = params["expected_d20"][: len(ops)]
        got = [int(c) for c in counts]
        bad = [
            i
            for op, ids in zip(ops, want)
            for i in ids
            if not data.equal(read(eng, i), data.apply_op("D20", op, golden[i]))
        ]
        ok = got == [len(x) for x in want] and not bad and eng.count() == before
        return ok, "" if ok else f"matched {got} expected {[len(x) for x in want]}, {len(bad)} works differ"
    bad = []
    for op in ops:
        if wl == "D21":
            want = op["doc"]
        elif wl == "D06":
            base = golden.get(op["key"]) if op["exists"] else None
            want = data.apply_op("D06", op, base) if base is not None else data.new_work_for_d06(op)
        else:
            want = data.apply_op(wl, op, golden[op["key"]])
        if not data.equal(read(eng, op["key"]), want):
            bad.append(op["key"])
    n_after = eng.count()
    ok = (
        not bad
        and (wl != "D07b" or n_after == before - len(ops))
        and (wl not in ("D06", "D21") or n_after == before + sum(1 for o in ops if not o["exists"]))
    )
    return ok, "" if ok else f"{len(bad)} works differ from the oracle; count {n_after} (before {before})"


def loaded_count(store):
    """The number of works the load stored, from its record (`load.json` of the store), or None when the store has no record (a test stand-in)."""
    try:
        with open(os.path.join(store, "load.json")) as fh:
            return int(json.load(fh)["rows"]["works"])
    except (OSError, KeyError, ValueError, TypeError):
        return None


def run_oltp(eng, cell, form, params, golden, insert_files, profile, row, loaded=None):
    wl, clients = client_runner.split(cell["workload"])
    warm, timed = ops_of(wl, params, profile, insert_files)
    # The count before the first operation is the load's own record, for every engine alike: asking the engine would warm a PostgreSQL, SQLite or SurrealDB store (a scan) and not a
    # MongoDB or ArangoDB one (metadata) before the first read (humemai/mmdbbench#880). Only D06, D07a, D07b, D20 and D21 use it. The engine is asked only when the store has no load record.
    before = (loaded if loaded is not None else eng.count()) if wl in ("D06", "D07a", "D07b", "D20", "D21") else None
    # The inputs of every operation are converted before the clock; the timed part is the form's call, and the answers are normalised after it.
    warm_args = [prepared(eng, wl, x) for x in warm]
    timed_args = [prepared(eng, wl, x) for x in timed]
    if client_runner.counted(cell["workload"]):
        return run_oltp_clients(eng, wl, form, params, golden, warm, timed, warm_args, timed_args, row, clients)
    lat, got_all = [], []
    for a in warm_args:
        with tcells.capped_op():
            got_all.append(invoke(eng, form, a))
    memory_peak.window_mark("start")
    t_all = time.perf_counter()
    for a in timed_args:
        with tcells.capped_op() as t:
            r = invoke(eng, form, a)
        lat.append(t.seconds * 1000)
        got_all.append(r)
    wall = time.perf_counter() - t_all
    memory_peak.window_mark("end", len(timed))
    got_all = [answer_of(eng, wl, r) for r in got_all]
    if wl == "D01":
        ops = warm + timed
        bad = [k for k, r in zip(ops, got_all) if not data.equal(r, golden[k])]
        ok, note = not bad, (f"{len(bad)} of {len(ops)} works differ from the loaded record" if bad else "")
    else:
        ok, note = check_state(eng, wl, params, golden, warm + timed, before, got_all)
    row.update(
        {
            "ops": len(timed),
            "warm_ops": len(warm),
            "median_ms": statistics.median(lat),
            **client_runner.tail_fields(lat),
            "total_s": wall,
            "ops_per_s": len(timed) / wall if wall > 0 else None,
            "answer_ok": bool(ok),
            "answer_note": note,
            "metrics": {"median_ms": statistics.median(lat), "ops_per_s": len(timed) / wall if wall > 0 else None},
        }
    )
    if wl == "D03":
        row["docs_per_s"] = len(timed) * data.PROFILES[profile]["batch"] / wall if wall > 0 else None
    return row


def run_oltp_clients(eng, wl, form, params, golden, warm, timed, warm_args, timed_args, row, clients):
    """D01 or D04a with its number of clients at the same time: the same operations, dealt to the clients, each going round its own part for the run time."""
    writes = wl in WRITES
    mode, opener = client_runner.form_opener(eng, "document_engines", form, wl, writes)
    row.update(clients=clients, client_mode=mode)
    if writes:
        # a client goes round its keys many times, and an update that sets the values a work already has is a no-op in several engines (MongoDB and
        # Elasticsearch say so): each round takes the other of two versions, the second with the count one higher
        others = [dict(op, cited_by_count=op["cited_by_count"] + 1) for op in timed]
        entries = [(a, prepared(eng, wl, b)) for a, b in zip(timed_args, others)]
        many = client_runner.run(
            opener, [(a,) for a in warm_args], entries, mode, cap=True, clients=clients, variants=True
        )
        # the keys are disjoint, so each key's last write is known: the state is that one, or an update was lost
        last = [b if n % 2 == 0 else a for a, b, n in zip(timed, others, many["runs"])]
        ok, note = check_state(eng, wl, params, golden, warm + last, None, [])
    else:
        many = client_runner.run(opener, warm_args, timed_args, mode, cap=True, clients=clients, reads=True)
        got = [(warm[i], r) for i, r in many["warm_answers"]] + [(timed[i], r) for i, r in many["answers"]]
        bad = [k for k, r in got if not data.equal(r, golden[k])]
        ok, note = not bad, (f"{len(bad)} answers differ from the loaded record" if bad else "")
    row.update(
        {"warm_ops": many["warm_ops"], **client_runner.row_fields(many, mode, eng.klass == "in-process", ok, note)}
    )
    return row


def run_olap_clients(eng, wl, clients, form, params, row, on_cap):
    """An analytical query with several clients at the same time, every distinct answer checked after the clock."""
    exp = params["expected"][wl]
    args = [prepared(eng, wl, b) for b in params[wl]]
    mode, opener = client_runner.form_opener(eng, "document_engines", form, wl, False)
    row.update(clients=clients, client_mode=mode)
    try:
        many = client_runner.run_reads(opener, args, mode, clients)
    except tcells.OpOverCap:
        on_cap(time.perf_counter())  # the lane's own over-cap row
        raise
    bad = [i for i, r in many["warm_answers"] + many["answers"] if not data.equal(answer_of(eng, wl, r), exp[i])]
    note = f"{len(bad)} answers differ from the expected result" if bad else ""
    row.update({"bindings": len(exp), **client_runner.row_fields(many, mode, eng.klass == "in-process", not bad, note)})
    return row


def run_olap(eng, cell, form, params, row, on_cap, cap_s=core.CAP_S, w=core.W_TIMED):
    wl, clients = client_runner.split(cell["workload"])
    if client_runner.counted(cell["workload"]):
        return run_olap_clients(eng, wl, clients, form, params, row, on_cap)
    binds, exp = params[wl], params["expected"][wl]
    args = [prepared(eng, wl, b) for b in binds]  # converted before the clock

    def one(a):
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            memory_peak.call_mark("start")
            t0 = time.perf_counter()
            r = invoke(eng, form, a)
            dt = time.perf_counter() - t0
            memory_peak.call_mark("end")
            return r, dt

    cold, ok_cold = [], True
    for a, e in zip(args, exp):
        r, dt = one(a)
        cold.append(dt)
        ok_cold &= data.equal(answer_of(eng, wl, r), e)  # normalised after the clock
    memory_peak.count_calls()  # the cold pass is over: the timed executions are the CPU figure
    humemdb_engine.watch(eng)
    reps = 1 if max(cold) > core.COLD_REDUCE_S else w
    times, ok_last = [], True
    for _ in range(reps):
        res = []
        for a in args:
            r, dt = one(a)
            times.append(dt * 1000)
            res.append(r)
        ok_last &= all(
            data.equal(answer_of(eng, wl, r), e) for r, e in zip(res, exp)
        )  # every timed repetition, normalised after the clock (#878)
    humemdb_engine.stop(eng, row)
    row.update(
        {
            "iters": len(times),
            "bindings": len(binds),
            "w_reduced": reps != w,
            "cold_ms": statistics.median(cold) * 1000,
            "answer_ok": bool(ok_last and ok_cold),  # the cold answer and every timed repetition (#878)
            "answer_cold_ok": bool(ok_cold),
            "metrics": {"median_ms": statistics.median(times)},
            "median_ms": statistics.median(times),
            **client_runner.tail_fields(times),
            "min_ms": min(times),
            "max_ms": max(times),
        }
    )
    return row


def execute(cell, eng, store, run_dir, forms, params, golden, insert_files, profile, claim_cpus, emit):
    """Run one cell once; `emit(row, hard)` receives the finished row (also from the watchdog with an over-cap row)."""
    emit = hostjob.emit_with_cell_fields(emit, None)  # the cell's cores and CPU quota on every row (mmdbbench#754)
    wl = client_runner.split(cell["workload"])[0]

    def body(row, on_cap):
        row["exec_t0"] = time.time()
        f = forms.get(wl, {})
        row["scan"] = wl in eng.SCAN_CELLS
        if not f.get("form"):
            row.update(
                {
                    "outcome": f.get("outcome", "not run"),
                    "error": f.get("error", "no form was qualified"),
                    "tried": f.get("tried"),
                    "metrics": {},
                }
            )
            return
        row.update({"form": f["form"], "form_outcome": f["outcome"]})
        note = getattr(eng, "FORM_NOTES", {}).get(wl)
        if note:
            row["form_note"] = (
                note  # what the form is where the registration says something else (MongoDB D03 is not one transaction)
            )
        if cell["lane"] == LANE_OLAP:
            run_olap(eng, cell, f["form"], params, row, on_cap)
        else:
            run_oltp(eng, cell, f["form"], params, golden, insert_files, profile, row, loaded_count(store))
        row["outcome"] = f["outcome"] if row["answer_ok"] else "wrong"

    return tcells.run_limited(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, harness=HARNESS)


# ---------------------------------------------------------------- qualify: pick the form of each cell, untimed

# D20 goes first among the writes: its works must still be loaded as drawn, and the cells share one copy (D07a deletes, and the 6-work pool reuses D07a's predicates).
QUALIFY_ORDER = OLTP_READ + OLAP + sorted(OLTP_WRITE, key=lambda w: w != "D20")


def qualify_cell(eng, wl, params, golden, insert_files, profile, classify):
    """Try the engine's forms of one workload in order on ops outside the timed set; the first with a right answer wins.
    Returns the forms entry: {"form", "outcome"} or {"outcome", "error", "tried"}. `classify(exc)` names an error (`cannot express` or `error`)."""
    tried, kinds, last = [], set(), None
    for k, form in enumerate(forms_of(eng, wl)):
        try:
            core.arm_query(wl, form, eng, tried)  # the cap of one query, seen from outside the process (#846)
            if not hasattr(eng, form):
                raise NotImplementedError(f"the engine class has no form {form}")
            if wl in OLAP:
                r = call(eng, form, wl, params[wl][0])
                ok, note = data.equal(r, params["expected"][wl][0]), ""
            elif wl == "D01":
                key = params["D01"]["keys"][0]
                ok, note = data.equal(call(eng, form, wl, key), golden[key]), ""
            elif wl == "D07a":
                pred = params["D07a"][k] if k < len(params["D07a"]) else params["D07a"][-1]
                n = int(call(eng, form, wl, pred))
                want = params["expected_d07a"][min(k, len(params["D07a"]) - 1)]
                # The copy also holds the works that D02 and D03 inserted before, and any of them can match the predicate: the answer is the oracle's works
                # plus at most those, and none of the oracle's works remains. The timed cell's check is exact (check_state).
                extra = sum(
                    1
                    for d in insert_docs(insert_files, data.sizes(profile)["insert_set"])
                    if d.get("type") == pred["type"]
                    and d.get("publication_year") == pred["year"]
                    and d.get("cited_by_count") is not None
                    and d["cited_by_count"] >= pred["cbc_min"]
                )
                ok, note = len(want) <= n <= len(want) + extra and not eng.present_ids(want), f"matched {n}"
            elif wl == "D20":
                pool = params["D20"]["ops"]
                j = min(k, len(pool) - 1)
                op, ids = pool[j], params["expected_d20"][j]
                pre = {i: read(eng, i) for i in ids}  # earlier cells on this copy may have written or deleted some
                n = int(call(eng, form, wl, op))
                left = [  # an earlier cell may have changed a work so that the filter no longer matches it
                    i
                    for i in ids
                    if pre[i] is not None
                    and pre[i].get("type") == op["type"]
                    and pre[i].get("publication_year") == op["year"]
                    and (pre[i].get("cited_by_count") or 0) >= op["cbc_min"]
                ]
                ok = (
                    bool(left)
                    and n >= len(left)
                    and all(data.equal(read(eng, i), data.apply_op("D20", op, pre[i])) for i in left)
                )
                note = f"matched {n}, {len(left)} read back"
            else:
                warm, timed = ops_of(wl, params, profile, insert_files)
                pool = warm + timed
                # An op a timed run also does, on the qualify copy: D02 takes the first insert work, every other write cell an op from the end of its
                # list. Cells share this copy, so the base of an update is the work as the engine holds it now (it can have been written by an
                # earlier cell), not the loaded record.
                op = pool[k] if wl == "D02" else pool[-1 - k]
                if wl == "D21":  # qualify on a key that exists: the replacement is the point of the cell
                    op = [o for o in pool if o["exists"]][-1 - k]
                pre = read(eng, op["key"]) if "key" in op else None
                call(eng, form, wl, op)
                if wl == "D02":
                    ok, note = data.equal(read(eng, op["id"]), op), ""
                elif wl == "D03":
                    ids = [d["id"] for d in op]
                    ok, note = len(eng.present_ids(ids)) == len(ids), ""
                else:
                    want = (
                        op["doc"]
                        if wl == "D21"
                        else data.new_work_for_d06(op)
                        if wl == "D06" and not op["exists"]
                        else data.apply_op(wl, op, pre)
                        if pre is not None
                        else None
                    )
                    ok, note = data.equal(read(eng, op["key"]), want), ""
            tried.append({"form": form, "status": "ok" if ok else "wrong", "note": note})
            if ok:
                return {"form": form, "outcome": "answered" if k == 0 else "rewrite", "tried": tried}
            kinds.add("wrong")
        except NotImplementedError as e:
            tried.append({"form": form, "status": "error", "error": f"{type(e).__name__}: {e}"[:400]})
            kinds.add("syntax")
            last = str(e)[:400]
        except Exception as e:
            err = f"{type(e).__name__}: {e}"[:500]
            status = core.stopped_outcome(fallback="error")
            tried.append({"form": form, "status": status, "error": err})
            if status == "out of memory":  # its server is gone, or a process of its own was killed: the query ends here
                return {"outcome": status, "error": err, "tried": tried}
            kinds.add(classify(e))
            last = err
        finally:
            core.disarm_query()
    outcome = "wrong" if "wrong" in kinds else ("cannot express" if kinds == {"syntax"} else "error")
    return {"outcome": outcome, "error": last, "tried": tried}


def capability_rows(eng, sample_doc):
    """One entry per capability: status works, cannot or error with the statement tried, from running it (never timed)."""
    out = {}
    for cap in CAPABILITIES:
        fn = getattr(eng, "cap_" + cap, None)
        if fn is None:
            out[cap] = {"status": "not run", "error": "no probe in this harness"}
            continue
        try:
            note = fn(sample_doc)
            out[cap] = {"status": "works", "statement": note}
        except NotImplementedError as e:
            out[cap] = {"status": "cannot", "error": str(e)[:400]}
        except Exception as e:
            out[cap] = {
                "status": "error" if not eng.is_syntax_error(e) else "cannot",
                "error": f"{type(e).__name__}: {e}"[:400],
            }
    return out
