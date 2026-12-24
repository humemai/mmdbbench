#!/usr/bin/env python3
"""Audit: what does each engine do in a cell pinned to 2 CPUs with a 2-core quota (mmdbbench#754, FAIRNESS F6)?

Stdlib only; run on the bench host (needs docker). Every engine is started the way the harness starts a cell (image pin from the lane's module,
`--cpuset-cpus <cpus> --cpus <cores>` beside `--memory`, the lane's own server flags), one container at a time, then:

  idle   threads of the container (cgroup `pids.current`, which counts threads) after a short settle
  load   threads after a few light queries, and the cgroup `pids.peak` where the kernel has it
  pool   whatever pool setting the engine itself reports (its own query or flag print)

Embedded engines run in a container of the same image with the same pin and quota; the thread count is the process's own (`/proc/self/status`).
Rows with `variant` "default" start the engine WITHOUT the harness's pool setting; "harness" with it, where the harness sets one.

    uv run python experiments/audit_cell_cores.py run --cpus 10-11 --out experiments/results/audit_cell_cores_20261217.jsonl
    uv run python experiments/audit_cell_cores.py table experiments/results/audit_cell_cores_20261217.jsonl

Each container is removed on exit and the removal is checked. A pinned image missing on the host is pulled by digest (`--no-pull`: it is
recorded as not measured instead).

A cell that is NOT pinned to its own cores (`--share N`): `--cpus` is then only the placement (the fast cores it may run on) and the cell's
CPU signal is a quota of N hardware threads (`--cpu-period 10000 --cpu-quota N*10000`). A database that sizes a pool from the visible CPUs or
the affinity mask shows it as a difference between two placements at one share, so run both and print the pairs:

    uv run python experiments/audit_cell_cores.py run --share 2 --cpus 0-3 --only next --out audit_share.jsonl
    uv run python experiments/audit_cell_cores.py run --share 2 --cpus 0-11 --only next --out audit_share.jsonl
    uv run python experiments/audit_cell_cores.py table audit_share.jsonl

With `--share` the threads are those of the server's own process tree (a `docker exec`'d client is not counted), `threads_load` is the most seen
while 4 clients query in parallel, and the embedded engines run as a cell runs them: a systemd user scope with the quota, under `taskset`, with
the lanes' pinned packages from `uv run` (`--embedded container` is the older form, in an image of the harness).
"""

import argparse
import collections
import concurrent.futures
import os
import base64
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arango_common  # noqa: E402
import humemdb_pin  # noqa: E402
from hostjob import memory_flags, scope_job_properties  # noqa: E402

MEM = "4g"
PW = "benchbench1"
LOAD_CLIENTS, LOAD_SECS = 4, 6  # the light load of a `--share` run
THREAD_TOLERANCE = (
    4  # threads two placements may differ by and still be the same pools (a JVM starts and stops a few on demand)
)
LABEL = "mmdbbench.audit=cell-cores"
JOB_LABEL = (
    ("--label", f"humemops.job={os.environ['HUMEMOPS_JOB']}") if os.environ.get("HUMEMOPS_JOB") else ()
)  # as hostjob.JOB_LABEL (this script is stdlib only)

PINS = {  # digests as pinned in the lane modules (grep'd by test_audit_cell_cores against the repo)
    "arcadedb": "arcadedata/arcadedb@sha256:6d1f66511614d59c8d696963eefb6be176bc65d23986df2c66d99871c02f4892",
    "arcadedb_native": "arcadedata/arcadedb@sha256:3e66b3fa4cfd5657d43bd80a0536bbf5344541a3362ae3d9beb513d3e0b035b1",
    "neo4j": "neo4j@sha256:1d3f7f7ac5e7786b674675fbc2868fab48c0468aa6a09c7f2948c99ea9c36699",
    "memgraph": "memgraph/memgraph@sha256:c7478d1737edb77fa2b1fcd4e37e34a68f10272d0ec7d7f9aa92d0afc8e0be9f",
    "falkordb": "falkordb/falkordb@sha256:2756fdea96acff753e49c459dc279a21a50915d7b2b38bff8a3950d10f984fd8",
    "cratedb": "crate@sha256:978bd9be5585eef8dc11d29043c858278ef25fb0ec3b160c2c18bea0da9115b8",
    "postgres": "postgres@sha256:3fb624f672a1cb628d0bdc0f533cffad31345421eedf16ab1f85ed1ea0d07d2e",
    "timescaledb": "timescale/timescaledb@sha256:af11314fa86e7b62287441aea87c24411999562c09126c90781104f57609b5de",
    "pgvector": "pgvector/pgvector@sha256:c71e395d8274c161cbf7007138594676f3821bcab233632d51183cc996e63c40",
    "surrealdb": "surrealdb/surrealdb@sha256:c53cdf22fd66201d891d1364bea6ee9d9a90db8c5b5d3e23c4f8ce3f0f826371",
    "mongodb": "mongo@sha256:d1abe5d5fdd87e8f4b69dc66cc7f969d56dc723de91cb17bb5a56ab428f06dd8",
    "questdb": "questdb/questdb@sha256:931af4156771ee2948ec2431988c3a93b257487d993f1b74771545c8dce5c23d",
    "arangodb": "arangodb@sha256:93c1d1d36b7e6882f85b9b6fc4c48d2a724f25be4608d54497b481cfdaa56975",
    "redis": "redis@sha256:4c66dca3c1a2ef28c0f5967e7a12302740a331785af5d39450e02d024b234177",
    "qdrant": "qdrant/qdrant@sha256:2cbc4543e574deb7df55e41eea0acfe577765ed5c3eebd850e9b6000466aeb23",
    "elasticsearch": "docker.elastic.co/elasticsearch/elasticsearch@sha256:ff159fe107068d95a96c377267b193194875e855fd488df289be80da1e8a2d3b",
    "milvus": "milvusdb/milvus@sha256:812cb91ad04e847e5ebb4d19593c69f2e207593073063ede0fd604bbba5fddf1",
}
HUMEMDB_PIN = humemdb_pin.REQUIREMENT  # humemdb_pin.py
UV_IMAGE = "ghcr.io/astral-sh/uv:python3.12-bookworm-slim"
# the packages the lanes pin for the embedded engines of the next pass (build_images.sh, the lane modules; the same test compares them)
REQUIREMENTS = {
    "duckdb": ["duckdb==2.0.1"],
    "sqlite": ["sqlean.py==3.54.1.0"],
    "ladybug": ["ladybug==0.24.0"],
    "arcadedb-jvm": ["arcadedb-jvm==26.12.1.post1", "jpype1==1.8.1"],
    "arcadedb-native": ["arcadedb==26.12.1.post1"],
    "humemdb": [HUMEMDB_PIN],
    "surrealdb": ["surrealdb[embedded]==3.0.0"],
}
NEXT_PASS = (  # `--only next`: the databases of the next pass
    "arcadedb-server,arcadedb-server-native,arangodb,surrealdb,postgresql,pgvector,timescaledb,mongodb,neo4j,qdrant,elasticsearch,redis,"
    "arcadedb-embedded-jvm,arcadedb-embedded-native,surrealdb-embedded,humemdb,sqlite,duckdb,ladybugdb"
)


def sh(*a, check=True, inp=None, timeout=300):
    r = subprocess.run(list(a), capture_output=True, text=True, input=inp, timeout=timeout)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(a[:6])} -> {r.returncode}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r


def dx(c, *a, **k):
    return sh("docker", "exec", c, *a, **k)


def cores_of(cpus):
    n = 0
    for part in cpus.split(","):
        lo, _, hi = part.partition("-")
        n += int(hi or lo) - int(lo) + 1
    return n


def limit_args(cpus, share=None):
    """`docker run` CPU flags of a cell: pinned with `--cpus` equal to the pin, or, with `share`, placed on `cpus` with a quota of `share`
    hardware threads (Docker refuses `--cpus` together with `--cpu-period` and `--cpu-quota`)."""
    if share is None:
        return ["--cpuset-cpus", cpus, "--cpus", str(cores_of(cpus))]
    return ["--cpuset-cpus", cpus, "--cpu-period", "10000", "--cpu-quota", str(share * 10000)]


