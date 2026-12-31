"""Untimed linked reads and changes from separate HumemDB connections to one synthetic store."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import struct
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import humemdb_pin  # noqa: E402
import multi_client as driver  # noqa: E402

ENGINE = driver.small_pass.registry("cross_model")["humemdb"]
import cross_model_cells as cells  # noqa: E402
import cross_model_data as data  # noqa: E402
import cross_model_effort as effort  # noqa: E402
import table_engines  # noqa: E402

PROFILE = "smoke"


def source_rows(root, dim):
    files = data.files_of(root)
    for i, *rest in data.read_gz(files["records"]):
        yield ("records", i), rest
    for i, j in data.read_gz(files["edges"]):
        yield ("edges", i, j), True
    for i, vector in data.read_gz(files["vectors"]):
        yield ("vectors", i), struct.pack(f"{dim}f", *vector)


class StoreSession:
    def __init__(self, db):
        self.db = db

    def all_rows(self):
        for i, *rest in self.db.query("SELECT id,title,year,court,cites,views,valid FROM records"):
            yield ("records", i), rest
        for i, j in self.db.query("SELECT src,dst FROM edges"):
            yield ("edges", i, j), True
        for i, vector in self.db.query("SELECT id,v FROM vectors"):
            yield ("vectors", i), bytes(vector)


class Session(StoreSession):
    def __init__(self, db, grader, observations):
        super().__init__(db)
        self.grader = grader
        self.observations = observations

    def read(self, key):
        client, op, i = key
        binding = self.grader.params[op][i]
        value = cells.call(self.db, cells.forms_of(self.db, op)[0], binding)
        ok, recall, note = self.grader.read(op, i, value)
        if not ok:
            raise ValueError(f"{op} binding {i}: {note}")
        self.observations[client][op][i] = recall
        return True


def read_plan(params, golden, clients):
    count = data.PROFILES[PROFILE]["ops"]
    for op in cells.READS:
        if len(params[op]) != count or len(golden[op]) != count:
            raise ValueError(f"wrong binding or answer count for {op}")
    keys = [(op, i) for op in cells.READS for i in range(count)]
    return [[((c, op, i), True) for op, i in keys[c:] + keys[:c]] for c in range(clients)]


def fixture(root):
    data.generate(root, PROFILE)
    params, golden = data.draw_params(root, PROFILE)
    source = list(source_rows(root, params["dim"]))
    initial = dict(source)
    if len(initial) != len(source):
        raise ValueError("duplicate key in cross-model fixture")
    store = root / "store"
    loader = ENGINE(durability="bounded")
    try:
        loader.load(root, store)
    finally:
        loader.close()
    return params, golden, initial, store


@contextmanager
def connection(store, params, writes):
    db = ENGINE(durability="bounded")
    db.path = str(store / db.FILE)
    db.dim = params["dim"]
    try:
        db.client_connect(writes)
        settings = db.settings()
        if (
            db.version() != f"humemdb {humemdb_pin.VERSION}"
            or settings["journal_mode"] != "WAL"
            or settings["synchronous"] != "NORMAL"
        ):
            raise ValueError(f"unexpected {db.version()} settings: {settings}")
        db.check_plan()
        yield db
    finally:
        db.close()


def trial(root, clients):
    params, golden, initial, store = fixture(root)
    streams = read_plan(params, golden, clients)
    observations = [{op: [None] * len(params[op]) for op in cells.READS} for _ in range(clients)]

    @contextmanager
    def connect():
        with connection(store, params, writes=False) as db:
            grader = cells.Grader(root, params, golden)
            # Load the oracle before the start barrier, outside the first request's deadline.
            if len(grader.corpus.rec) != params["n"]:
                raise ValueError("unexpected record count in the reference corpus")
            yield Session(db, grader, observations), db.cx

    trace = []
    result = driver.run_trial(connect, "read", initial, streams, initial, trace=trace)
    reopened = False
    try:
        with connect() as (session, _):
            reopened = driver.snapshot(session) == initial
    except Exception as exc:
        result["errors"].append(f"reopen check: {type(exc).__name__}: {exc}")
    else:
        if not reopened:
            result["errors"].append("reopened snapshot mismatch")

    # An easy query or another client cannot offset low recall on this operation.
    recall = []
    for c, client in enumerate(observations):
        means = {}
        for op, scores in client.items():
            if None in scores:
                means[op] = None
                result["errors"].append(f"client {c}: incomplete answers for {op}")
                continue
            ok, means[op], _, note = effort.judge(scores)
            if not ok:
                result["errors"].append(f"client {c}: {op}: {note}")
        recall.append(means)
    result["ok"] = result["ok"] and not result["errors"] and reopened and result["final_snapshots_verified"] == clients
    return {
        "backend": "humemdb",
        "version": humemdb_pin.VERSION,
        "lane": "cross_model",
        "cell": "linked",
        "profile": PROFILE,
        "generator_kind": "standin",
        "client_model": "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "first_form_only": True,
        "answers_sha256": params["answers_sha256"],
        "binding_counts": {op: len(params[op]) for op in cells.READS},
        "recall_floor": data.RECALL_FLOOR,
        "recall_k": {op: data.op_k(op) for op in cells.READS},
        "recall_by_binding": observations,
        "mean_recall": recall,
        "reopened_verified": reopened,
        "trace": trace,
        **result,
    }


def linked_rows(root, params, clients):
    # Put the original and the citing paper of each pair in separate rounds.
    pool = list(params["CM08"])
    seed = params["seed"]
    while len(pool) < 2 * clients:
        seed += 1
        extra, _ = data.draw_params(root, PROFILE, seed=seed)
        pool.extend(extra["CM08"])
    first = pool[0]["id"]
    rows = []
    for pos, original in enumerate(pool[: 2 * clients]):
        i = first + pos
        record = [f"case {i}", *original["record"][1:]]
        refs = list(original["refs"])
        if pos < clients:
            record[-1] = 0  # CM06 must change both views and validity.
        else:
            refs[-1] = i - clients  # CM09 must also clear this incoming edge.
        rows.append(dict(original, id=i, record=record, refs=refs))
    if len({tuple(r["vector"]) for r in rows}) != len(rows):
        raise ValueError("linked inserts need distinct vectors")
    return rows


def linked_snapshot(corpus):
    state = {("records", i): list(row) for i, row in corpus.rec.items()}
    for i, destinations in corpus.out.items():
        for dest in destinations:
            state["edges", i, dest] = True
    for i, vector in corpus.vec.items():
        state["vectors", i] = struct.pack(f"{corpus.dim}f", *vector)
    return state


def change_plan(root, rows, rotating):
    corpus = data.open_corpus(root)
    clients = len(rows) // 2
    streams = [[] for _ in range(clients)]
    checkpoints = []
    steps = [("CM08", 0), ("CM08", clients), ("CM06", 0), ("CM09", 0), ("CM09", clients)]
    for op, offset in steps:
        for turn in range(clients if rotating else 1):
            for c in range(clients):
                row = rows[c + offset]
                i = row["id"]
                if rotating and c != turn:
                    # Only the writer's pair changes. No citation links two clients' pairs.
                    action = ("read", corpus.state_of([i]))
                else:
                    before = corpus.state_of([i])[str(i)]
                    action = ("write", before)
                    getattr(corpus, "apply_" + op.lower())(row)
                streams[c].append(((c, op, turn, c + offset), action))
            checkpoints.append(linked_snapshot(corpus))
    return streams, checkpoints


class ChangeSession(StoreSession):
    def __init__(self, db, rows):
        super().__init__(db)
        self.rows = rows

    def update(self, key, action):
        _, op, _, index = key
        binding = self.rows[index]
        i = binding["id"]
        kind, expected = action
        if kind == "read":
            if self.db.state_of([i]) != expected:
                raise ValueError(f"{op}: changed unrelated ID {i}")
        else:
            result = cells.call(self.db, op.lower(), binding)
            if op == "CM06" and result != {"paper": [i, *expected["rec"]], "refs": expected["out"]}:
                raise ValueError(f"{op}: wrong pre-update paper or references for {i}")
        return kind


def verify_deletes(db, rows, corpus):
    for row in rows:
        binding = {"q": row["vector"]}
        for method in ("cm01", "cm03"):
            result = cells.call(db, method, binding)
            seeds = result["seeds"]
            if len(seeds) != data.K or len(set(seeds)) != data.K or not set(seeds).issubset(corpus.rec):
                raise ValueError(f"{method}: stale or invalid neighbors after deletion")
            if [list(r) for r in result["rows"]] != getattr(corpus, method)(seeds):
                raise ValueError(f"{method}: wrong linked rows after deletion")


def change_trial(root, clients, rotating):
    params, _, initial, store = fixture(root)
    rows = linked_rows(root, params, clients)
    streams, checkpoints = change_plan(root, rows, rotating)
    if checkpoints[-1] != initial:
        raise ValueError("planned changes must restore the input")

    @contextmanager
    def connect():
        with connection(store, params, writes=True) as db:
            yield ChangeSession(db, rows), db.cx

    trace = []
    result = driver.run_trial(
        connect, "rotate" if rotating else "disjoint", initial, streams, initial, trace=trace, checkpoints=checkpoints
    )
    reopened = False
    try:
        with connect() as (session, _):
            if driver.snapshot(session) != initial:
                raise ValueError("reopened snapshot mismatch")
            verify_deletes(session.db, rows, data.open_corpus(root))
            reopened = True
    except Exception as exc:
        result["errors"].append(f"reopen check: {type(exc).__name__}: {exc}")
    result["ok"] = result["ok"] and reopened and result["final_snapshots_verified"] == clients
    return {
        "backend": "humemdb",
        "version": humemdb_pin.VERSION,
        "lane": "cross_model",
        "cell": "linked",
        "profile": PROFILE,
        "generator_kind": "standin",
        "client_model": "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "insert_ids": [r["id"] for r in rows],
        "reopened_verified": reopened,
        "trace": trace,
        **result,
    }


def transaction_plan(params, clients, op, initial):
    expected = initial.copy()
    streams = []
    if op == "CM07":
        count = data.PROFILES[PROFILE]["ops"]
        if len(params[op]) != count:
            raise ValueError("wrong CM07 binding count")
        for c in range(clients):
            streams.append([((c, (c + i) % count), None) for i in range(count)])
    else:
        n = params[op]["trials"]
        for c in range(clients):
            start = params[op]["id0"] + c * (n + 1)
            streams.append([((c, start), n)])
            # The lane deliberately commits one complete record and vector after its rollbacks.
            expected["records", start + n] = ["control", 2000, "scotus", 0, 0, 1]
            expected["vectors", start + n] = bytes(params["dim"] * 4)
    return streams, expected


def transaction_trial(root, clients, op):
    params, golden, initial, store = fixture(root)
    streams, expected = transaction_plan(params, clients, op, initial)
    oracle = data.open_corpus(root)
    observations = [[] for _ in range(clients)]
    gate = threading.Lock()

    class TransactionSession(StoreSession):
        def __init__(self, db):
            super().__init__(db)
            self.grader = cells.Grader(root, params, golden)
            if len(self.grader.corpus.rec) != params["n"]:
                raise ValueError("unexpected record count in the reference corpus")

        def update(self, key, trials):
            c, i = key
            if op == "CM10":
                torn = self.db.trial_atomicity(trials, i, params["dim"])
                observations[c].append({"rollbacks": trials, "control": i + trials, "torn": torn})
                if torn:
                    raise ValueError(f"CM10: {torn} torn writes")
                return

            seeds = list(self.db.cm07(params[op][i])["seeds"])
            valid, recall, note = self.grader.seeds_ok(op, i, seeds)
            observations[c].append({"binding": i, "seeds": seeds, "recall": recall})
            if not valid:
                raise ValueError(f"CM07 binding {i}: {note}")
            # Only view counters change. Increments commute. Use the actual seed set and
            # the fixture's edges, not a second approximate search or a database readback.
            # The driver compares this expectation only after all clients drain.
            with gate:
                oracle.apply_cm07(seeds)
                for rid in oracle.touched_cm07(seeds):
                    expected["records", rid] = list(oracle.rec[rid])

    @contextmanager
    def connect():
        with connection(store, params, writes=True) as db:
            yield TransactionSession(db), db.cx

    trace = []
    result = driver.run_trial(connect, op, initial, streams, expected, trace=trace)
    means = []
    if op == "CM07":
        for c, obs in enumerate(observations):
            ok, mean, _, note = effort.judge([v["recall"] for v in obs])
            means.append(mean)
            if not ok:
                result["errors"].append(f"client {c}: CM07: {note}")
    reopened = False
    try:
        with connect() as (session, _):
            reopened = driver.snapshot(session) == expected
    except Exception as exc:
        result["errors"].append(f"reopen check: {type(exc).__name__}: {exc}")
    else:
        if not reopened:
            result["errors"].append("reopened snapshot mismatch")
    result["ok"] = result["ok"] and not result["errors"] and reopened and result["final_snapshots_verified"] == clients
    return {
        "backend": "humemdb",
        "version": humemdb_pin.VERSION,
        "lane": "cross_model",
        "cell": "linked",
        "profile": PROFILE,
        "generator_kind": "standin",
        "client_model": "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "observations": observations,
        "reopened_verified": reopened,
        "trace": trace,
        **({"mean_recall": means, "recall_floor": data.RECALL_FLOOR, "recall_k": data.K} if op == "CM07" else {}),
        **result,
    }


def pilot(clients, changes=False, operation=None):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    if operation is not None:
        if changes or operation not in ("CM07", "CM10"):
            raise ValueError("choose either changes or one transaction operation")
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            result = transaction_trial(Path(temp), clients, operation)
        yield result
        return
    if not changes:
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            result = trial(Path(temp), clients)
        yield result
        return
    for rotating in [False, True] if clients > 1 else [False]:
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            result = change_trial(Path(temp), clients, rotating)
        yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--operation", choices=("CM07", "CM10"), help="check overlapping increments or rollback controls"
    )
    group.add_argument(
        "--changes", action="store_true", help="check linked inserts, updates, and deletes instead of fixed reads"
    )
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count, args.changes, args.operation):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
