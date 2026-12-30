"""Build separate DuckDB answers for four concurrent TPC-H correctness streams."""

import argparse
from contextlib import closing, contextmanager
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_tpch as table  # noqa: E402

tc = table.tc
NUMBERS = range(1, 23)
# First distinct qgen substitutions in seed order. Skip the null Q17 at seed 4 on the small fixture.
SEEDS = {6: (1, 2, 3, 5), 13: (1, 5, 8, 10), 17: (1, 2, 3, 5)}
VERSION = "2.0.1"


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


DATA = "5bc85ffcca137eba9402bfb5bf6a26be50ffc26543c09b2097c4a267b429be19"
SQL = "63a746463257fa65c0cf0f59d0ec3720bdf570a71ac8434ae8b2654267945e3c"
BUNDLE = "0603cd92a5b2c619bec41a34b1e428eb49bddb79cedbf498c38f1cdb0e8665f1"
SF1_DATA = "0858929ebe9893c2b85afec8fa3a686516721cdcd4fe67b7c165bee5d616760b"
SF1_SQL = "d71e636cbb0089d1b61b4195a39bc4efd275fb6ae656480e68df517b3da1a720"
SF1_BUNDLE = "b289696c16676caf13e20fc5f87f1a257f59ca77796ec7c93578dc06f3adfd2a"


def data_hash(root):
    hashes = {}
    for name in tc.tpch.LOAD_ORDER:
        with (root / (name + ".tbl")).open("rb") as file:
            hashes[name] = file_digest(file, "sha256").hexdigest()
    return digest(hashes)


def statements(kit, work, *, sf1=False):
    streams = []
    for index in range(4):
        for n in NUMBERS:
            seed = SEEDS.get(n, (1, 2, 3, 4))[index]
            # Keep the same seed schedule at both scales. The random Q18 thresholds
            # all exceed the largest order on the small fixture.
            flags = ["-d"] if n == 18 and index == 0 else ["-r", str(seed)]
            sql = subprocess.check_output(
                ["./qgen", "-s", "1" if sf1 else "0.01", *flags, str(n)], cwd=kit, env={"DSS_QUERY": "queries"}
            )
            (work / f"q{n}.sql").write_bytes(sql)
        queries = tc.tpch.load_queries(work)
        streams.append([queries[n]["stmts"] for n in NUMBERS])
    for n in NUMBERS:
        if len({tuple(stream[n - 1]) for stream in streams}) != len(streams):
            raise ValueError(f"duplicate Q{n} bindings")
    return streams


def reference(engine, stream):
    answers = []
    for n, stmts in enumerate(stream, 1):
        sql = tc.tpch.apply_form(stmts, "interval-precision" if n == 1 else "suite")
        rows = tc.nat.plain_rows(engine.script(sql))
        if n == 17 and (len(rows) != 1 or rows[0][0] is None):
            raise ValueError("expected non-null Q17")
        answers.append([[None if x is None else str(x) for x in row] for row in rows])
    return answers


def prepare(kit, data, output, *, sf1=False):
    import duckdb

    if duckdb.__version__ != VERSION:
        raise ValueError(f"expected DuckDB {VERSION}")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        streams = statements(kit, work, sf1=sf1)
        if digest(streams) != (SF1_SQL if sf1 else SQL) or data_hash(data) != (SF1_DATA if sf1 else DATA):
            raise ValueError("unexpected qgen statements or tables for this scale")
        # Give the lane's CSV reader a private, fixed path regardless of input directory spelling.
        (work / "tables").symlink_to(data.resolve(), target_is_directory=True)
        engine = tc.engines.DuckDBEngine(mem_gb=3 if sf1 else 0.5)
        counts = engine.load(str(work / "tables"), tmp)["rows"]
        engine.reopen(tmp, None)
        try:
            answers = [reference(engine, stream) for stream in streams]
        finally:
            engine.close()
        bundle = dict(data=data_hash(data), queries=streams, answers=answers, rows=counts, duckdb=VERSION)
        if digest(bundle) != (SF1_BUNDLE if sf1 else BUNDLE):
            raise ValueError("reference differs from the checked DuckDB answers")
        with output.open("x") as file:
            json.dump(bundle, file, allow_nan=False)
        print(digest(bundle), flush=True)


# Number of registered cumulative SQLite rules needed on the validation text.
# Both HumemDB deployments use the same SQL. No fallback or retry during a trial.
FORM = (2, 0, 2, 2, 2, 4, 3, 3, 3, 2, 0, 2, 5, 2, 2, 0, 0, 0, 0, 2, 0, 3)


@contextmanager
def checked_postgres(root, cell, loader):
    errors = []
    try:
        with table.driver.postgres_server(
            root, errors, cell, memory_flags=loader.memory_flags(), check_connections=True
        ) as open_pg:
            yield open_pg
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