def tree_tasks(root):
    """The threads of process `root` and its descendants as a Counter of thread names (digits stripped). A `docker exec`'d client is not a
    descendant of the container's first process, so it is not counted."""
    kids = collections.defaultdict(list)
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat") as f:
                    kids[int(f.read().rsplit(")", 1)[1].split()[1])].append(int(d))
            except OSError:
                pass
    names, todo = collections.Counter(), [root]
    while todo:
        pid = todo.pop()
        todo += kids.get(pid, [])
        try:
            tids = os.listdir(f"/proc/{pid}/task")
        except OSError:
            continue
        for tid in tids:
            try:
                with open(f"/proc/{pid}/task/{tid}/comm") as f:
                    names[re.sub(r"\d+", "#", f.read().strip())] += 1
            except OSError:  # this thread ended after the listing; the others still count
                pass
    return names


def parallel_load(sp, cname, root):
    """`LOAD_CLIENTS` clients repeat the engine's query for `LOAD_SECS`; returns (most threads seen, their names, queries done, errors)."""
    end = time.time() + LOAD_SECS
    done, errors = [], []

    def client(i):
        while time.time() < end:
            try:
                sp.query(cname)
                done.append(i)
            except Exception as e:  # noqa: BLE001
                errors.append(str(e)[:160])
                time.sleep(0.5)

    best = tree_tasks(root)
    with concurrent.futures.ThreadPoolExecutor(LOAD_CLIENTS) as ex:
        futures = [ex.submit(client, i) for i in range(LOAD_CLIENTS)]
        while not all(f.done() for f in futures):
            now = tree_tasks(root)
            if sum(now.values()) > sum(best.values()):
                best = now
            time.sleep(0.05)
    return sum(best.values()), dict(best.most_common()), len(done), errors


def http(url, data=None, user=None, headers=None, method=None, timeout=30):
    h = dict(headers or {})
    if user:
        h["Authorization"] = "Basic " + base64.b64encode(user.encode()).decode()
    if isinstance(data, (dict, list)):
        data = json.dumps(data).encode()
        h.setdefault("Content-Type", "application/json")
    elif isinstance(data, str):
        data = data.encode()
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def cg(cid):
    base = f"/sys/fs/cgroup/system.slice/docker-{cid}.scope"

    def rd(f):
        try:
            return open(f"{base}/{f}").read().strip()
        except OSError:
            return None

    return rd


def wait(fn, what, secs=180):
    end = time.time() + secs
    err = None
    while time.time() < end:
        try:
            if fn():
                return
        except Exception as e:  # noqa: BLE001 - a readiness probe retries on anything
            err = e
        time.sleep(2)
    raise RuntimeError(f"{what} not ready in {secs}s: {err}")


class PartialPool(Exception):
    """A pool report of which only `pool` could be read."""

    def __init__(self, pool, error):
        super().__init__(str(error))
        self.pool = pool


class Served:
    """One served engine as a cell starts it."""

    ver = None

    def __init__(self, name, variant, image, port=None, env=(), cmd=(), extra=()):
        self.name, self.variant, self.image, self.port = name, variant, image, port
        self.env, self.cmd, self.extra = list(env), list(cmd), list(extra)

    def hostport(self, c):
        return sh("docker", "port", c, f"{self.port}/tcp").stdout.split()[0].split(":")[-1]

    # overridden per engine
    def ready(self, c): ...
    def prepare(self, c):
        """Whatever must be in place before the idle thread count is read (after `ready`, before the settle time)."""

    def load(self, c): ...
    def query(self, c):
        """One read of what `load` wrote, for the parallel load of a `--share` run."""

    def pool(self, c):
        return {}

    def version(self, c):
        return None


def jvm_print(c):
    """The JVM's own print of the CPUs it sees (container-aware): `java -XshowSettings:system`."""
    r = dx(c, "sh", "-c", "java -XshowSettings:system -version 2>&1 | grep -iE 'cpu count|effective cpu'", check=False)
    return " | ".join(x.strip() for x in r.stdout.splitlines()) or None


def psql(c, sql, user="postgres"):
    return dx(c, "psql", "-U", user, "-Atc", sql).stdout.strip()


class Arcade(Served):
    def ready(self, c):
        return http(f"http://127.0.0.1:{self.hostport(c)}/api/v1/ready") is not None

    def load(self, c):
        u = f"http://127.0.0.1:{self.hostport(c)}"
        auth = f"root:{PW}"
        http(u + "/api/v1/server", {"command": "create database audit"}, user=auth)
        http(u + "/api/v1/command/audit", {"language": "sql", "command": "create document type T"}, user=auth)
        for i in range(20):
            http(u + "/api/v1/command/audit", {"language": "sql", "command": f"insert into T set i = {i}"}, user=auth)
        script = "".join(f"insert into T set i = {i};" for i in range(2000))
        for _ in range(10):
            http(u + "/api/v1/command/audit", {"language": "sqlscript", "command": script}, user=auth, timeout=120)
        http(u + "/api/v1/query/audit", {"language": "sql", "command": "select count(*) from T"}, user=auth)

    def pool(self, c):
        jvm = {"jvm": jvm_print(c)}
        try:
            return {**jvm, **self.settings(c)}
        except Exception as e:  # noqa: BLE001
            raise PartialPool(jvm, e) from e

    def settings(self, c):
        """The thread settings the server reports (`/api/v1/server?mode=default`), where it lists them."""
        o = json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/api/v1/server?mode=default", user=f"root:{PW}"))
        found = {}

        def walk(x):
            if isinstance(x, dict):
                k = str(x.get("key", ""))
                if re.search(r"(?i)thread|parallel|worker|poolsize", k):
                    found[k] = x.get("value")
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)

        walk(o)
        return found

    def query(self, c):
        u = f"http://127.0.0.1:{self.hostport(c)}"
        http(
            u + "/api/v1/query/audit",
            {"language": "sql", "command": "select sum(i), count(*) from T where i % 7 = 0"},
            user=f"root:{PW}",
        )


class ArcadeNative(Arcade):
    """The native server image: no JVM and no shell, the `-D` settings are the command (runner.native_server_arm)."""

    def pool(self, c):
        return self.settings(c)


class Neo4j(Served):
    def ready(self, c):
        return http(f"http://127.0.0.1:{self.hostport(c)}/") is not None

    def load(self, c):
        for q in ("RETURN 1", "UNWIND range(1,500) AS i CREATE (:N {id:i})", "MATCH (n:N) RETURN count(n)"):
            dx(c, "cypher-shell", "-u", "neo4j", "-p", PW, q)

    def pool(self, c):
        return {"jvm": jvm_print(c)}

    def query(self, c):
        dx(c, "cypher-shell", "-u", "neo4j", "-p", PW, "MATCH (n:N) RETURN sum(n.id)")

    def version(self, c):
        return dx(
            c,
            "cypher-shell",
            "-u",
            "neo4j",
            "-p",
            PW,
            "--format",
            "plain",
            "CALL dbms.components() YIELD versions RETURN versions[0]",
        ).stdout.split()[-1]


class Memgraph(Served):
    def ready(self, c):
        return "1" in dx(c, "sh", "-c", "echo 'RETURN 1;' | mgconsole").stdout

    def load(self, c):
        dx(
            c,
            "sh",
            "-c",
            "echo 'UNWIND range(1,500) AS i CREATE (:N {id:i}); MATCH (n:N) RETURN count(n);' | mgconsole",
        )

    def pool(self, c):
        out = dx(c, "sh", "-c", "echo 'SHOW CONFIG;' | mgconsole --output-format=csv").stdout
        # SHOW CONFIG csv columns: name, default, current, description; the current value is what the server runs with
        found = re.findall(
            r'"+(bolt_num_workers|storage_snapshot_thread_count|storage_recovery_thread_count)"+,"+(\d+)"+,"+(\d+)"+',
            out,
        )
        return {k: int(cur) for k, _default, cur in found} or {"raw": out[-300:]}

    def version(self, c):
        return dx(c, "sh", "-c", "echo 'SHOW VERSION;' | mgconsole --output-format=csv").stdout.split()[-1].strip('"')


class Falkor(Served):
    def ready(self, c):
        return "PONG" in dx(c, "redis-cli", "ping").stdout

    def load(self, c):
        for q in ("UNWIND range(1,500) AS i CREATE (:N {id:i})", "MATCH (n:N) RETURN count(n)"):
            dx(c, "redis-cli", "GRAPH.QUERY", "g", q)

    def pool(self, c):
        out = {}
        for k in ("THREAD_COUNT", "OMP_THREAD_COUNT"):
            out[k] = dx(c, "redis-cli", "GRAPH.CONFIG", "GET", k).stdout.split()[-1]
        return out

    def version(self, c):
        return re.sub(r"\s+", " ", dx(c, "redis-cli", "MODULE", "LIST").stdout).strip()[:80]


