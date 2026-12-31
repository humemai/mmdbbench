"""Untimed aligned text searches and write visibility on a shared synthetic corpus."""

import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arcadedb_build  # noqa: E402
import humemdb_pin  # noqa: E402
import multi_client as driver  # noqa: E402
import sqlite_pin  # noqa: E402

ENGINES = driver.small_pass.registry("text_search")
import table_engines  # noqa: E402
import text_search_cells as cells  # noqa: E402
import text_search_data as data  # noqa: E402

LOCAL = ("sqlite", "humemdb")
SURREAL = ("surrealdb_embedded", "surrealdb")
ARCADE_EMBEDDED = ("arcadedb_embedded", "arcadedb_embedded_native")
ARCADE_SERVERS = ("arcadedb_server", "arcadedb_server_native")
SERVED = ("surrealdb", "arangodb", *ARCADE_SERVERS, "elasticsearch")
# The clients of these deployments are threads on one database handle.
SHARED_HANDLE = ("surrealdb_embedded", *ARCADE_EMBEDDED)
VERSIONS = {
    "sqlite": sqlite_pin.VERSION,
    "humemdb": humemdb_pin.VERSION,
    "surrealdb_embedded": "surrealdb-4.0.0",
    "surrealdb": "surrealdb-4.1.5",
    "arangodb": "3.12.15",
    **{name: arcadedb_build.RELEASE for name in (*ARCADE_EMBEDDED, *ARCADE_SERVERS)},
    "elasticsearch": "9.6.0",
}
# When a committed write shows up in a search, and what the check waits for.
VISIBILITY = {
    "arangodb": "arangosearch view, `OPTIONS {waitForSync: true}` before each match-set check",
    "elasticsearch": "near real time, an index refresh before each state check",
}
PROFILE = "smoke"
CLASSES = tuple(qid for qid in data.CLASS_OPS if qid != "T08")
WRITES = {cells.T09: "insert_one", cells.T10: "update_one", cells.T11: "delete_one"}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Session:
    def __init__(self, engine, queries, terms=(), forms=None):
        self.terms = terms
        self.engine = engine
        self.queries = queries
        self.forms = {} if forms is None else forms

    def records(self):
        # Check the stored text and filter values, plus every mapping from document ID to FTS rowid.
        cx = self.engine.cx
        rows = cx.execute("SELECT id, share, contents, rowid FROM fts").fetchall()
        keys = cx.execute("SELECT id, rid FROM fts_ids").fetchall()
        if sorted(keys) != sorted((doc, rid) for doc, _, _, rid in rows):
            raise ValueError("FTS key index mismatch")
        return [(doc, (share, contents)) for doc, share, contents, _ in rows]

    def all_rows(self):
        records = self.records()
        if self.terms:
            for term, expected in matches(dict(records), self.terms).items():
                actual = self.engine.match_all({"op": "term", "terms": [term]})
                if sorted(actual) != expected:
                    raise ValueError(f"wrong match set for {term}")
        return records

    def update(self, key, fields):
        mode, doc = fields
        if key != doc["id"]:
            raise ValueError("wrong write target")
        getattr(self.engine, WRITES[mode])(doc)

    def read(self, key):
        qid, binding, expected = self.queries[key]
        # As in the lane, a later form is the labelled rewrite for an operator that the engine does not have.
        forms = cells.forms_of(self.engine, qid)
        for form in forms:
            try:
                actual = cells.call_form(self.engine, form, binding)
                break
            except NotImplementedError:
                if form == forms[-1]:
                    raise
        self.forms[qid] = form
        problems = cells.check_results("aligned", [binding], [actual], [expected])
        if problems:
            raise ValueError(f"wrong answer for {key}: {problems[0]}")
        if sorted(self.engine.match_all(binding)) != expected["ids"]:
            raise ValueError(f"wrong match set for {key}")
        return True


def read_plan(directory, clients):
    profile = data.PROFILES[PROFILE]
    corpus = directory / data.CORPUS
    ids, df, pivots = data.corpus_stats(corpus, data.SEED, 4 * profile["per_class"] + 10)
    qrels = data.read_qrels(directory / data.QRELS)
    judged = [
        (row, qid, text) for row, (qid, text) in enumerate(data.read_queries(directory / data.QUERIES)) if qid in qrels
    ]
    sample = data.scored_sample(judged)
    bindings = data.draw_bindings(ids, df, pivots, data.SEED, profile, sample)
    # The lane samples T02 for qualification. Here the corpus is small enough to check every set.
    expected = data.expected_sets(
        corpus, ids, df, bindings, data.SEED, len(sample), profile["floor"], profile["per_class"]
    )
    counts = {qid: profile["per_class"] for qid in CLASSES}
    counts["T01"] = 10 * profile["per_decile"]
    counts["T02"] = len(sample)
    queries = {}
    for qid, count in counts.items():
        if not count or len(bindings[qid]) != count or len(expected[qid]) != count:
            raise ValueError(f"wrong binding or answer count for {qid}")
        for i, (binding, answer) in enumerate(zip(bindings[qid], expected[qid], strict=True)):
            if answer["ids"] is None or len(answer["ids"]) != answer["total"]:
                raise ValueError(f"missing complete match set for {qid}, {i}")
            queries[qid, i] = (qid, binding, answer)
    keys = list(queries)
    streams = [[(key, True) for key in keys[i:] + keys[:i]] for i in range(clients)]
    return queries, streams, counts, expected


