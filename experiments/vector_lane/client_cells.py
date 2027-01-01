"""The vector search with several clients at the same time (humemai/mmdbbench#1065, PREREG-vector-lane.md amendment of 2027-01-01): the timed queries are dealt to
the clients in turn, each client warms up on its share and goes round it for the run time (`client_runner`), and the recall of every client's answers is read
after the clock."""

import statistics

import client_runner  # noqa: E402  (`cell` puts experiments/ on the path)

from . import engines, limits, scoped, scoring


class Session:
    """One client: `op((query, condition))` is one search, with the condition of a search within a scope set first."""

    def __init__(self, engine):
        self.engine = engine

    def op(self, x):
        query, cond = x
        if cond is not None:
            self.engine.cond = cond
        return self.engine.search(query, scoring.K)

    def close(self):
        self.engine.client_close()


def thread_client(engine):
    return Session(engine.client_thread_copy())


def process_client(arm, scope, cfg, state):
    cls = scoped.engine_class(arm, scope) if scope else engines.ENGINES[arm]
    eng = cls(cfg)
    eng.__dict__.update(state)
    eng.client_connect()
    return Session(eng)


def opener(engine):
    if engine.client_mode == "threads":
        return (thread_client, {"engine": engine})
    state = client_runner.picklable_state(engine)
    for k in ("server", "cfg"):
        state.pop(k, None)
    return (
        process_client,
        {"arm": engine.arm, "scope": getattr(engine, "scope", None), "cfg": engine.cfg, "state": state},
    )


def measure(row, engine, clients, queries, conds, score):
    """Time the search with `clients` clients and put the figures on the row. `conds` are the conditions of a search within a scope (None: none).
    `score(i, ids)` is (recall, short, rows outside the scope) of one answer to query `i`. The recall of the row is that of the worst client, so the recall floor
    of a speed (`verdict.RECALL_FLOOR`) holds for every client."""
    from table_cells import OpOverCap

    items = [(q, None if conds is None else conds[i]) for i, q in enumerate(queries)]
    if len(items) < clients:
        raise ValueError(f"{len(items)} queries for {clients} clients")
    client_runner.announce(row, clients, engine.client_mode)
    try:
        many = client_runner.run(
            opener(engine), items, items, engine.client_mode, cap=True, clients=clients, reads=True
        )
    except OpOverCap as e:
        raise limits.OverCap(str(e)) from e
    timed = {}
    for i, ids in many["answers"]:  # each distinct answer of each query that ran in the window
        timed.setdefault(i, []).append(ids)
    per_query, short, outside = {}, 0, 0
    for i, found in timed.items():
        got = [score(i, ids) for ids in found]
        per_query[i] = statistics.fmean(g[0] for g in got)
        short += sum(g[1] for g in got)
        outside += sum(g[2] for g in got)
    outside += sum(score(i, ids)[2] for i, ids in many["warm_answers"])  # a wrong answer in the warm-up is wrong too
    # Query i was dealt to client i % clients. The warm-up's recall is not in the figure: the floor is on what was timed.
    of_client = [[r for i, r in per_query.items() if i % clients == t] for t in range(clients)]
    idle = [t for t, found in enumerate(of_client) if not found]
    if (
        idle and not outside
    ):  # no answer to read a recall from, so no speed; a wrong answer of another client stays wrong
        raise RuntimeError(f"client(s) {idle} of {clients} ran no query in the window")
    recalls = [statistics.fmean(found) if found else 0.0 for found in of_client]
    if conds is not None:  # the open engine ran no search itself: pgvector's `EXPLAIN` of the row needs one to explain
        engine.cond, engine.last_query = conds[0], (queries[0], scoring.K)
    fields = client_runner.row_fields(many, engine.client_mode, not engine.in_test_container, not outside)
    row.update(fields)
    row.pop("metrics")  # the other lanes' shape: this lane reads p50_ms and qps
    row.update(
        {
            "p50_ms": many["median_ms"],
            "qps": many["ops_per_s"],
            "warm_ops": many["warm_ops"],
            "queries_checked": len(per_query),
            "recall10": min(recalls),
            "recall10_per_client": recalls,
            "short_answers": short,
            "rows_outside_scope": outside,
        }
    )