class Crate(Served):
    def ready(self, c):
        return http(f"http://127.0.0.1:{self.hostport(c)}/") is not None

    def sql(self, c, stmt):
        return json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/_sql", {"stmt": stmt}))

    def load(self, c):
        self.sql(c, "create table t (i int)")
        for i in range(20):
            self.sql(c, f"insert into t values ({i})")
        self.sql(c, "refresh table t")
        self.sql(c, "select count(*) from t")

    def pool(self, c):
        r = self.sql(c, "select os_info['available_processors'] from sys.nodes")
        return {"available_processors": r["rows"][0][0]}

    def version(self, c):
        return self.sql(c, "select version['number'] from sys.nodes")["rows"][0][0]


class Postgres(Served):
    def ready(self, c):
        return psql(c, "select 1") == "1"

    def load(self, c):
        # above min_parallel_table_scan_size (8 MB), so that a query can use parallel workers
        psql(c, "create table t as select generate_series(1,400000) i")
        psql(c, "analyze t")
        psql(c, "select count(*), sum(i) from t")

    def query(self, c):
        psql(c, "select count(*), sum(a.i) from t a, generate_series(1,20) g where a.i % 7 = 0")

    def pool(self, c):
        return {
            s: psql(c, f"show {s}")
            for s in ("max_worker_processes", "max_parallel_workers", "max_parallel_workers_per_gather")
        }

    def version(self, c):
        return psql(c, "show server_version")


class Surreal(Served):
    def ready(self, c):
        return http(f"http://127.0.0.1:{self.hostport(c)}/health") is not None

    def load(self, c):
        u = f"http://127.0.0.1:{self.hostport(c)}/sql"
        h = {"Accept": "application/json", "surreal-ns": "a", "surreal-db": "a"}
        http(
            u,
            "CREATE t:1 SET i = 1; CREATE t:2 SET i = 2; SELECT count() FROM t GROUP ALL;",
            user="root:root",
            headers=h,
        )

    def query(self, c):
        http(
            f"http://127.0.0.1:{self.hostport(c)}/sql",
            "SELECT count() FROM t GROUP ALL;",
            user="root:root",
            headers={"Accept": "application/json", "surreal-ns": "a", "surreal-db": "a"},
        )

    def version(self, c):
        return http(f"http://127.0.0.1:{self.hostport(c)}/version").strip()


class Mongo(Served):
    """MongoDB as the table, graph, text-search and time-series lanes start it: one member of the replica set `rs0` (docs/decisions.md), so the thread counts
    come from the deployment the cells run (#761)."""

    REPLICA_SET = "rs0"

    def ready(self, c):
        return "1" in dx(c, "mongosh", "--quiet", "--eval", "1").stdout

    def initiate(self):
        """The mongosh script that initiates the one-member set and waits until the member is primary."""
        return (
            f'rs.initiate({{_id: "{self.REPLICA_SET}", members: [{{_id: 0, host: "127.0.0.1:27017"}}]}});'
            "while (!db.hello().isWritablePrimary) { sleep(200); }"
        )

    def prepare(self, c):
        dx(c, "mongosh", "--quiet", "--eval", self.initiate(), timeout=120)

    def load(self, c):
        dx(
            c,
            "mongosh",
            "--quiet",
            "--eval",
            "db.t.insertMany(Array.from({length:200},(_, i)=>({i}))); db.t.countDocuments({})",
        )

    def query(self, c):
        dx(
            c,
            "mongosh",
            "--quiet",
            "--eval",
            "for (let i = 0; i < 50; i++) db.t.aggregate([{$group:{_id:null,s:{$sum:'$i'}}}]).toArray()",
        )

    def pool(self, c):
        out = dx(
            c,
            "mongosh",
            "--quiet",
            "--eval",
            "JSON.stringify({numCores: db.hostInfo().system.numCores, numCoresAvailableToProcess: db.hostInfo().system.numCoresAvailableToProcess})",
        ).stdout
        return json.loads(out.strip().splitlines()[-1])

    def version(self, c):
        return dx(c, "mongosh", "--quiet", "--eval", "db.version()").stdout.strip()


class Quest(Served):
    def ready(self, c):
        return http(f"http://127.0.0.1:{self.hostport(c)}/exec?query=select%201") is not None

    def q(self, c, sql):
        return http(f"http://127.0.0.1:{self.hostport(c)}/exec?query=" + urllib.request.quote(sql))

    def load(self, c):
        self.q(c, "create table t (ts timestamp, v double) timestamp(ts)")
        for i in range(20):
            self.q(c, f"insert into t values ({1700000000000000 + i}, {i})")
        self.q(c, "select count(), avg(v) from t")

    def pool(self, c):
        r = json.loads(self.q(c, "show parameters"))
        cols = [x["name"] for x in r["columns"]]
        rows = [dict(zip(cols, x)) for x in r["dataset"]]
        return {
            x["property_path"]: x["value"]
            for x in rows
            if "worker" in x["property_path"] and x["property_path"].endswith(("count", "pool.count"))
        }


class Arango(Served):
    def ready(self, c):
        return http(f"http://127.0.0.1:{self.hostport(c)}/_api/version", user="root:" + PW) is not None

    def load(self, c):
        u = f"http://127.0.0.1:{self.hostport(c)}"
        a = "root:" + PW
        http(u + "/_api/collection", {"name": "t"}, user=a)
        http(u + "/_api/document/t", [{"i": i} for i in range(200)], user=a)
        http(u + "/_api/cursor", {"query": "FOR d IN t COLLECT WITH COUNT INTO n RETURN n"}, user=a)

    def query(self, c):
        http(
            f"http://127.0.0.1:{self.hostport(c)}/_api/cursor",
            {"query": "FOR d IN t COLLECT AGGREGATE s = SUM(d.i) RETURN s"},
            user="root:" + PW,
        )

    def pool(self, c):
        o = json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/_admin/options", user="root:" + PW))
        return {k: v for k, v in o.items() if "thread" in k}

    def version(self, c):
        return json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/_api/version", user="root:" + PW))["version"]


class Redis(Served):
    def ready(self, c):
        return "PONG" in dx(c, "redis-cli", "ping").stdout

    def load(self, c):
        for i in range(50):
            dx(c, "redis-cli", "set", f"k{i}", "v")
        dx(c, "redis-cli", "get", "k1")

    def query(self, c):
        dx(c, "redis-cli", "-r", "200", "get", "k1")

    def pool(self, c):
        out = {"io-threads": dx(c, "redis-cli", "config", "get", "io-threads").stdout.split()[-1]}
        workers = dx(c, "redis-cli", "config", "get", "search-workers", check=False).stdout.split()
        if len(workers) == 2:
            out["search-workers"] = workers[1]
        return out

    def version(self, c):
        return dx(c, "redis-server", "--version").stdout.split("v=")[1].split()[0]


class Qdrant(Served):
    def ready(self, c):
        return http(f"http://127.0.0.1:{self.hostport(c)}/readyz") is not None

    def load(self, c):
        u = f"http://127.0.0.1:{self.hostport(c)}"
        http(u + "/collections/t", {"vectors": {"size": 4, "distance": "Cosine"}}, method="PUT")
        http(
            u + "/collections/t/points?wait=true",
            {"points": [{"id": i, "vector": [i, 1, 0, 0]} for i in range(1, 200)]},
            method="PUT",
        )
        http(u + "/collections/t/points/search", {"vector": [1, 1, 0, 0], "limit": 5})

    def query(self, c):
        http(
            f"http://127.0.0.1:{self.hostport(c)}/collections/t/points/search",
            {"vector": [1, 1, 0, 0], "limit": 5, "params": {"exact": True}},
        )

    def version(self, c):
        return json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/"))["version"]