def matches(rows, terms):
    indexed = {doc: set(data.tokenize(contents)) for doc, (_, contents) in rows.items()}
    return {term: sorted(doc for doc, tokens in indexed.items() if term in tokens) for term in terms}


def write_plan(directory, clients, mode, initial):
    corpus = directory / data.CORPUS
    # Draw once at the largest client count. Lower counts use a prefix of exactly the same targets.
    count = max(driver.COUNTS)
    if mode == cells.T09:
        targets = data.insert_docs(corpus, count)
    else:
        _, df, _ = data.corpus_stats(corpus, data.SEED, count)
        targets = data.change_docs(corpus, df, count)
    targets = targets[:clients]
    if len({doc["id"] for doc in targets}) != clients:
        raise ValueError("expected one distinct document per client")
    expected = initial.copy()
    terms = set()
    streams = []
    for doc in targets:
        key = doc["id"]
        if mode != cells.T09:
            terms.add(doc["old"])
            if doc["old"] not in data.tokenize(initial[key][1]):
                raise ValueError(f"missing original term for {key}")
        elif key in initial:
            raise ValueError(f"insert target already exists: {key}")
        if mode == cells.T11:
            del expected[key]
        else:
            terms.add(doc["marker"])
            contents = data.flat_text(doc["title"], doc["text"])
            if mode == cells.T10 and doc["old"] in data.tokenize(contents):
                raise ValueError(f"replacement kept the old term for {key}")
            expected[key] = (doc["share"], contents)
        streams.append([(key, (mode, doc))])

    before, after = matches(initial, terms), matches(expected, terms)
    if mode != cells.T11:
        for doc in targets:
            marker = doc["marker"]
            if before[marker] or after[marker] != [doc["id"]]:
                raise ValueError(f"expected a new unique marker for {doc['id']}")
    return streams, expected, sorted(terms), {"before": before, "after": after}


def store(root, backend, docs, queries, terms=(), forms=None):
    engine = ENGINES[backend]
    directory = root / "store"
    directory.mkdir()
    loader = engine(durability="bounded", config="aligned", dataset="nq")
    loader.fresh = True
    try:
        loader.open(None, str(directory), True)
        loader.ingest_rows(loader.prepare_rows(docs, str(directory)), str(directory))
        if loader.count() != len(docs):
            raise ValueError("wrong load count")
    finally:
        loader.close()

    @contextmanager
    def connect():
        # The regular cell open copies a store. Connect directly to the single freshly loaded file.
        client = engine(durability="bounded", config="aligned", dataset="nq")
        client.path = loader.path
        client.BUSY_TIMEOUT_S = driver.DEADLINE
        try:
            client.client_connect(bool(terms))
            settings = client.settings()
            timeout = client.cx.execute("PRAGMA busy_timeout").fetchall()[0][0]
            if (
                settings["journal_mode"] != "WAL"
                or settings["synchronous"] != "NORMAL"
                or timeout != driver.DEADLINE * 1000
                or client.version() != f"{backend} {VERSIONS[backend]}"
            ):
                raise ValueError(f"unexpected {client.version()} settings: {settings}, timeout={timeout}")
            yield Session(client, queries, terms, forms), client.cx
        finally:
            client.close()

    return connect


def opener(root, backend, docs, queries, terms, forms, cell):
    """Return `opened(create=...)`: the loaded store, or the same store after a clean reopen or server restart."""
    if backend in LOCAL:
        connect = store(root, backend, docs, queries, terms, forms)
        return lambda *, create: nullcontext((connect, {}))
    if backend in (*ARCADE_EMBEDDED, *ARCADE_SERVERS, "elasticsearch"):
        import multi_client_text_engines as engines

        return engines.opener(root, backend, docs, queries, terms, forms, cell)
    import multi_client_text_served as served

    return served.opener(root, backend, docs, queries, terms, forms, cell)


def acknowledged(mode, initial, streams, trace):
    def apply(rows, key, fields):
        kind, doc = fields
        if kind == cells.T11:
            del rows[key]
        else:
            rows[key] = (doc["share"], data.flat_text(doc["title"], doc["text"]))

    return driver.acknowledged(mode, initial, streams, trace, apply)


