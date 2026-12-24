#!/usr/bin/env python3
"""Audit: what does each engine do in a cell pinned to 2 CPUs with a 2-core quota (mmdbbench#754, FAIRNESS F6)?

Stdlib only; run on the bench host (needs docker). Every engine is started the way the harness starts a cell (image pin from the lane's module,
`--cpuset-cpus <cpus> --cpus <cores>` beside `--memory`, the lane's own server flags), one container at a time, then:

  idle   threads of the container (cgroup `pids.current`, which counts threads) after a short settle
  load   threads after a few light queries, and the cgroup `pids.peak` where the kernel has it
  pool   whatever pool setting the engine itself reports (its own query or flag print)

Embedded engines run in a container of the same image with the same pin and quota; the thread count is the process's own (`/proc/self/status`).
Rows with `variant` "default" start the engine WITHOUT the harness's pool setting; "harness" with it, where the harness sets one.

    (a cell of a pass since 2026-12-24: add `--cpus 0-11 --share 2`, so that an engine that reads affinity and not the quota shows)
    uv run python experiments/audit_cell_cores.py run --cpus 10-11 --out experiments/results/audit_cell_cores_20261217.jsonl
    uv run python experiments/audit_cell_cores.py table experiments/results/audit_cell_cores_20261217.jsonl

Each container is removed on exit and the removal is checked. A pinned image missing on the host is pulled by digest.
"""

import argparse
import os
import base64
import json
import re
import subprocess
import sys
import time
import urllib.request
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import humemdb_pin  # noqa: E402
from hostjob import memory_flags  # noqa: E402

MEM = "4g"
PW = "benchbench1"
LABEL = "mmdbbench.audit=cell-cores"
JOB_LABEL = (
    ("--label", f"humemops.job={os.environ['HUMEMOPS_JOB']}") if os.environ.get("HUMEMOPS_JOB") else ()
)  # as hostjob.JOB_LABEL (this script is stdlib only)

PINS = {  # digests as pinned in the lane modules (grep'd by test_audit_cell_cores against the repo)
    "arcadedb": "arcadedata/arcadedb@sha256:6d1f66511614d59c8d696963eefb6be176bc65d23986df2c66d99871c02f4892",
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


def sh(*a, check=True, inp=None, timeout=300):
    r = subprocess.run(list(a), capture_output=True, text=True, input=inp, timeout=timeout)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(a[:6])} -> {r.returncode}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r


def dx(c, *a, **k):
    return sh("docker", "exec", c, *a, **k)


SHARE = None  # `--share`: the cores of the quota when the placement `--cpus` is wider, as a cell of a pass is started since 2026-12-24


def cores_of(cpus):
    if SHARE:
        return SHARE
    n = 0
    for part in cpus.split(","):
        lo, _, hi = part.partition("-")
        n += int(hi or lo) - int(lo) + 1
    return n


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
        http(u + "/api/v1/query/audit", {"language": "sql", "command": "select count(*) from T"}, user=auth)

    def pool(self, c):
        return {"jvm": jvm_print(c)}


class Neo4j(Served):
    def ready(self, c):
        return http(f"http://127.0.0.1:{self.hostport(c)}/") is not None

    def load(self, c):
        for q in ("RETURN 1", "UNWIND range(1,500) AS i CREATE (:N {id:i})", "MATCH (n:N) RETURN count(n)"):
            dx(c, "cypher-shell", "-u", "neo4j", "-p", PW, q)

    def pool(self, c):
        return {"jvm": jvm_print(c)}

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
        psql(c, "create table t as select generate_series(1,100000) i")
        psql(c, "select count(*), sum(i) from t")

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

    def pool(self, c):
        return {"io-threads": dx(c, "redis-cli", "config", "get", "io-threads").stdout.split()[-1]}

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

    def pool(self, c):
        o = json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/_nodes/os"))["nodes"]
        n = next(iter(o.values()))["os"]
        return {"available_processors": n["available_processors"], "allocated_processors": n["allocated_processors"]}

    def version(self, c):
        return json.loads(http(f"http://127.0.0.1:{self.hostport(c)}/"))["version"]["number"]