class Elastic(Served):
    def ready(self, c):
        return (
            http(f"http://127.0.0.1:{self.hostport(c)}/_cluster/health?wait_for_status=yellow&timeout=5s") is not None
        )

    def load(self, c):
        u = f"http://127.0.0.1:{self.hostport(c)}"
        for i in range(20):
            http(u + f"/t/_doc/{i}", {"text": f"hello world {i}"}, method="PUT")
        http(u + "/t/_refresh", "", method="POST")
        http(u + "/t/_search", {"query": {"match": {"text": "hello"}}})

    def query(self, c):
        http(f"http://127.0.0.1:{self.hostport(c)}/t/_search", {"query": {"match": {"text": "hello"}}})

    def pool(self, c):
        o = json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/_nodes/os"))["nodes"]
        n = next(iter(o.values()))["os"]
        pools = json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/_nodes/thread_pool"))["nodes"]
        sizes = {
            f"pool.{k}": v.get("size", v.get("max"))
            for k, v in next(iter(pools.values()))["thread_pool"].items()
            if k in ("search", "write", "get", "generic", "merge", "force_merge")
        }
        return {
            "available_processors": n["available_processors"],
            "allocated_processors": n["allocated_processors"],
            **sizes,
        }

    def version(self, c):
        return json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/"))["version"]["number"]


def served_specs(cpus, share=None):
    n = share or cores_of(cpus)  # the cores the harness's own pool settings are sized for
    pg_fit = [  # runner.PG_FIT_CMD without work_mem, at the harness's own formulas
        "postgres",
        "-c",
        f"max_worker_processes={n + 2}",
        "-c",
        f"max_parallel_workers={n}",
        "-c",
        f"max_parallel_workers_per_gather={max(1, n - 1)}",
        "-c",
        f"max_parallel_maintenance_workers={max(1, n - 1)}",
    ]
    pgenv = ["-e", f"POSTGRES_PASSWORD={PW}"]
    arango_env = ["-e", f"ARANGO_ROOT_PASSWORD={PW}"]
    fixes = [  # settings tried on a database that follows the CPUs; `--share` runs only
        # timescaledb-tune sizes the parallel workers at initdb; https://github.com/timescale/timescaledb-docker#notes-on-timescaledb-tune
        Postgres("timescaledb", "fix", PINS["timescaledb"], env=[*pgenv, "-e", f"TS_TUNE_NUM_CPUS={n}"]),
    ]
    return (fixes if share else []) + [
        Arcade(
            "arcadedb-server",
            "default",
            PINS["arcadedb"],
            2480,
            env=["-e", f"JAVA_OPTS=-Xmx3g -Darcadedb.server.rootPassword={PW}", "-e", "ARCADEDB_OPTS_GC="],
        ),
        ArcadeNative(
            "arcadedb-server-native",
            "default",
            PINS["arcadedb_native"],
            2480,
            cmd=["-Xmx3g", f"-Darcadedb.server.rootPassword={PW}"],
        ),
        Neo4j(
            "neo4j",
            "default",
            PINS["neo4j"],
            7474,
            env=[
                "-e",
                f"NEO4J_AUTH=neo4j/{PW}",
                "-e",
                "NEO4J_server_memory_heap_initial__size=1g",
                "-e",
                "NEO4J_server_memory_heap_max__size=1g",
                "-e",
                "NEO4J_server_memory_pagecache_size=512m",
            ],
        ),
        Memgraph(
            "memgraph",
            "default",
            PINS["memgraph"],
            7687,
            cmd=[f"--memory-limit={int(4 * 1024 * 0.9)}", "--telemetry-enabled=false"],
        ),
        Memgraph(
            "memgraph",
            "harness",
            PINS["memgraph"],
            7687,
            cmd=[
                f"--memory-limit={int(4 * 1024 * 0.9)}",
                "--telemetry-enabled=false",
                f"--bolt-num-workers={n}",
                f"--storage-snapshot-thread-count={n}",
                f"--storage-recovery-thread-count={n}",
            ],
        ),
        Falkor("falkordb", "default", PINS["falkordb"], 6379, env=["-e", "BROWSER=0"]),
        Falkor(
            "falkordb",
            "harness",
            PINS["falkordb"],
            6379,
            env=["-e", "BROWSER=0", "-e", f"FALKORDB_ARGS=THREAD_COUNT {n} RESULTSET_SIZE -1"],
        ),
        Crate(
            "cratedb",
            "default",
            PINS["cratedb"],
            4200,
            env=["-e", "CRATE_HEAP_SIZE=1g"],
            cmd=["-Cdiscovery.type=single-node"],
        ),
        Crate(
            "cratedb",
            "harness",
            PINS["cratedb"],
            4200,
            env=["-e", "CRATE_HEAP_SIZE=1g"],
            cmd=["-Cdiscovery.type=single-node", f"-Cprocessors={n}"],
        ),
        Arango(
            "arangodb",
            "harness",
            PINS["arangodb"],
            8529,
            # as the lanes start it; the threads named `arangod` are an OpenMP pool, sized from the affinity mask without OMP_NUM_THREADS
            # https://www.openmp.org/spec-html/5.0/openmpse50.html
            env=[*arango_env, *arango_common.env_flags(n, 4)],
            cmd=["arangod", "--server.options-api", "admin", *arango_common.pool_flags(n)],
        ),
        Postgres("postgresql", "default", PINS["postgres"], env=pgenv),
        Postgres("timescaledb", "default", PINS["timescaledb"], env=pgenv),
        Postgres("pgvector", "default", PINS["pgvector"], env=pgenv),
        Postgres("postgresql", "harness", PINS["postgres"], env=pgenv, cmd=pg_fit),
        Postgres("timescaledb", "harness", PINS["timescaledb"], env=pgenv, cmd=pg_fit),
        Postgres("pgvector", "harness", PINS["pgvector"], env=pgenv, cmd=pg_fit),
        Surreal(
            "surrealdb",
            "default",
            PINS["surrealdb"],
            8000,
            cmd=[
                "start",
                "--user",
                "root",
                "--pass",
                "root",
                "--log",
                "info",
                "--no-banner",
                "rocksdb:/store/db?sync=every",
            ],
        ),
        Mongo(
            "mongodb",
            "default",
            PINS["mongodb"],
            27017,
            cmd=["mongod", "--replSet", "rs0", "--bind_ip_all", "--nounixsocket", "--wiredTigerCacheSizeGB", "1"],
        ),
        Quest("questdb", "default", PINS["questdb"], 9000, env=["-e", "QDB_TELEMETRY_ENABLED=false"]),
        Arango(
            "arangodb",
            "default",
            PINS["arangodb"],
            8529,
            env=["-e", f"ARANGO_ROOT_PASSWORD={PW}"],
            cmd=["arangod", "--server.options-api", "admin"],
        ),
        Redis("redis", "default", PINS["redis"], 6379),
        Redis(
            "redis",
            "harness",
            PINS["redis"],
            6379,  # runner.py: io-threads and search-workers are the cores less one
            cmd=["redis-server", "--io-threads", str(max(1, n - 1)), "--search-workers", str(max(1, n - 1))],
        ),
        Qdrant("qdrant", "default", PINS["qdrant"], 6333),
        Elastic(
            "elasticsearch",
            "default",
            PINS["elasticsearch"],
            9200,
            env=[
                "-e",
                "discovery.type=single-node",
                "-e",
                "xpack.security.enabled=false",
                "-e",
                "ingest.geoip.downloader.enabled=false",
                "-e",
                "ES_JAVA_OPTS=-Xms2g -Xmx2g",
            ],
        ),
    ]