def trial(root, backend, clients, mode="read", *, cell=None):
    # A cell hands over a fresh private directory. A local trial makes its own.
    root.mkdir(exist_ok=cell is not None)
    cell = cell or SimpleNamespace(cpu_window=nullcontext, check=lambda _: None, memory_mib=2048, store_dir=None)
    data.write_synthetic(root, PROFILE)
    directory = root / "nq"
    docs = data.prep_docs(directory / data.CORPUS)
    initial = {doc: (share, data.flat_text(title, text)) for doc, share, title, text in docs}
    if len(initial) != len(docs):
        raise ValueError("duplicate document ID")
    if mode == "read":
        queries, streams, counts, answers = read_plan(directory, clients)
        expected, terms = initial, ()
    else:
        streams, expected, terms, answers = write_plan(directory, clients, mode, initial)
        queries, counts = {}, {mode: clients}
    forms = {}
    opened = opener(root, backend, docs, queries, terms, forms, cell)
    conflict = None if backend in LOCAL else ENGINES[backend](durability="bounded").is_conflict
    trace = []
    result = target = observed = reopened = live = None
    settings = {}
    try:
        with opened(create=True) as (connect, settings):
            with cell.cpu_window() as cpu:
                result = driver.run_trial(
                    connect,
                    mode,
                    initial,
                    streams,
                    expected,
                    shared_handle=backend in SHARED_HANDLE,
                    trace=trace,
                    conflict=conflict,
                )
            result["shared_cpu"] = cpu
            # After a failed write, the stores must hold exactly the acknowledged ones.
            target = expected if mode == "read" else acknowledged(mode, initial, streams, trace)
            if target is not None:
                try:
                    with connect() as (session, _):
                        live = driver.matches(session, target)
                    if not live:
                        result["errors"].append("state differs from acknowledged operations")
                except Exception as exc:
                    live = False
                    result["errors"].append(f"observer check: {type(exc).__name__}: {exc}")
        if target is not None:
            reopened = False
            with opened(create=False) as (connect, _), connect() as (session, _):
                observed = driver.snapshot(session)
            reopened = observed == target
            if not reopened:
                result["errors"].append("reopened snapshot mismatch")
    except Exception as exc:
        if result is None:
            raise
        result["errors"].extend([f"state check: {type(exc).__name__}: {exc}", *getattr(exc, "__notes__", ())])
    result["ok"] = (
        result["ok"]
        and not result["errors"]
        and live is True
        and reopened is True
        and result["final_snapshots_verified"] == clients
    )
    return {
        "backend": backend,
        "version": VERSIONS[backend],
        "lane": "text_search",
        "cell": "aligned",
        "dataset": "nq",
        "profile": PROFILE,
        "generator_kind": "standin",
        "client_model": "threads sharing one SDK handle" if backend in SHARED_HANDLE else "one thread per connection",
        "visibility": VISIBILITY.get(backend, "at commit"),
        "settings": settings,
        "forms": forms,
        "deadline_s": driver.DEADLINE,
        "binding_counts": counts,
        "answers_sha256": digest(answers),
        "initial": {"docs": len(initial), "sha256": digest(initial)},
        "expected": {"docs": len(expected), "sha256": digest(expected)},
        "acknowledged": {"docs": len(target), "sha256": digest(target)} if target is not None else None,
        "observed": {"docs": len(observed), "sha256": digest(observed)} if observed is not None else None,
        "observer_matches_acknowledged": live,
        "reopened_verified": reopened,
        "conflicts": sum(t["outcome"] == "conflict" for t in trace),
        "trace": trace,
        **({"restart_verified": reopened is True} if backend in SERVED else {}),
        **result,
    }


def pilot(clients, backend="sqlite", *, changes=False):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    if backend not in VERSIONS or backend in SERVED:
        raise ValueError(f"unknown text search backend {backend}")
    for mode in WRITES if changes else ("read",):
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            result = trial(Path(temp) / "data", backend, clients, mode)
        yield result


def cell_pilot(backend, clients, *, cell):
    """The reads and the three writes, each on a fresh store, inside one verified container."""
    if backend not in (*SURREAL, *SERVED, *ARCADE_EMBEDDED) or clients not in driver.COUNTS:
        raise ValueError("unsupported shared text search trial")
    for mode in ("read", *WRITES):
        with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as work:
            result = trial(Path(work), backend, clients, mode, cell=cell)
        yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=(*LOCAL, "surrealdb_embedded"), default="sqlite")
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    parser.add_argument("--changes", action="store_true", help="check disjoint writes instead of static reads")
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count, args.backend, changes=args.changes):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
