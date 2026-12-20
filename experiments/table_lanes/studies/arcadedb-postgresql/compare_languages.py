"""Study, not a published row: the 22 TPC-H queries on ArcadeDB in two languages, on ONE engine build.

  sql         ArcadeDB `sql` as the table lane runs it: record links stored at load, each query written by hand over them.
  postgresql  the `postgresql` language of a prototype engine (https://github.com/ArcadeData/arcadedb/issues/15447): plain
              tables without links, dates as DATE, the query text of the suite unchanged.

Both arms have the same engine jar, heap, indexes, client (Python in the process), answer check and time limit per query; the
layout and the language are the only differences. The language is in no ArcadeDB release, so the table lane does not list it.

  compare_languages.py run --arm postgresql --jars DIR --data-root TPCH --work DIR [--mem-gb 24] [--cap-mb 4096]
  compare_languages.py table --work DIR

`--jars` is a folder of jars: those of the `arcadedb-jvm` wheel with the engine jar replaced. `run` starts one process for the
load and one for the queries; a query over the limit ends its process, is written down as `over cap`, and a new process goes on.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LANES = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [LANES, os.path.dirname(LANES)]

import table_cells as cells  # noqa: E402
import table_core as core  # noqa: E402
import table_engines as engines  # noqa: E402
import table_tpch as tpch  # noqa: E402

OVER_CAP_EXIT = 9
ARGS = None


def use_jars(lib):
    """The wheel starts its JVM on the jars of ARGS.jars instead of its own."""
    import arcadedb.jvm as jvm

    jvm.get_jar_path = lambda: ARGS.jars
    return lib


class SqlArm(engines.ArcadeEngine):
    def _lib(self):
        return use_jars(super()._lib())

    def _kw(self):
        kw = super()._kw()
        if ARGS.cap_mb:
            kw["jvm_kwargs"]["jvm_args"] += f" -Darcadedb.postgresql.joinMemoryMb={ARGS.cap_mb}"
        return kw


class PostgresqlArm(SqlArm):
    TYPES = {**engines.ArcadeEngine.TYPES, "date": "DATE"}

    def forms(self):
        return ["suite", "interval-precision"]

    def script(self, stmts):
        return engines.Engine.script(self, stmts)

    def query(self, sql):
        return [tuple(d.values()) for d in self.db.query("postgresql", sql).to_list()]

    def exec(self, sql, params=()):
        self.db.begin()
        try:
            self.db.command("postgresql", sql, *params)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def load(self, data_dir, store):
        lib = self._lib()
        path = os.path.join(store, "db")
        shutil.rmtree(path, ignore_errors=True)
        os.makedirs(store, exist_ok=True)
        db = lib.create_database(path, **self._kw())
        t0, counts = time.time(), {}
        for t in tpch.LOAD_ORDER:
            cols = tpch.TABLES[t]
            db.command("sql", f"CREATE DOCUMENT TYPE {t}")
            for c, k in cols:
                db.command("sql", f"CREATE PROPERTY {t}.{c} {self.TYPES[k]}")
            batch, n = [], 0
            for row in tpch.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=False):
                batch.append({c: v for (c, _), v in zip(cols, row)})
                n += 1
                if len(batch) >= 20000:
                    db.insert_many(t, batch, parallel=True)
                    batch = []
            if batch:
                db.insert_many(t, batch, parallel=True)
            stored = int(db.query("sql", f"SELECT count(*) AS n FROM {t}").to_list()[0]["n"])
            if stored != n:
                raise SystemExit(f"{t}: stored {stored} of {n} rows")
            counts[t] = stored
        t_ix = time.time()
        for t, cols, uniq in tpch.INDEXES:
            db.command("sql", f"CREATE INDEX ON {t} ({', '.join(cols)}) {'UNIQUE' if uniq else 'NOTUNIQUE'}")
        index_s = time.time() - t_ix
        db.close()
        return {"build_s": time.time() - t0, "index_s": index_s, "rows": counts, "layout": "plain"}


ARMS = {"sql": SqlArm, "postgresql": PostgresqlArm}


def peak_rss_mb(reset=False):
    if reset:
        with open("/proc/self/clear_refs", "w") as fh:
            fh.write("5")
    with open("/proc/self/status") as fh:
        return next(int(x.split()[1]) / 1024 for x in fh if x.startswith("VmHWM"))


def rows_of(path):
    return [json.loads(x) for x in open(path)] if os.path.exists(path) else []


def put(path, row):
    with open(path, "a") as fh:
        fh.write(json.dumps(row, default=str) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def load(a, eng, store, out):
    info = eng.load(os.path.join(a.data_root, "data"), store)
    info["disk_mb"] = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(store) for f in fs) / 2**20
    info["peak_rss_mb"] = peak_rss_mb()
    put(out, {"step": "load", "arm": a.arm, "mem_gb": a.mem_gb, **info})


def queries(a, eng, store, out):
    texts = tpch.load_queries(os.path.join(a.data_root, "queries-validation"))
    done = {r["query"] for r in rows_of(out) if r["step"] == "query"}
    eng.open(store, os.path.join(a.work, "run-" + a.arm), True)
    for n in range(1, 23):
        if n in done:
            continue
        ref, src = cells.reference(n, os.path.join(a.data_root, "answers"), os.path.join(a.work, "ref"))
        row = {"step": "query", "arm": a.arm, "query": n, "cap_mb": a.cap_mb, "reference": src, "tried": []}

        def over(_now, row=row):
            put(out, {**row, "outcome": "over cap", "cap_s": core.CAP_S})
            os._exit(OVER_CAP_EXIT)

        for form in eng.forms():
            peak_rss_mb(reset=True)
            try:
                got = cells.run_olap(eng, {"workload": f"q{n:02d}"}, form, texts, ref, dict(row), on_cap=over)
            except Exception as e:
                row["tried"].append({"form": form, "error": f"{type(e).__name__}: {e}"[:600]})
                continue
            ok = got["answer_ok"] and got["answer_cold_ok"]
            row["tried"].append({"form": form, "ok": ok, "note": got["answer_note"]})
            if ok or ref is None:
                row = {**got, "tried": row["tried"], "form": form, "peak_rss_mb": peak_rss_mb()}
                row["outcome"] = "answered" if ok else "no reference"
                break
        if "outcome" not in row:
            row["outcome"] = "error" if all("error" in t for t in row["tried"]) else "wrong"
        put(out, row)
        print(a.arm, f"q{n:02d}", row["outcome"], round(row.get("median_ms", 0), 1), flush=True)
    eng.close()


def run(a):
    out, store = os.path.join(a.work, f"{a.arm}.jsonl"), os.path.join(a.work, "store", a.arm)
    if a.child:
        eng = ARMS[a.arm](mem_gb=a.mem_gb)
        {"load": load, "queries": queries}[a.child](a, eng, store, out)
        return 0
    os.makedirs(a.work, exist_ok=True)
    try:
        open(
            out, "x"
        ).close()  # exclusive: a second run of the same arm in this folder stops here, before it touches the store
    except FileExistsError:
        raise SystemExit(f"{out} exists: use a new --work, or the rows of two runs mix") from None
    me = [sys.executable, os.path.abspath(__file__), *sys.argv[1:], "--child"]
    subprocess.run([*me, "load"], check=True)
    while (rc := subprocess.run([*me, "queries"]).returncode) == OVER_CAP_EXIT:
        pass
    shutil.rmtree(os.path.join(a.work, "run-" + a.arm), ignore_errors=True)
    return rc


def table(a):
    data = {arm: rows_of(os.path.join(a.work, f"{arm}.jsonl")) for arm in ARMS}
    q = {arm: {r["query"]: r for r in rs if r["step"] == "query"} for arm, rs in data.items()}
    print("| | sql over links | postgresql |\n|---|---|---|")
    loads = [next((r for r in data[arm] if r["step"] == "load"), {}) for arm in ARMS]
    for k, label in (("build_s", "load, s"), ("disk_mb", "disk, MB"), ("peak_rss_mb", "peak memory of the load, MB")):
        print(f"| {label} | " + " | ".join(f"{x[k]:,.0f}" if k in x else "-" for x in loads) + " |")

    def cell(r):
        if r is None:
            return "-"
        return f"{r['median_ms']:,.0f} ms" if r["outcome"] == "answered" else r["outcome"]

    for n in range(1, 23):
        print(f"| Q{n} | " + " | ".join(cell(q[arm].get(n)) for arm in ARMS) + " |")
    return 0


def main():
    global ARGS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    r = sub.add_parser("run")
    r.set_defaults(f=run)
    r.add_argument("--arm", required=True, choices=ARMS)
    r.add_argument("--jars", required=True)
    r.add_argument("--data-root", required=True)
    r.add_argument("--work", required=True)
    r.add_argument("--mem-gb", type=int, default=24)
    r.add_argument(
        "--cap-mb",
        type=int,
        default=None,
        help="memory cap of one join or grouping (the engine's default when left out)",
    )
    r.add_argument("--child", choices=("load", "queries"), help=argparse.SUPPRESS)
    t = sub.add_parser("table")
    t.set_defaults(f=table)
    t.add_argument("--work", required=True)
    ARGS = ap.parse_args()
    return ARGS.f(ARGS)


if __name__ == "__main__":
    sys.exit(main())