def measure_served(sp, cpus, settle, share=None, pull=True):
    n = share or cores_of(cpus)
    cname = f"audit-{sp.name}-{uuid.uuid4().hex[:8]}"
    row = {
        "engine": sp.name,
        "variant": sp.variant,
        "image": sp.image,
        "cpuset": cpus,
        "quota_cores": n,
        "kind": "served",
    }
    if share:
        row["share"], row["host_cpus"] = share, os.cpu_count()
    vol = []
    if sp.name == "surrealdb":
        vol = ["--tmpfs", "/store"]
    try:
        r = sh("docker", "image", "inspect", "--format", "{{.Id}}", sp.image, check=False)
        if r.returncode:
            if not pull:
                raise RuntimeError("image not present")
            sh("docker", "pull", "-q", sp.image, timeout=1200)
        args = [
            "docker",
            "run",
            *JOB_LABEL,
            "-d",
            "--name",
            cname,
            "--label",
            LABEL,
            *limit_args(cpus, share),
            *memory_flags(MEM),
        ]
        args += sp.env + vol
        if sp.port:
            args += ["-p", f"127.0.0.1::{sp.port}"]
        args += [sp.image] + sp.cmd
        cid = sh(*args).stdout.strip()
        rd = cg(cid)
        row["cpu_max"] = rd("cpu.max")
        row["cpuset_effective"] = rd("cpuset.cpus.effective")
        wait(lambda: sp.ready(cname), "ready", 240)
        sp.prepare(
            cname
        )  # MongoDB: the replica set is initiated before the idle sample, so idle and load describe one deployment
        time.sleep(settle)
        root = int(sh("docker", "inspect", "--format", "{{.State.Pid}}", cname).stdout) if share else None
        row["threads_idle"] = sum(tree_tasks(root).values()) if share else int(rd("pids.current"))
        t0 = time.time()
        sp.load(cname)
        row["load_s"] = round(time.time() - t0, 1)
        if share:
            if type(sp).query is Served.query:  # no query to repeat: no parallel load, and no verdict from it
                row["not_loaded"] = True
                row["threads_load"] = sum(tree_tasks(root).values())
            else:
                row["threads_load"], row["thread_names"], row["queries"], errors = parallel_load(sp, cname, root)
                if errors:
                    row["query_errors"], row["query_error_count"] = errors[:2], len(errors)
        else:
            row["threads_load"] = int(rd("pids.current"))
        row["threads_peak"] = int(rd("pids.peak")) if rd("pids.peak") else None
        try:
            row["pool"] = sp.pool(cname)
        except PartialPool as e:
            row["pool"], row["pool_error"] = e.pool, str(e)[:200]
        except Exception as e:  # noqa: BLE001
            row["pool_error"] = str(e)[:200]
        try:
            row["version"] = sp.version(cname)
        except Exception as e:  # noqa: BLE001
            row["version_error"] = str(e)[:120]
    except Exception as e:  # noqa: BLE001 - one engine failing must not stop the audit
        row["error"] = str(e)[:400]
    finally:
        rm = sh("docker", "rm", "-f", "-v", cname, check=False)
        gone = sh("docker", "inspect", cname, check=False).returncode != 0
        row["removed"] = bool(rm.returncode == 0 or gone) and gone
    return row


# ---------------------------------------------------------------- embedded engines: probe scripts run inside a container of the image

COMMON = r"""
import json, os, time
def threads():
    return int(next(l for l in open('/proc/self/status') if l.startswith('Threads:')).split()[1])
out = {'cpu_count': os.cpu_count(), 'affinity': len(os.sched_getaffinity(0))}
"""
PROBES = {
    "duckdb": """
import duckdb, importlib.metadata as m
out['version'] = duckdb.__version__
con = duckdb.connect()
out['threads_idle'] = threads()
out['pool'] = {'threads': con.execute("select current_setting('threads')").fetchone()[0]}
con.execute("create table t as select range i from range(2000000)")
for _ in range(3): con.execute("select count(*), sum(i) from t where i % 7 = 0").fetchall()
out['threads_load'] = threads()
""",
    "sqlite": """
import sqlite3
out['version'] = sqlite3.sqlite_version
con = sqlite3.connect('/tmp/a.db')
out['threads_idle'] = threads()
out['pool'] = {'compile_threadsafe': con.execute("select * from pragma_compile_options where compile_options like 'THREADSAFE%'").fetchall()}
con.execute('create table t(i)'); con.executemany('insert into t values (?)', [(i,) for i in range(100000)]); con.commit()
for _ in range(3): con.execute('select count(*), sum(i) from t').fetchall()
out['threads_load'] = threads()
""",
    "ladybug": """
import ladybug as lb, importlib.metadata as m
out['version'] = m.version('ladybug')
db = lb.Database('/tmp/lb'); con = lb.Connection(db)
out['threads_idle'] = threads()
r = con.execute("CALL current_setting('threads') RETURN *"); out['pool'] = {'threads': str(r.get_next())}
con.execute('CREATE NODE TABLE N(id INT64, PRIMARY KEY(id))')
con.execute('UNWIND range(1,2000) AS i CREATE (:N {id:i})')
for _ in range(3): con.execute('MATCH (n:N) RETURN count(n)').get_next()
out['threads_load'] = threads()
""",
    "lancedb": """
import lancedb, numpy as np, importlib.metadata as m
out['version'] = m.version('lancedb')
db = lancedb.connect('/tmp/lance'); out['threads_idle'] = threads()
t = db.create_table('t', data=[{'id': i, 'vector': np.random.rand(8).astype('float32').tolist()} for i in range(2000)])
for _ in range(3): t.search(np.random.rand(8).astype('float32')).limit(5).to_list()
out['threads_load'] = threads()
out['pool'] = {'LANCE_CPU_THREADS': os.environ.get('LANCE_CPU_THREADS')}
""",
    "chroma": """
import chromadb, numpy as np, importlib.metadata as m
out['version'] = m.version('chromadb')
c = chromadb.PersistentClient(path='/tmp/chroma'); out['threads_idle'] = threads()
col = c.create_collection('tt1', metadata={'hnsw:space': 'cosine'})
col.add(ids=[str(i) for i in range(2000)], embeddings=np.random.rand(2000, 8).astype('float32').tolist())
for _ in range(3): col.query(query_embeddings=[np.random.rand(8).astype('float32').tolist()], n_results=5)
out['threads_load'] = threads()
out['pool'] = {}
""",
    "ladybug-fit": """
import ladybug as lb, importlib.metadata as m
out['version'] = m.version('ladybug')
db = lb.Database('/tmp/lb', max_num_threads=out['affinity']); con = lb.Connection(db)
out['threads_idle'] = threads()
r = con.execute("CALL current_setting('threads') RETURN *"); out['pool'] = {'threads': str(r.get_next())}
con.execute('CREATE NODE TABLE N(id INT64, PRIMARY KEY(id))')
con.execute('UNWIND range(1,2000) AS i CREATE (:N {id:i})')
for _ in range(3): con.execute('MATCH (n:N) RETURN count(n)').get_next()
out['threads_load'] = threads()
""",
    "arcadedb-embedded": """
import arcadedb, importlib.metadata as m, subprocess, glob, shutil
for n in ('arcadedb', 'arcadedb-jvm'):
    try: out['version'] = n + ' ' + m.version(n); break
    except Exception: pass
db = arcadedb.create_database('/tmp/adb'); out['threads_idle'] = threads()
db.command('sql', 'create document type T')
with db.transaction():
    for i in range(200): db.command('sql', f'insert into T set i = {i}')
for _ in range(3): list(db.query('sql', 'select count(*) from T'))
out['threads_load'] = threads()
jb = glob.glob(os.path.dirname(arcadedb.__file__) + '/jre/bin/java') or [shutil.which('java')]
out['pool'] = {}
if jb[0]:
    r = subprocess.run([jb[0], '-XshowSettings:system', '-version'], capture_output=True, text=True)
    out['pool']['jvm'] = ' | '.join(l.strip() for l in (r.stdout + r.stderr).splitlines() if 'PU' in l and ('ount' in l))
else:
    out['pool']['jvm'] = 'no JVM (native build)'
""",
    "humemdb": """
import humemdb, importlib.metadata as m
out['version'] = m.version('humemdb')
cx = humemdb.connect('/tmp/h.db', durability='relaxed'); out['threads_idle'] = threads()
cx.execute('create table t(i integer)')
for i in range(200): cx.execute('insert into t values (?)', (i,))
for _ in range(3): cx.execute('select count(*) from t').fetchall()
out['threads_load'] = threads()
out['pool'] = {}
""",
}
EMBEDDED = [
    ("duckdb", "dbbench:duckdb", "duckdb"),
    ("sqlite", "dbbench:dense", "sqlite"),
    ("ladybugdb", "dbbench:dense", "ladybug"),
    ("ladybugdb-harness", "dbbench:dense", "ladybug-fit"),
    ("lancedb", "dbbench:dense", "lancedb"),
    ("chroma", "dbbench:dense", "chroma"),
    ("arcadedb-embedded-jvm", "dbbench:arcadedb-26.11.1-jvm", "arcadedb-embedded"),
    ("arcadedb-embedded-native", "dbbench:arcadedb-26.11.1-native", "arcadedb-embedded"),
    ("humemdb", UV_IMAGE, "humemdb"),
]