def served_specs(cpus):
    n = cores_of(cpus)
    pgenv = ["-e", f"POSTGRES_PASSWORD={PW}"]
    return [
        Arcade(
            "arcadedb-server",
            "default",
            PINS["arcadedb"],
            2480,
            env=["-e", f"JAVA_OPTS=-Xmx3g -Darcadedb.server.rootPassword={PW}", "-e", "ARCADEDB_OPTS_GC="],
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
            env=["-e", f"ARANGO_ROOT_PASSWORD={PW}"],
            cmd=[
                "arangod",
                "--server.options-api",
                "admin",
                "--server.maximal-threads",
                str(max(32, 2 * n)),
                "--server.io-threads",
                str(max(1, n // 4)),
            ],
        ),
        Postgres("postgresql", "default", PINS["postgres"], env=pgenv),
        Postgres("timescaledb", "default", PINS["timescaledb"], env=pgenv),
        Postgres("pgvector", "default", PINS["pgvector"], env=pgenv),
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
        Redis("redis", "harness", PINS["redis"], 6379, cmd=["redis-server", "--io-threads", str(n)]),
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


def measure_served(sp, cpus, settle):
    n = cores_of(cpus)
    cname = f"audit-{sp.name}-{uuid.uuid4().hex[:8]}"
    row = {
        "engine": sp.name,
        "variant": sp.variant,
        "image": sp.image,
        "cpuset": cpus,
        "quota_cores": n,
        "kind": "served",
    }
    vol = []
    if sp.name == "surrealdb":
        vol = ["--tmpfs", "/store"]
    try:
        r = sh("docker", "inspect", "--format", "{{.Id}}", sp.image, check=False)
        if r.returncode:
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
            "--cpuset-cpus",
            cpus,
            "--cpus",
            str(n),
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
        row["threads_idle"] = int(rd("pids.current"))
        t0 = time.time()
        sp.load(cname)
        row["load_s"] = round(time.time() - t0, 1)
        row["threads_load"] = int(rd("pids.current"))
        row["threads_peak"] = int(rd("pids.peak")) if rd("pids.peak") else None
        try:
            row["pool"] = sp.pool(cname)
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


def measure_embedded(name, image, probe, cpus):
    n = cores_of(cpus)
    cname = f"audit-{name}-{uuid.uuid4().hex[:8]}"
    row = {"engine": name, "variant": "default", "image": image, "cpuset": cpus, "quota_cores": n, "kind": "embedded"}
    try:
        if sh("docker", "inspect", "--format", "{{.Id}}", image, check=False).returncode:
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
            "--cpuset-cpus",
            cpus,
            "--cpus",
            str(n),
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


# ---------------------------------------------------------------- the table, generated from the raw rows


def table(path):
    rows = [json.loads(line) for line in open(path) if line.strip()]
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
    rp.add_argument(
        "--share", type=int, help="cores of the quota, when --cpus is the wider placement of a cell of a pass"
    )
    rp.add_argument("--out", required=True)
    rp.add_argument("--only", default="")
    rp.add_argument("--settle", type=int, default=10)
    tp = sub.add_parser("table")
    tp.add_argument("path")
    a = ap.parse_args()
    if a.cmd == "table":
        print(table(a.path))
        return 0
    global SHARE
    SHARE = a.share
    only = set(filter(None, a.only.split(",")))
    with open(a.out, "a") as f:
        for sp in served_specs(a.cpus):
            if only and sp.name not in only:
                continue
            row = measure_served(sp, a.cpus, a.settle)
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
        for name, image, probe in EMBEDDED:
            if only and name not in only:
                continue
            row = measure_embedded(name, image, probe, a.cpus)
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
