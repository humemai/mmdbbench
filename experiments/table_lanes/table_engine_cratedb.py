"""CrateDB in the table lanes (TPC-H, humemai/mmdbbench#328). A served SQL engine: a container of the pinned image, one container per run on a copy of the loaded
volume, the vendor's Python client `crate` over the HTTP endpoint (`/_sql`). Registered in `table_engines.py` (`ENGINES`; import `table_engines`, not this file).

What the class does, and why (the document lanes' class for the same engine, `document_lanes/document_engine_cratedb.py`, makes the same choices for the container):

  image       the pinned `crate@sha256:978bd9be...` (6.4.7, the pin of the other lanes and of the durability audit), `-Cdiscovery.type=single-node`, `-Cprocessors` = the
              cell's cpus, `CRATE_HEAP_SIZE` the vendor's rule (a quarter of the cap, 1 GB to 30.5 GB), `--memory` = `--memory-swap` = the cap, the cell's cpuset.
  tables      the eight TPC-H tables, `CLUSTERED INTO n SHARDS` (n = the cpus of the load) with 0 replicas. CrateDB has no `CREATE INDEX`: a primary key is declared in
              `CREATE TABLE`, so the unique indexes of the lane's list are primary keys (composite for `partsupp` and `lineitem`), and every column has the engine's default
              index (inverted index and doc values). The non-unique indexes of the list have no equivalent, and `index_plan()` says so on the load.
  types       `date` columns are `TEXT` holding ISO dates, as in SQLite and ArcadeDB: CrateDB refuses a `DATE` column ("Type `date` does not support storage", the
              vendor's data type page), and a `TIMESTAMP` column comes back as epoch milliseconds, which would change the answers of Q3 and Q10. Decimals are `DOUBLE PRECISION`:
              a `NUMERIC(15,2)` product keeps scale 2 (Q1 `sum_disc_price` on the stand-in data: 505822443.32 against 505822441.4861), which is a different answer, not a different type.
  load        `COPY ... FROM` (the vendor's bulk path), `format='csv'`, `delimiter='|'`, `header=false`, from the data root mounted read-only in the container; the trailing
              `|` of a dbgen line is a field the table has no column for and is ignored. Then `REFRESH TABLE`, `ANALYZE`, and a clean stop of the container.
  rewrites    only rules the registration (PREREG-pass-1, section 4) already names: `interval-precision`, `fold-date-arith` (dates are text) and `fold-literal-arith`
              (`0.06 - 0.01` on doubles is 0.04999999999999999, which drops the rows at 0.05: Q6). Q15 is `cannot express` if the engine refuses it: `CREATE VIEW` takes no
              column list (the vendor's reference, `CREATE VIEW name AS query`), and a new rule for it would need a registration first. What the engine refuses as syntax is
              recorded by `qualify` as `cannot express` with its own error text; a query that passes the cap is `over cap`.
  refresh     the engine default (1 s). A read or write by primary key is realtime. The counts and sums that check a write cell run `REFRESH TABLE` first, outside the clock.
  durability  class `bounded`: `translog.durability=ASYNC`, `translog.sync_interval=1s`; the check cell at `strict`: `translog.durability=REQUEST`. Both are set with
              `ALTER TABLE ... SET` on every table at open and READ BACK from `information_schema.tables` onto the row (design 3.0 and 6.6).
  transactions CrateDB has no multi-statement transaction: `BEGIN` and `COMMIT` are accepted and do nothing, and there is no `ROLLBACK`. `has_txn` is False; the
              statements of `read_modify_write` and of the refresh functions run one by one, each atomic on its own row (the vendor's documentation, "Transactions").
"""

import json
import os
import re
import subprocess
import sys
import time
import uuid

import table_engines as tl
import table_tpch as tpch

HERE = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS = os.path.dirname(HERE)
if EXPERIMENTS not in sys.path:
    sys.path.insert(0, EXPERIMENTS)

import vendor_memory  # noqa: E402

CRATE_IMAGE = os.environ.get(
    "TABLELANES_CRATE_IMAGE", "crate@sha256:978bd9be5585eef8dc11d29043c858278ef25fb0ec3b160c2c18bea0da9115b8"
)
SYNC_INTERVAL_MS = 1000
IMPORT_PATH = "/import"
SYNTAX_ERRORS = re.compile(
    r"(ParsingException|SQLParseException|UnsupportedFeatureException|UnsupportedFunctionException|ColumnUnknownException|AmbiguousColumnException)"
)
TABLE_SETTINGS = """SELECT table_name, settings['translog']['durability'], settings['translog']['sync_interval'], number_of_shards, number_of_replicas
FROM information_schema.tables WHERE table_schema = 'doc' AND table_type = 'BASE TABLE' ORDER BY table_name"""


def cpu_count(spec):
    """Number of cpus in a cpuset string such as `0-5,8` (the processors and the shards follow it)."""
    n = 0
    for part in str(spec).split(","):
        lo, _, hi = part.strip().partition("-")
        n += (int(hi) - int(lo) + 1) if hi else 1
    return max(1, n)