def measure_embedded(name, image, probe, cpus, share=None, pull=True):
    n = share or cores_of(cpus)
    cname = f"audit-{name}-{uuid.uuid4().hex[:8]}"
    row = {"engine": name, "variant": "default", "image": image, "cpuset": cpus, "quota_cores": n, "kind": "embedded"}
    if share:
        row["share"], row["host_cpus"] = share, os.cpu_count()
    try:
        if sh("docker", "image", "inspect", "--format", "{{.Id}}", image, check=False).returncode:
            if not pull:
                raise RuntimeError("image not present")
            sh("docker", "pull", "-q", image, timeout=1200)
        pre = f"uv pip install --system -q {HUMEMDB_PIN} >/dev/null 2>&1 && " if name == "humemdb" else ""
        cid = sh(
            "docker",
            "run",
            *JOB_LABEL,
            "-d",
            "--name",
            cname,
            "--label",
            LABEL,
            *limit_args(cpus, share),
            *memory_flags(MEM),
            "--entrypoint",
            "sleep",
            image,
            "600",
        ).stdout.strip()
        rd = cg(cid)
        row["cpu_max"], row["cpuset_effective"] = rd("cpu.max"), rd("cpuset.cpus.effective")
        script = COMMON + PROBES[probe] + "\nprint('AUDIT_JSON' + json.dumps(out, default=str))\n"
        py = "python3" if name != "humemdb" else "python"
        r = sh("docker", "exec", "-i", cname, "sh", "-c", f"{pre}{py} -", inp=script, check=False, timeout=900)
        m = re.search(r"AUDIT_JSON(\{.*\})", r.stdout)
        if not m:
            raise RuntimeError("probe failed: " + (r.stderr or r.stdout).strip()[-300:])
        row.update(json.loads(m.group(1)))
    except Exception as e:  # noqa: BLE001
        row["error"] = str(e)[:400]
    finally:
        rm = sh("docker", "rm", "-f", "-v", cname, check=False)
        gone = sh("docker", "inspect", cname, check=False).returncode != 0
        row["removed"] = bool(rm.returncode == 0 or gone) and gone
    return row


# ---------------------------------------------------------------- embedded engines as a cell runs them: a systemd user scope with a quota

SCOPE_COMMON = r"""
import collections, json, os, re, sys, tempfile, threading, time
CLIENTS, SECS = %d, %d
def names(skip=()):
    c = collections.Counter()
    for t in os.listdir('/proc/self/task'):
        if int(t) in skip: continue
        try: c[re.sub(r'\d+', '#', open('/proc/self/task/%%s/comm' %% t).read().strip())] += 1
        except OSError: pass
    return c
def threads():
    return sum(names().values())
def load4(make):
    ''"`make()` returns one client's query; the figure is the most threads seen, the client threads left out.''"
    queries = [make() for _ in range(CLIENTS)]
    end, done, errors = time.time() + SECS, [], []
    def client(q):
        while time.time() < end:
            try: q(); done.append(1)
            except Exception as e: errors.append(str(e)[:160]); time.sleep(0.5)
    ts = [threading.Thread(target=client, args=(q,), name='audit-client') for q in queries]
    for t in ts: t.start()
    clients = {t.native_id for t in ts}
    best = collections.Counter()
    while any(t.is_alive() for t in ts):
        now = names(clients)
        if sum(now.values()) > sum(best.values()): best = now
        time.sleep(0.05)
    out['threads_load'] = sum(best.values())
    out['thread_names'] = dict(best.most_common())
    where = collections.Counter()
    for t in os.listdir('/proc/self/task'):
        try: where[re.search(r'Cpus_allowed_list:\s*(\S+)', open('/proc/self/task/%%s/status' %% t).read()).group(1)] += 1
        except (OSError, AttributeError): pass
    out['thread_cpus'] = dict(where)
    out['queries'] = len(done)
    if errors: out['query_errors'], out['query_error_count'] = errors[:2], len(errors)
here = tempfile.mkdtemp(dir=os.environ['AUDIT_DIR'])
cg = open('/proc/self/cgroup').read().strip().split('::')[-1]
out = {'cpu_count': os.cpu_count(), 'affinity': len(os.sched_getaffinity(0)), 'cpu_max': open('/sys/fs/cgroup' + cg + '/cpu.max').read().strip()}
""" % (LOAD_CLIENTS, LOAD_SECS)

ARCADE_SCOPE = r"""
import arcadedb, importlib.metadata as m
out['version'] = m.version('%(dist)s')
db = arcadedb.create_database(here + '/adb', jvm_kwargs={'heap_size': '3g'}); out['threads_idle'] = threads()
db.command('sql', 'create document type T')
db.command('sql', 'create property T.i LONG')
db.insert_many('T', [{'i': i} for i in range(200000)], parallel=True)
load4(lambda: lambda: db.query('sql', 'select sum(i), count(*) from T where i %% 7 = 0').to_list())
out['pool'] = {}
if '%(dist)s' == 'arcadedb-jvm':
    import jpype
    for v in jpype.JClass('com.arcadedb.GlobalConfiguration').values():
        k = str(v.getKey())
        if re.search(r'(?i)thread|parallel|worker|poolsize', k): out['pool'][k] = str(v.getValueAsString())
    out['pool']['jvm.availableProcessors'] = int(jpype.JClass('java.lang.Runtime').getRuntime().availableProcessors())
"""

SCOPE_PROBES = {
    "duckdb": """
import duckdb
out['version'] = duckdb.__version__
con = duckdb.connect(here + '/a.duckdb'); out['threads_idle'] = threads()
con.execute("create table t as select range i from range(5000000)")
out['pool'] = {'threads': con.execute("select current_setting('threads')").fetchone()[0]}
def make():
    cur = con.cursor()
    return lambda: cur.execute("select count(*), sum(i) from t where i % 7 = 0").fetchall()
load4(make)
""",
    "sqlite": """
import sqlean as sqlite3
out['version'] = sqlite3.sqlite_version
con = sqlite3.connect(here + '/a.db'); out['threads_idle'] = threads()
con.execute('pragma journal_mode=wal')
con.execute('create table t(i)'); con.executemany('insert into t values (?)', [(i,) for i in range(200000)]); con.commit()
out['pool'] = {'pragma threads': con.execute('pragma threads').fetchone()[0]}
def make():
    cx = sqlite3.connect(here + '/a.db', check_same_thread=False)
    return lambda: cx.execute('select count(*), sum(i) from t where i % 7 = 0').fetchall()
load4(make)
""",
    "ladybug": """
import ladybug as lb, importlib.metadata as m
out['version'] = m.version('ladybug')
db = lb.Database(here + '/lb', buffer_pool_size=1 << 30, **({'max_num_threads': int(os.environ['AUDIT_THREADS'])} if 'AUDIT_THREADS' in os.environ else {}))
con = lb.Connection(db); out['threads_idle'] = threads()
out['pool'] = {'threads': con.execute("CALL current_setting('threads') RETURN *").get_next()[0]}
con.execute('CREATE NODE TABLE N(id INT64, PRIMARY KEY(id))')
con.execute('UNWIND range(1,200000) AS i CREATE (:N {id:i})')
def make():
    c = lb.Connection(db)
    return lambda: c.execute('MATCH (n:N) WHERE n.id % 7 = 0 RETURN count(n), sum(n.id)').get_next()
load4(make)
""",
    "arcadedb-jvm": ARCADE_SCOPE % {"dist": "arcadedb-jvm"},
    "arcadedb-native": ARCADE_SCOPE % {"dist": "arcadedb"},
    "humemdb": """
import humemdb, importlib.metadata as m
out['version'] = m.version('humemdb')
cx = humemdb.connect(here + '/h.db', durability='relaxed'); out['threads_idle'] = threads()
cx.execute('create table t(i integer, g integer)')
cx.executemany('insert into t values (?, ?)', [(i, i % 7) for i in range(200000)])
load4(lambda: lambda: cx.execute('select g, count(*), sum(i) from t group by g').fetchall())
out['pool'] = {}
""",
    "surrealdb": """
import importlib.metadata as m
from surrealdb import Surreal
out['version'] = m.version('surrealdb')
db = Surreal('surrealkv://' + here + '/s'); db.use('a', 'a'); out['threads_idle'] = threads()
def run(q, v=None):
    r = db.query(q, v)
    return r.execute() if hasattr(r, 'execute') else r
run('INSERT INTO t $rows', {'rows': [{'i': i} for i in range(20000)]})
assert '20000' in str(run('SELECT count() FROM t GROUP ALL'))
load4(lambda: lambda: run('SELECT math::sum(i) FROM t GROUP ALL'))
out['pool'] = {}
""",
}
SCOPE_EMBEDDED = [  # (engine, variant, probe); `harness` sets the engine's thread count to the share, as a lane would
    ("arcadedb-embedded-jvm", "default", "arcadedb-jvm"),
    ("arcadedb-embedded-native", "default", "arcadedb-native"),
    ("surrealdb-embedded", "default", "surrealdb"),
    ("humemdb", "default", "humemdb"),
    ("sqlite", "default", "sqlite"),
    ("duckdb", "default", "duckdb"),
    ("ladybugdb", "default", "ladybug"),
    ("ladybugdb", "harness", "ladybug"),
]


