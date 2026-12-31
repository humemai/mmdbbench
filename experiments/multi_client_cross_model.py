"""Untimed linked reads from separate HumemDB connections to one synthetic store."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import struct
import sys
import tempfile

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


class Session:
    def __init__(self, db, grader, observations):
        self.db = db
        self.grader = grader
        self.observations = observations

    def all_rows(self):
        for i, *rest in self.db.query("SELECT id,title,year,court,cites,views,valid FROM records"):
            yield ("records", i), rest
        for i, j in self.db.query("SELECT src,dst FROM edges"):
            yield ("edges", i, j), True
        for i, vector in self.db.query("SELECT id,v FROM vectors"):
            yield ("vectors", i), bytes(vector)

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


def trial(root, clients):
    data.generate(root, PROFILE)
    params, golden = data.draw_params(root, PROFILE)
    streams = read_plan(params, golden, clients)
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
    observations = [{op: [None] * len(params[op]) for op in cells.READS} for _ in range(clients)]

    @contextmanager
    def connect():
        db = ENGINE(durability="bounded")
        db.path = str(store / db.FILE)
        db.dim = params["dim"]
        try:
            db.client_connect(False)
            settings = db.settings()
            if (
                db.version() != f"humemdb {humemdb_pin.VERSION}"
                or settings["journal_mode"] != "WAL"
                or settings["synchronous"] != "NORMAL"
            ):
                raise ValueError(f"unexpected {db.version()} settings: {settings}")
            db.check_plan()
            grader = cells.Grader(root, params, golden)
            # Load the oracle before the start barrier, outside the first request's deadline.
            if len(grader.corpus.rec) != params["n"]:
                raise ValueError("unexpected record count in the reference corpus")
            yield Session(db, grader, observations), db.cx
        finally:
            db.close()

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


def pilot(clients):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        result = trial(Path(temp), clients)
    yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