class CrateEngine(tl.Engine):
    name = "cratedb"
    klass = "served"
    ph = "?"
    has_txn = False
    TYPES = {"int": "INTEGER", "dec": "DOUBLE PRECISION", "text": "TEXT", "date": "TEXT"}
    DESIGN_ROW = "cratedb"
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"translog.durability": "ASYNC", "translog.sync_interval_ms": SYNC_INTERVAL_MS},
        tl.CLASS_STRICT: {"translog.durability": "REQUEST"},
    }
    run_stats = tl.PostgresEngine.run_stats  # the container's cgroup counters (reads `self.cname`)
    TABLES_REFRESHED = ("orders", "customer", "lineitem")

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.cur = None
        self.layout = {}

    def heap(self):
        return vendor_memory.cratedb_heap(f"{int(self.mem_gb)}g")

    def index_plan(self):
        pk = [f"{t}({', '.join(c)}) primary key" for t, c, u in tpch.INDEXES if u]
        return pk + [
            "every column has the engine's default index (inverted index and doc values); CrateDB has no CREATE INDEX, so the non-unique indexes of the lane's list have no equivalent"
        ]

    # ------------------------------------------------------------ the container
    def _connect(self, port):
        from crate import client

        # no retry of a failed request is added: a retried request would hide a failure inside the clock
        return client.connect(f"http://127.0.0.1:{port}", timeout=600)

    def _start(self, volume, data_dir=None):
        cname = f"tl-crate-{uuid.uuid4().hex[:10]}"
        args = [
            "docker",
            "run",
            *tl.JOB_LABEL,
            "-d",
            "--name",
            cname,
            "--label",
            tl.LABEL,
            "--label",
            tl.RUN_LABEL,
            "--cpuset-cpus",
            self.cpus,
            "--memory",
            tl.docker_memory(self.mem_gb),
            "--memory-swap",
            tl.docker_memory(self.mem_gb),
            "-e",
            f"CRATE_HEAP_SIZE={self.heap()}",
            "-v",
            f"{volume}:/data",
            "-p",
            "127.0.0.1::4200",
        ]
        if data_dir:
            args += ["-v", f"{data_dir}:{IMPORT_PATH}:ro"]
        args += [CRATE_IMAGE, "-Cdiscovery.type=single-node", f"-Cprocessors={cpu_count(self.cpus)}"]
        self.cname = cname  # recorded before the container exists, so close() removes it however `docker run -d` ends
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.port = int(tl._sh("docker", "port", cname, "4200/tcp").stdout.split()[0].split(":")[-1])
        deadline = time.time() + 300
        while True:
            try:
                cx = self._connect(self.port)
                cur = cx.cursor()
                cur.execute("SELECT 1")
                break
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "cratedb did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(1)
        self.cx, self.cur = cx, cur

    def _wait_green(self, wait_s=300):
        deadline = time.time() + wait_s
        while True:
            self.cur.execute("SELECT count(*) FROM sys.health WHERE health <> 'GREEN'")
            if self.cur.fetchall()[0][0] == 0:
                return
            if time.time() > deadline:
                raise RuntimeError("the tables did not become green in time")
            time.sleep(0.5)

    def _stop_container(self):
        if getattr(self, "cname", None):
            tl._sh("docker", "stop", "-t", "120", self.cname, check=False)
            tl._sh("docker", "rm", "-f", "-v", self.cname, check=False)

    # ------------------------------------------------------------ load and open
    def ddl(self, table, shards):
        cols = tpch.TABLES[table]
        keys = next(c for t, c, u in tpch.INDEXES if t == table and u)
        body = ", ".join(f"{c} {self.TYPES[k]}" for c, k in cols) + f", PRIMARY KEY ({', '.join(keys)})"
        return (
            f"CREATE TABLE {table} ({body}) CLUSTERED INTO {shards} SHARDS WITH (number_of_replicas = 0, \"translog.durability\" = 'ASYNC', "
            f"\"translog.sync_interval\" = '{SYNC_INTERVAL_MS}ms')"
        )

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"tl_crate_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        ok = False
        shards = cpu_count(self.cpus)
        counts = {}
        try:
            self._start(vol, data_dir)
            for t in tpch.LOAD_ORDER:
                self.cur.execute(self.ddl(t, shards))
            self._wait_green()
            for t in tpch.LOAD_ORDER:
                self.cur.execute(
                    f"COPY {t} FROM 'file://{IMPORT_PATH}/{t}.tbl' WITH (format = 'csv', delimiter = '|', header = false)"
                )
                self.cur.execute(f"REFRESH TABLE {t}")
                self.cur.execute(f"SELECT count(*) FROM {t}")
                counts[t] = int(self.cur.fetchall()[0][0])
                want = sum(1 for _ in open(os.path.join(data_dir, f"{t}.tbl"), "rb"))
                if counts[t] != want:
                    raise SystemExit(
                        f"{t}: stored {counts[t]} of {want} rows, the load lost records (COPY skips a row it cannot read)"
                    )
            self.cur.execute("ANALYZE")
            self.cur.execute("SELECT version['number'] FROM sys.nodes")
            version = self.cur.fetchall()[0][0]
            self.cx.close()
            self.cx = self.cur = None
            self._stop_container()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                if self.cx is not None:
                    try:
                        self.cx.close()
                    except Exception:
                        pass
                self.cx = self.cur = None
                tl._sh("docker", "rm", "-f", "-v", getattr(self, "cname", "none"), check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": CRATE_IMAGE, "shards": shards, "replicas": 0}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": counts,
            "volume": vol,
            "indexes": self.index_plan(),
            "server_version": version,
            "ingest_path": f"`COPY FROM` csv, `|` delimited, from the read-only mounted data root; `{shards}` shards, 0 replicas, translog ASYNC with a {SYNC_INTERVAL_MS} ms interval while loading; "
            f"then `REFRESH TABLE` and `ANALYZE`; `CRATE_HEAP_SIZE={self.heap()}`",
        }

    def open(self, store, run_dir, writable):
        rec = json.load(open(os.path.join(store, "store.json")))
        self.layout = rec
        self.run_vol = f"tl_crate_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(
            [
                "docker",
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--memory",
                tl.docker_memory(self.mem_gb),
                "--label",
                tl.LABEL,
                "--label",
                tl.RUN_LABEL,
                "--entrypoint",
                "cp",
                "-v",
                f"{rec['volume']}:/from:ro",
                "-v",
                f"{self.run_vol}:/to",
                CRATE_IMAGE,
                "-a",
                "/from/.",
                "/to/",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            raise RuntimeError("clone failed: " + r.stderr.strip()[:300])
        self._start(self.run_vol)
        self._wait_green()
        want = self.CLASS_SETTINGS[self.durability]
        for t in tpch.LOAD_ORDER:
            sync = (
                f", \"translog.sync_interval\" = '{want['translog.sync_interval_ms']}ms'"
                if "translog.sync_interval_ms" in want
                else ""
            )
            self.cur.execute(f"ALTER TABLE {t} SET (\"translog.durability\" = '{want['translog.durability']}'{sync})")
        self._wait_green()

    def close(self):
        try:
            if self.cx:
                self.cx.close()
        finally:
            self.cx = self.cur = None
            self._stop_container()
            if getattr(self, "run_vol", None):
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def version(self):
        self.cur.execute("SELECT version['number'] FROM sys.nodes")
        return "cratedb " + self.cur.fetchall()[0][0] + " image " + CRATE_IMAGE.split("@")[-1][:19]

    def settings(self):
        """The class settings read back from `information_schema.tables` (one value when all eight tables agree, `mixed` when they do not), the layout and the memory."""
        self.cur.execute(TABLE_SETTINGS)
        rows = self.cur.fetchall()
        dur = {r[1] for r in rows}
        sync = {int(r[2]) for r in rows if r[2] is not None}
        return {
            "translog.durability": dur.pop() if len(dur) == 1 else "mixed",
            "translog.sync_interval_ms": sync.pop() if len(sync) == 1 else "mixed",
            "tables": len(rows),
            "shards": sorted({r[3] for r in rows}),
            "replicas": sorted({str(r[4]) for r in rows}),
            "heap": self.heap(),
            "processors": cpu_count(self.cpus),
        }

    def expected_settings(self):
        out = dict(self.CLASS_SETTINGS[self.durability])
        out.update(
            {
                "tables": len(tpch.LOAD_ORDER),
                "shards": [self.layout.get("shards", cpu_count(self.cpus))],
                "replicas": ["0"],
            }
        )
        return out

    # ------------------------------------------------------------ statements
    def query(self, sql):
        self.cur.execute(sql)
        return self.cur.fetchall()

    def exec(self, sql, params=()):
        self.cur.execute(sql, params) if params else self.cur.execute(sql)

    def fetch(self, sql, params=()):
        low = sql.lower()
        if (
            "count(" in low or "sum(" in low
        ):  # the checks of a write cell read aggregates: refresh first (outside the clock, they run before and after the timed section)
            for t in self.TABLES_REFRESHED:
                self.cur.execute(f"REFRESH TABLE {t}")
        self.cur.execute(sql, params) if params else self.cur.execute(sql)
        return self.cur.fetchall()

    def many(self, sql, rows):
        res = self.cur.executemany(sql, list(rows))
        bad = [r for r in (res or []) if r.get("rowcount", 0) < 0 or r.get("error")]
        if bad:
            raise RuntimeError(
                f"{len(bad)} of {len(rows)} items rejected, first: " + json.dumps(bad[0], default=str)[:300]
            )

    def begin(self):
        pass  # no multi-statement transaction (see the module text)

    def commit(self):
        pass

    def is_syntax_error(self, exc):
        return bool(SYNTAX_ERRORS.search(f"{type(exc).__name__} {exc}"))