def scope_command(unit, cpus, share, probe):
    """The command of one embedded cell: a user scope with the quota, under `taskset`, the lane's packages from `uv run`."""
    withs = [x for r in REQUIREMENTS[probe] for x in ("--with", r)]
    return [
        "systemd-run",
        "--user",
        "--scope",
        "--quiet",
        "--collect",
        f"--unit={unit}",
        "-p",
        f"CPUQuota={share * 100}%",
        "-p",
        "CPUQuotaPeriodSec=10ms",
        "-p",
        "MemoryMax=4G",
        "-p",
        "MemorySwapMax=0",
        *scope_job_properties(),
        "taskset",
        "-c",
        cpus,
        "uv",
        "run",
        "--no-project",
        "--quiet",
        "--python",
        "3.12",
        *withs,
        "python",
        "-",
    ]


SCOPE_TIMEOUT_S = 900


def stop_scope(unit):
    """Stop the unit's scope by its exact name; True when systemd then says nothing of it is running."""
    sh("systemctl", "--user", "stop", f"{unit}.scope", check=False, timeout=120)
    r = sh("systemctl", "--user", "show", "-p", "ActiveState", "--value", f"{unit}.scope", check=False)
    return r.returncode == 0 and r.stdout.strip() in ("inactive", "failed")