class Suite:
    def __init__(self, data, answers, backend):
        self.data = Path(data)
        bundle = json.loads(Path(answers).read_bytes())
        self.bundle = digest(bundle)
        allowed = {BUNDLE: DATA, SF1_BUNDLE: SF1_DATA}
        if self.bundle not in allowed or data_hash(self.data) != allowed[self.bundle]:
            raise ValueError("unexpected TPC-H streams, answers, or tables")
        self.deadline_s = tc.core.CAP_S if self.bundle == SF1_BUNDLE else table.driver.DEADLINE
        self.counts = bundle["rows"]
        # Use the same ceiling across SF1 queries, one row beyond the longest
        # checked answer so that an extra row remains observable.
        self.row_limit = (
            1 + max(len(rows) for refs in bundle["answers"] for rows in refs) if self.bundle == SF1_BUNDLE else None
        )
        self.first_queries = bundle["queries"][0]
        self.bindings = {}
        if backend in ("duckdb", "postgresql"):
            self.forms = {n: "interval-precision" if n == 1 else "suite" for n in NUMBERS}
        else:
            forms = tc.engines.SQLiteEngine().forms()
            self.forms = {n: forms[FORM[n - 1]] for n in NUMBERS}
        for index, (queries, refs) in enumerate(zip(bundle["queries"], bundle["answers"], strict=True)):
            for n, stmts, ref in zip(NUMBERS, queries, refs, strict=True):
                if n == 15:
                    stmts = [s.replace("revenue0", f"revenue{index}") for s in stmts]
                self.bindings[index, n] = tc.tpch.apply_form(stmts, self.forms[n]), ref

    @contextmanager
    def duck_store(self, root, cell):
        import duckdb

        if duckdb.__version__ != VERSION:
            raise ValueError(f"expected DuckDB {VERSION}")
        cell.check(None)
        with closing(tc.engines.DuckDBEngine(mem_gb=2)) as engine:
            if engine.load(str(self.data), str(root))["rows"] != self.counts:
                raise ValueError("table load counts differ from the reference")
            engine.reopen(str(root), None)

            @contextmanager
            def connect():
                with closing(engine.client_thread_copy()) as cursor:
                    yield self.session(cursor), cursor.cx

            yield connect

    @contextmanager
    def postgres_store(self, root, cell):
        if self.data != Path("/data"):
            raise ValueError("the PostgreSQL loader requires the verified /data mount")
        loader = tc.engines.PostgresEngine(mem_gb=cell.memory_mib / 1024, durability="bounded")
        with checked_postgres(root, cell, loader) as open_pg:
            with open_pg() as (cx, _):
                # The request deadline applies to client streams, not to the loader's checkpoint.
                cx.execute("SET statement_timeout = 0")
                if loader.load_tables(cx) != self.counts:
                    raise ValueError("table load counts differ from the reference")

            @contextmanager
            def connect():
                with open_pg() as (cx, pid):
                    engine = tc.engines.PostgresEngine(mem_gb=loader.mem_gb, durability=loader.durability)
                    engine.cx = cx
                    if self.bundle == SF1_BUNDLE:
                        # PostgreSQL may display a long timeout in minutes. Compare the underlying milliseconds.
                        ms = self.deadline_s * 1000
                        cx.execute(f"SET statement_timeout = {ms}")
                        setting = cx.execute(
                            "SELECT setting::int, unit FROM pg_settings WHERE name='statement_timeout'"
                        ).fetchone()
                        if setting != (ms, "ms"):
                            raise ValueError(f"unexpected PostgreSQL statement_timeout: {setting}")
                    settings = engine.settings()
                    if any(settings.get(k) != v for k, v in engine.expected_settings().items()):
                        raise ValueError("unexpected PostgreSQL settings")
                    yield self.session(engine), pid

            yield connect

    def session(self, engine):
        return Session(engine, self.bindings)


class Session:
    def __init__(self, engine, bindings):
        self.engine, self.bindings = engine, bindings

    def all_rows(self):
        for name in tc.tpch.LOAD_ORDER:
            yield name, self.engine.query(f"SELECT count(*) FROM {name}")[0][0]
        views = (
            "SELECT viewname FROM pg_views WHERE schemaname = current_schema() AND viewname LIKE 'revenue%'"
            if self.engine.name == "postgresql"
            else "SELECT name FROM sqlite_master WHERE type='view' AND name LIKE 'revenue%'"
        )
        if self.engine.query(views):
            raise ValueError("Q15 view leaked")

    def read(self, key):
        index, n = key
        sql, answer = self.bindings[key]
        rows = tc.nat.plain_rows(self.engine.script(sql))
        ok, why = tc.check_answer(rows, answer, n, answer)
        if not ok:
            raise ValueError(f"Q{n} binding {index}: {why}")
        return True


def report(trace, clients, suite):
    """Bound each request by its start/end event positions. Include requests that never started."""
    calls = {tuple(call["key"]): call for call in trace}
    result = []
    for n in NUMBERS:
        outcomes = []
        events = []
        for i in range(clients):
            call = calls.get((i, n))
            if call is None:
                outcomes.append({"outcome": "unfinished"})
            else:
                outcomes.append(dict(outcome=call["outcome"], late=call["late"]))
                events.extend([(call["start"], 1), (call["end"], -1)])
        peak = active = 0
        for _, change in sorted(events):
            active += change
            peak = max(active, peak)
        result.append(
            dict(
                query=n,
                form=suite.forms[n],
                clients=outcomes,
                peak_in_flight=peak,
                reference_rows=[len(suite.bindings[i, n][1]) for i in range(clients)],
            )
        )
    return result


def pilot(backend, clients, *, cell, inputs):
    if (
        backend not in ("sqlite", "humemdb", "humemdb_http", "duckdb", "postgresql")
        or clients not in table.driver.COUNTS
    ):
        raise ValueError("unsupported deployment or client count")
    suite = Suite(*inputs, backend)
    streams = [[((i, n), True) for n in NUMBERS] for i in range(clients)]
    trace = []
    row = table.checked_trial(backend, cell, suite.counts, streams, suite=suite, trace=trace)
    if backend == "humemdb_http":
        row["load_path"] = "http_import_file"
        if suite.row_limit is not None:
            row["http_row_limit"] = suite.row_limit
    yield dict(
        row,
        backend=backend,
        mode="tpch",
        bundle=suite.bundle,
        deadline_s=suite.deadline_s,
        queries=report(trace, clients, suite),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--sf1", action="store_true", help="prepare SF1 references for cold checks and concurrent streams"
    )
    args = parser.parse_args()
    prepare(args.kit, args.data, args.output, sf1=args.sf1)