def measure_scope(name, variant, probe, cpus, share, work):
    row = {
        "engine": name,
        "variant": variant,
        "requirement": " ".join(REQUIREMENTS[probe]),
        "cpuset": cpus,
        "quota_cores": share,
        "share": share,
        "host_cpus": os.cpu_count(),
        "kind": "embedded",
        "mode": "scope",
    }
    env = {**os.environ, "AUDIT_DIR": work}
    env.pop("AUDIT_THREADS", None)
    if variant == "harness":
        env["AUDIT_THREADS"] = str(share)
    unit = f"audit-{name}-{uuid.uuid4().hex[:8]}"
    script = SCOPE_COMMON + SCOPE_PROBES[probe] + "\nprint('AUDIT_JSON' + json.dumps(out, default=str))\n"
    proc = None
    try:
        proc = subprocess.Popen(
            scope_command(unit, cpus, share, probe),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        stdout, stderr = proc.communicate(script, timeout=SCOPE_TIMEOUT_S)
        m = re.search(r"AUDIT_JSON(\{.*\})", stdout)
        if not m:
            raise RuntimeError("probe failed: " + (stderr or stdout).strip()[-600:])
        row.update(json.loads(m.group(1)))
    except Exception as e:  # noqa: BLE001
        row["error"] = str(e)[-600:]
    finally:
        # a timeout leaves the scope's other processes running (and holding the pipes): the scope goes first
        row["removed"] = stop_scope(unit)
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
    return row


# ---------------------------------------------------------------- the pairs of a `--share` run

HARNESS_SETTING = {  # what the lanes set today; {n} is the cell's cores (today taken from the affinity mask)
    "arangodb": "arango_common.pool_flags: --server.maximal-threads, --server.io-threads; OMP_NUM_THREADS",
    "postgresql": "runner.PG_FIT_CMD (tuned arms): max_parallel_workers*",
    "pgvector": "runner.PG_FIT_CMD: max_parallel_workers*",
    "timescaledb": "runner.PG_FIT_CMD: max_parallel_workers*",
    "redis": "runner.py: --io-threads, --search-workers = cores-1",
    "duckdb": "config threads = cell_cores() (affinity)",
    "ladybugdb": "max_num_threads = cell_cores() or len(cpu list)",
}
SIGNALS = ("numCores", "numCoresAvailableToProcess")  # what the engine sees of the host; shown, not a pool


def pairs(rows):
    """{(engine, variant, share, how it ran): {placement: row}}; the last row of one placement wins."""
    out = {}
    for r in rows:
        if r.get("share"):
            key = (r["engine"], r["variant"], r["share"], r.get("mode") or r.get("kind"))
            out.setdefault(key, {})[r["cpuset"]] = r
    return out


def pool_of(row):
    return {k: v for k, v in (row.get("pool") or {}).items() if k not in SIGNALS and v not in (None, "")}


HOST_FORMULAS = {  # pools a vendor documents as sized from the host's cores: equal at every placement, so named by formula
    "arangodb": {"server.io-threads": lambda c: max(1, c // 4), "server.maximal-threads": lambda c: max(32, 2 * c)},
}


FIXED_DEFAULTS = {  # thread groups that have a documented fixed size, which a 16-CPU host would otherwise read as its own
    # max(16, cores the process may use) https://github.com/surrealdb/surrealdb/blob/v4.0.0/surrealdb/kvs/src/threadpool.rs
    ("surrealdb", "surrealdb-threa"): 16,
    ("surrealdb-embedded", "surrealdb-threa"): 16,
}
NOT_POOLS = ("postgres", "conn#")  # processes and client connections: their number is the load's


def host_sized(row):
    """The pools and thread groups of a row that have the size of the host, which no change of placement shows."""
    host, share = row.get("host_cpus"), row.get("share")
    if not host or host <= share + 1:
        return []
    near = (host - 1, host)
    found = [f"{k}={v}" for k, v in pool_of(row).items() if str(v).isdigit() and int(v) in near]
    found += [
        f"{v} threads `{k}`"
        for k, v in (row.get("thread_names") or {}).items()
        if v in near and k not in NOT_POOLS and FIXED_DEFAULTS.get((row.get("engine"), k)) != v
    ]
    for k, f in HOST_FORMULAS.get(row.get("engine"), {}).items():
        v = str(pool_of(row).get(k, ""))
        if v.isdigit() and int(v) == f(host) != f(share):
            found.append(f"{k}={v}")
    return found


def error_of(row):
    return str(row["error"])[-90:].replace("\n", " ").replace("|", "/")


def verdict(small, large):
    both = (small, large)
    for r in both:
        if "error" in r:
            return f"not measured: {error_of(r)}"
    if any(r.get("not_loaded") for r in both):
        return "not measured: not loaded"
    failed = [r for r in both if r.get("query_errors")]
    note = ""
    if failed:
        n = sum(r.get("query_error_count") or len(r["query_errors"]) for r in failed)
        first = failed[0]["query_errors"][0][:80].replace("\n", " ").replace("|", "/")
        note = f"; {n} query errors, first: {first}"
    if any(r.get("queries") == 0 for r in both):
        return f"not measured: no query succeeded{note}"
    return pools_verdict(small, large) + note


def pool_threads(row, sample):
    """The threads of a sample; under load without the client connections, whose number is the load's."""
    names = row.get("thread_names") or {}
    return row[sample] - (sum(names.get(k, 0) for k in NOT_POOLS) if sample == "threads_load" else 0)


def pools_verdict(small, large):
    keys = pool_of(small).keys() | pool_of(large)
    partial = small.get("pool_error") or large.get("pool_error")
    if partial:  # only what both rows could read is compared
        keys = pool_of(small).keys() & pool_of(large)
    changed = [k for k in keys if pool_of(small).get(k) != pool_of(large).get(k)]
    grew = [
        k
        for k in ("threads_idle", "threads_load")
        if abs(pool_threads(large, k) - pool_threads(small, k)) > THREAD_TOLERANCE
    ]
    if changed or grew:
        why = [f"{k} {pool_of(small).get(k)}->{pool_of(large).get(k)}" for k in sorted(changed)]
        a, b = small.get("thread_names") or {}, large.get("thread_names") or {}
        why += [
            f"`{k}` {a.get(k, 0)}->{b.get(k, 0)}"
            for k in sorted(a.keys() | b.keys())
            if abs(a.get(k, 0) - b.get(k, 0)) > THREAD_TOLERANCE and k not in NOT_POOLS
        ] or [f"{k} {small[k]}->{large[k]}" for k in grew]
        return f"follows the visible CPUs ({', '.join(why[:4])})"
    sized = host_sized(large)
    if sized:
        return f"follows the host's CPU count ({', '.join(sized[:3])})"
    return "ok by threads only (pool query failed)" if partial else "ok"


def pool_text(small, large):
    """The pool entries, the differing ones first, as `small` and `large` text."""
    a, b = pool_of(small), pool_of(large)
    host = large.get("host_cpus") or 0
    near = (str(host), str(host - 1))
    keys = sorted(  # the differing entries, then the host-sized ones, then the server's own thread settings
        a.keys() | b.keys(),
        key=lambda k: (a.get(k) == b.get(k), str(b.get(k)) not in near, "server." not in k and k != "jvm", k),
    )[:6]
    sig = [
        f"{k} {(row.get('pool') or {})[k]}" if k in (row.get("pool") or {}) else ""
        for row in (small, large)
        for k in SIGNALS[1:]
    ]
    text = []
    for d, seen in zip((a, b), sig):
        parts = [f"{k.removeprefix('arcadedb.')}={str(d.get(k))[:60].replace('|', '/')}" for k in keys] + (
            [seen] if seen else []
        )
        text.append("; ".join(parts) or "none reported")
    return text


def share_table(rows):
    out = [
        "| database | variant | share | pools, small placement | pools, large placement | threads idle/load, small | threads idle/load, large | verdict | harness setting |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for (engine, variant, share, _how), by in pairs(rows).items():
        ordered = sorted(by.values(), key=lambda r: (cores_of(r["cpuset"]), r["cpuset"]))
        if len(ordered) < 2:
            r = ordered[0]
            what = f"not measured: {error_of(r)}" if "error" in r else ""
            out.append(f"| {engine} | {variant} | {share} | one placement only ({r['cpuset']}) | | | | {what} | |")
            continue
        small = ordered[0]
        for large in ordered[1:]:  # every other placement against the smallest
            a, b = pool_text(small, large)
            ta, tb = (f"{r.get('threads_idle', 'n/a')}/{r.get('threads_load', 'n/a')}" for r in (small, large))
            out.append(
                f"| {engine} | {variant} | {share} | {a} ({small['cpuset']}) | {b} ({large['cpuset']}) | {ta} | {tb} | {verdict(small, large)} | {HARNESS_SETTING.get(engine, 'none')} |"
            )
    return "\n".join(out)


# ---------------------------------------------------------------- the table, generated from the raw rows


def table(path):
    rows = [json.loads(line) for line in open(path) if line.strip()]
    shared = [r for r in rows if r.get("share")]
    plain = [r for r in rows if not r.get("share")]
    if not shared:
        return plain_table(plain)
    return "\n\n".join([share_table(shared)] + ([plain_table(plain)] if plain else []))


def plain_table(rows):
    out = [
        "| engine | variant | version | threads idle | threads under load | pool the engine reports |",
        "|---|---|---|---|---|---|",
    ]
    keep = {  # the thread-pool entries only: an engine's whole option listing is in the raw file
        "arangodb": lambda k: k.startswith("server.") and "thread" in k,
        "questdb": lambda k: (
            k
            in (
                "shared.worker.count",
                "shared.query.worker.count",
                "shared.write.worker.count",
                "shared.network.worker.count",
            )
        ),
    }
    for r in rows:
        if r["engine"].endswith("-harness"):
            r["engine"], r["variant"] = r["engine"][: -len("-harness")], "harness"
        if r["engine"] in keep and r.get("pool"):
            r["pool"] = {k: v for k, v in r["pool"].items() if keep[r["engine"]](k)}
        if r["engine"] == "falkordb":
            r["version"] = (
                "4.20.6"  # `MODULE LIST` prints the module's ver as a build number; the pin is FalkorDB 4.20.6 (FAIRNESS F6)
            )
        if "error" in r:
            out.append(f"| {r['engine']} | {r['variant']} | n/a | n/a | n/a | not measured: {r['error'][:90]} |")
            continue
        pool = r.get("pool") or {}
        if r["kind"] == "embedded":
            pool = {**pool, "os.cpu_count": r.get("cpu_count"), "affinity": r.get("affinity")}
        if r.get("pool_error"):
            ptxt = f"pool query failed: {r['pool_error']}"
        else:
            ptxt = "; ".join(f"{k} {v}" for k, v in pool.items() if v not in (None, "")) or "none reported"
        out.append(
            f"| {r['engine']} | {r['variant']} | {('version query failed: ' + str(r['version_error'])[:30]) if r.get('version_error') else str(r.get('version') or '')[:40]} | {r['threads_idle']} | {r['threads_load']} | {ptxt[:200]} |"
        )
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("run")
    rp.add_argument("--cpus", default="10-11")
    rp.add_argument("--out", required=True)
    rp.add_argument("--only", default="")
    rp.add_argument("--settle", type=int, default=10)
    rp.add_argument(
        "--share", type=int, help="hardware threads the cell may use; --cpus is then only the placement (a CPU quota)"
    )
    rp.add_argument("--embedded", choices=("scope", "container"), help="default: scope with --share, else container")
    rp.add_argument("--no-pull", action="store_true", help="a missing image is not pulled")
    tp = sub.add_parser("table")
    tp.add_argument("path")
    a = ap.parse_args()
    if a.cmd == "table":
        print(table(a.path))
        return 0
    only = set(filter(None, (NEXT_PASS if a.only == "next" else a.only).split(",")))
    if a.share is not None and not 1 <= a.share <= cores_of(a.cpus):
        ap.error(f"--share must be from 1 to the {cores_of(a.cpus)} hardware threads of --cpus {a.cpus}")
    mode = a.embedded or ("scope" if a.share else "container")
    if mode == "scope" and not a.share:
        ap.error("--embedded scope needs --share")
    with open(a.out, "a") as f:
        for sp in served_specs(a.cpus, a.share):
            if only and sp.name not in only:
                continue
            row = measure_served(sp, a.cpus, a.settle, a.share, not a.no_pull)
            f.write(json.dumps(row) + "\n")
            f.flush()
            if not row.get("removed"):
                raise SystemExit(
                    f"container of {row['engine']} was not removed; stop before the next engine shares its CPUs"
                )
            print(
                row["engine"],
                row["variant"],
                row.get("threads_idle"),
                row.get("threads_load"),
                row.get("pool"),
                row.get("error", ""),
                flush=True,
            )
        if mode == "scope":
            work = (
                os.path.abspath(a.out) + ".work"
            )  # the embedded databases' files; on the disk of the output, not on /tmp
            os.makedirs(work, exist_ok=True)
            covered = {name for name, _, _ in SCOPE_EMBEDDED}
            left = [
                name
                for name, _, _ in EMBEDDED
                if name not in covered and not name.endswith("-harness") and (not only or name in only)
            ]
            if left:
                print(f"not covered by a --share run (use --embedded container): {', '.join(left)}", flush=True)
            for name, variant, probe in SCOPE_EMBEDDED:
                if only and name not in only:
                    continue
                row = measure_scope(name, variant, probe, a.cpus, a.share, work)
                f.write(json.dumps(row) + "\n")
                f.flush()
                if not row.get("removed"):
                    raise SystemExit(
                        f"scope of {row['engine']} is still there; stop before the next engine shares its CPUs"
                        f" (error of the row: {row.get('error', 'none')})"
                    )
                print(
                    row["engine"],
                    row["variant"],
                    row.get("threads_idle"),
                    row.get("threads_load"),
                    row.get("pool"),
                    row.get("error", ""),
                    flush=True,
                )
            shutil.rmtree(work, ignore_errors=True)
        for name, image, probe in EMBEDDED if mode == "container" else []:
            if only and name not in only:
                continue
            row = measure_embedded(name, image, probe, a.cpus, a.share, not a.no_pull)
            f.write(json.dumps(row) + "\n")
            f.flush()
            if not row.get("removed"):
                raise SystemExit(
                    f"container of {row['engine']} was not removed; stop before the next engine shares its CPUs"
                )
            print(
                row["engine"],
                row.get("threads_idle"),
                row.get("threads_load"),
                row.get("pool"),
                row.get("error", ""),
                flush=True,
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
