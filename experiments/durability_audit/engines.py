"""Registry of the audited engines (see audit.py for the README): the pinned image, how each server
is started inside the sandbox, and the variants (strict, the vendor default where it differs, bounded).

Pins are the repository's own (experiments/runner.py, build_images.sh, COMPARATORS.md at the commit of
the audit). A variant has: name, cls (strict, default or bounded), how (how the setting is applied), and
engine-specific start flags. `cmd(spec, variant)` is the command line INSIDE the sandbox.
"""


def _pg_start(bindir, port, flags, extra=()):
    return [
        f"{bindir}/postgres",
        "-D",
        "/data/db",
        "-c",
        "listen_addresses=127.0.0.1",
        "-c",
        f"port={port}",
        "-c",
        "unix_socket_directories=/tmp",
        *extra,
        *flags,
    ]


PG_VARIANTS = [
    {
        "name": "strict",
        "cls": "strict",
        "flags": ["-c", "synchronous_commit=on", "-c", "fsync=on"],
        "how": "server flag or postgresql.conf: synchronous_commit=on (the default) with fsync=on (the default)",
    },
    {
        "name": "bounded",
        "cls": "bounded",
        "flags": ["-c", "synchronous_commit=off"],
        "how": "server flag or postgresql.conf: synchronous_commit=off (the benchmark's bounded class)",
    },
]


def _neo4j_prep(base, variant):
    conf = base / "rootfs" / "var" / "lib" / "neo4j" / "conf" / "neo4j.conf"
    mine = [
        "server.default_listen_address",
        "server.http.listen_address",
        "server.bolt.listen_address",
        "server.https.enabled",
        "dbms.security.auth_enabled",
        "server.directories.data",
        "server.directories.logs",
        "server.memory.heap.initial_size",
        "server.memory.heap.max_size",
        "server.memory.pagecache.size",
    ]
    keep, skip = [], False
    for ln in conf.read_text().splitlines():
        if ln.startswith("#audit-begin"):
            skip = True
        if not skip and ln.split("=")[0].strip() not in mine:
            keep.append(ln)
        if ln.startswith("#audit-end"):
            skip = False
    keep += [
        "#audit-begin",
        "server.default_listen_address=127.0.0.1",
        "server.http.listen_address=127.0.0.1:17474",
        "server.bolt.listen_address=127.0.0.1:17687",
        "server.https.enabled=false",
        "dbms.security.auth_enabled=false",
        "server.directories.data=/data",
        "server.directories.logs=/logs",
        "server.memory.heap.initial_size=512m",
        "server.memory.heap.max_size=512m",
        "server.memory.pagecache.size=256m",
        "#audit-end",
    ]
    conf.write_text("\n".join(keep) + "\n")


_QDB = "/app/bin/java"
_QDB_OPTS = [
    "-Dquestdb.libs.dir=/app/lib/",
    "-ea",
    "-Dnoebug",
    "-XX:+UseParallelGC",
    "--sun-misc-unsafe-memory-access=allow",
    "--enable-native-access=io.questdb",
    "--add-opens=java.base/java.lang=io.questdb",
    "--add-opens=java.base/java.lang.reflect=io.questdb",
    "--add-opens=java.base/java.nio=io.questdb",
    "--add-opens=java.base/java.time.zone=io.questdb",
    "--add-exports=java.base/jdk.internal.vm=io.questdb",
    "-Xms512m",
    "-Xmx512m",
    "-Dout=/var/lib/questdb/conf/log.conf",
    "-m",
    "io.questdb/io.questdb.ServerMain",
    "-d",
    "/var/lib/questdb",
    "-f",
]

SERVERS = {
    "postgresql": {
        "image": "postgres@sha256:32f5fdbf4d27ebe0d4552313126a593400f40b21bff207e43617b2305838bce3",
        "version": "18.7",
        "uid": 999,
        "gid": 999,
        "port": 55432,
        "mounts": [("data", "/data")],
        "pkgs": ["psycopg[binary]==3.3.10"],
        "pre": lambda s, v: [["/usr/lib/postgresql/18/bin/initdb", "-D", "/data/db", "-A", "trust"]],
        "cmd": lambda s, v: _pg_start("/usr/lib/postgresql/18/bin", s["port"], v["flags"]),
        "variants": PG_VARIANTS,
    },
    "timescaledb": {
        "image": "timescale/timescaledb@sha256:af11314fa86e7b62287441aea87c24411999562c09126c90781104f57609b5de",
        "version": "2.32.3 on PostgreSQL 18",
        "uid": 70,
        "gid": 70,
        "port": 55433,
        "mounts": [("data", "/data")],
        "pkgs": ["psycopg[binary]==3.3.10"],
        "pre": lambda s, v: [["/usr/local/bin/initdb", "-D", "/data/db", "-A", "trust"]],
        "cmd": lambda s, v: _pg_start(
            "/usr/local/bin",
            s["port"],
            v["flags"],
            ["-c", "shared_preload_libraries=timescaledb", "-c", "timescaledb.telemetry_level=off"],
        ),
        "variants": PG_VARIANTS,
    },
    "mongodb": {
        "image": "mongo@sha256:d1abe5d5fdd87e8f4b69dc66cc7f969d56dc723de91cb17bb5a56ab428f06dd8",
        "version": "9.0.9",
        "uid": 999,
        "gid": 999,
        "port": 27018,
        "mounts": [("data", "/data/db")],
        "pkgs": ["pymongo==4.20.3"],
        "env": {"HOME": "/data/db", "GLIBC_TUNABLES": "glibc.pthread.rseq=0"},
        "cmd": lambda s, v: [
            "mongod",
            "--replSet",
            "rs0",
            "--bind_ip",
            "127.0.0.1",
            "--port",
            str(s["port"]),
            "--dbpath",
            "/data/db",
            "--wiredTigerCacheSizeGB",
            "1",
            "--nounixsocket",
        ],
        "variants": [
            {
                "name": "j_true",
                "cls": "strict",
                "how": "client write concern {w: 1, j: true} on each write (or the connection string option journal=true)",
            },
            {
                "name": "j_false",
                "cls": "bounded",
                "how": "client write concern {w: 1, j: false}: the benchmark's bounded class",
            },
            {
                "name": "default_rwc",
                "cls": "default",
                "how": "no write concern given: the cluster default (single-node replica set: w: majority)",
            },
        ],
    },
    "arangodb": {
        "image": "arangodb@sha256:93c1d1d36b7e6882f85b9b6fc4c48d2a724f25be4608d54497b481cfdaa56975",
        "version": "3.12.15",
        "uid": 0,
        "gid": 0,
        "port": 18529,
        "mounts": [("data", "/var/lib/arangodb3"), ("apps", "/var/lib/arangodb3-apps")],
        "pkgs": [],
        "env": {"GLIBCXX_FORCE_NEW": "1"},
        "cmd": lambda s, v: [
            "arangod",
            "--config",
            "/etc/arangodb3/arangod.conf",
            "--server.endpoint",
            f"tcp://127.0.0.1:{s['port']}",
            "--server.authentication",
            "false",
            "--log.foreground-tty",
            "false",
            "--server.storage-engine",
            "rocksdb",
        ],
        "variants": [
            {
                "name": "strict",
                "cls": "strict",
                "how": "collection property waitForSync=true (set at collection creation; also settable per request with ?waitForSync=true)",
            },
            {
                "name": "default",
                "cls": "default",
                "how": "collection property waitForSync=false (the default); RocksDB WAL synced by a background interval",
            },
        ],
    },
    "cratedb": {
        "image": "crate@sha256:978bd9be5585eef8dc11d29043c858278ef25fb0ec3b160c2c18bea0da9115b8",
        "version": "6.4.7 (the amd64 manifest of crate:6.4.7, digest 978bd9be)",
        "uid": 1000,
        "gid": 1000,
        "port": 14200,
        "cwd": "/data",
        "mounts": [("data", "/data")],
        "pkgs": [],
        "env": {
            "PATH": "/crate/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
            "CRATE_HEAP_SIZE": "512M",
            "JAVA_HOME": "/crate/jdk",
        },
        "cmd": lambda s, v: [
            "/crate/bin/crate",
            "-Cpath.data=/data/db",
            "-Cpath.logs=/data/logs",
            "-Cnetwork.host=127.0.0.1",
            f"-Chttp.port={s['port']}",
            "-Cpsql.port=15432",
            "-Ctransport.tcp.port=14300",
            "-Cdiscovery.type=single-node",
            "-Cnode.store.allow_mmap=false",
            "-Ccluster.name=audit",
        ],
        "variants": [
            {
                "name": "request",
                "cls": "strict",
                "how": "table setting translog.durability='REQUEST' (the default), in CREATE TABLE ... WITH (...) or ALTER TABLE ... SET (...)",
            },
            {
                "name": "async",
                "cls": "bounded",
                "how": "table setting translog.durability='ASYNC' with translog.sync_interval='5s'",
            },
        ],
    },
    "elasticsearch": {
        "image": "docker.elastic.co/elasticsearch/elasticsearch@sha256:ff159fe107068d95a96c377267b193194875e855fd488df289be80da1e8a2d3b",
        "version": "9.6.0",
        "uid": 1000,
        "gid": 1000,
        "port": 19200,
        "cwd": "/usr/share/elasticsearch",
        "mounts": [("data", "/esdata"), ("logs", "/eslogs")],
        "pkgs": [],
        "env": {
            "ES_JAVA_OPTS": "-Xms512m -Xmx512m",
            "ES_PATH_CONF": "/usr/share/elasticsearch/config",
            "PATH": "/usr/share/elasticsearch/bin:/usr/local/bin:/usr/bin:/bin",
        },
        "cmd": lambda s, v: [
            "/usr/share/elasticsearch/bin/elasticsearch",
            "-E",
            "discovery.type=single-node",
            "-E",
            "xpack.security.enabled=false",
            "-E",
            f"http.port={s['port']}",
            "-E",
            "network.host=127.0.0.1",
            "-E",
            "path.data=/esdata",
            "-E",
            "path.logs=/eslogs",
            "-E",
            "xpack.ml.enabled=false",
            "-E",
            "node.store.allow_mmap=false",
            "-E",
            "ingest.geoip.downloader.enabled=false",
        ],
        "variants": [
            {
                "name": "request",
                "cls": "strict",
                "how": "index setting index.translog.durability=request (the default)",
            },
            {
                "name": "async",
                "cls": "bounded",
                "how": "index settings index.translog.durability=async, index.translog.sync_interval=5s",
            },
        ],
    },
    "neo4j": {
        "image": "neo4j@sha256:1d3f7f7ac5e7786b674675fbc2868fab48c0468aa6a09c7f2948c99ea9c36699",
        "version": "2026.11.0 community",
        "uid": 7474,
        "gid": 7474,
        "port": 17474,
        "cwd": "/var/lib/neo4j",
        "mounts": [("data", "/data"), ("logs", "/logs")],
        "pkgs": [],
        "env": {
            "JAVA_HOME": "/opt/java/openjdk",
            "NEO4J_HOME": "/var/lib/neo4j",
            "PATH": "/var/lib/neo4j/bin:/opt/java/openjdk/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
        },
        "prep": _neo4j_prep,
        "cmd": lambda s, v: ["/var/lib/neo4j/bin/neo4j", "console"],
        "variants": [
            {
                "name": "default",
                "cls": "strict",
                "how": "no setting found: the transaction log is forced at commit by the engine (checked by count)",
            }
        ],
    },
    "memgraph": {
        "image": "memgraph/memgraph@sha256:c7478d1737edb77fa2b1fcd4e37e34a68f10272d0ec7d7f9aa92d0afc8e0be9f",
        "version": "3.14.0",
        "uid": 101,
        "gid": 103,
        "port": 17687,
        "cwd": "/usr/lib/memgraph",
        "mounts": [("data", "/var/lib/memgraph"), ("logs", "/var/log/memgraph")],
        "pkgs": ["neo4j==6.4.1"],
        "cmd": lambda s, v: [
            "/usr/lib/memgraph/memgraph",
            "--data-directory=/var/lib/memgraph",
            "--bolt-address=127.0.0.1",
            f"--bolt-port={s['port']}",
            "--log-file=",
            "--also-log-to-stderr=true",
            "--telemetry-enabled=false",
            *v["flags"],
        ],
        "variants": [
            {
                "name": "strict",
                "cls": "strict",
                "flags": ["--storage-wal-file-flush-every-n-tx=1"],
                "how": "flag --storage-wal-file-flush-every-n-tx=1 (or the same line in the config file)",
            },
            {
                "name": "default",
                "cls": "default",
                "flags": [],
                "how": "no flag: the engine default (100000 transactions per WAL flush)",
            },
        ],
    },
    "qdrant": {
        "image": "qdrant/qdrant@sha256:2cbc4543e574deb7df55e41eea0acfe577765ed5c3eebd850e9b6000466aeb23",
        "version": "1.20.4",
        "uid": 0,
        "gid": 0,
        "port": 16333,
        "cwd": "/qdrant",
        "mounts": [("data", "/data")],
        "pkgs": [],
        "env": {
            "QDRANT__SERVICE__HTTP_PORT": "16333",
            "QDRANT__SERVICE__GRPC_PORT": "16334",
            "QDRANT__SERVICE__HOST": "127.0.0.1",
            "QDRANT__STORAGE__STORAGE_PATH": "/data/storage",
            "QDRANT__STORAGE__SNAPSHOTS_PATH": "/data/snapshots",
            "QDRANT__TELEMETRY_DISABLED": "true",
        },
        "cmd": lambda s, v: ["/qdrant/qdrant", "--config-path", "/qdrant/config/production.yaml"],
        "variants": [
            {
                "name": "default",
                "cls": "strict",
                "how": "no durability setting: upsert with wait=true is the strongest acknowledgement the API has (checked by count)",
            }
        ],
    },
    "surrealdb_server": {
        "image": "surrealdb/surrealdb@sha256:22a0c49a4bdd77205f086cb824a39d18300186228e9e5c332a5023c0e11a0a53",
        "version": "4.1.0 (SurrealKV)",
        "uid": 0,
        "gid": 0,
        "port": 18000,
        "mounts": [("data", "/data")],
        "pkgs": [],
        "cmd": lambda s, v: [
            "/surreal",
            "start",
            "--bind",
            "127.0.0.1:18000",
            "--user",
            "root",
            "--pass",
            "root",
            "--log",
            "info",
            v["path"],
        ],
        "variants": [
            {
                "name": "sync_every",
                "cls": "strict",
                "path": "rocksdb:/data/db?sync=every",
                "how": "query option sync=every on the datastore path (rocksdb:/data/db?sync=every)",
            },
            {
                "name": "sync_never",
                "cls": "bounded",
                "path": "rocksdb:/data/db?sync=never",
                "how": "query option sync=never on the datastore path",
            },
            {"name": "default", "cls": "default", "path": "rocksdb:/data/db", "how": "no option on the datastore path"},
        ],
    },
    "questdb": {
        "image": "questdb/questdb@sha256:931af4156771ee2948ec2431988c3a93b257487d993f1b74771545c8dce5c23d",
        "version": "10.0.1",
        "uid": 10001,
        "gid": 10001,
        "port": 19000,
        "cwd": "/var/lib/questdb",
        "mounts": [("data", "/var/lib/questdb")],
        "pkgs": [],
        "env": {
            "QDB_HTTP_BIND_TO": "127.0.0.1:19000",
            "QDB_HTTP_MIN_NET_BIND_TO": "127.0.0.1:19003",
            "QDB_PG_NET_BIND_TO": "127.0.0.1:18812",
            "QDB_LINE_TCP_NET_BIND_TO": "127.0.0.1:19009",
            "QDB_LINE_UDP_ENABLED": "false",
            "QDB_TELEMETRY_ENABLED": "false",
            "PATH": "/app/bin:/usr/local/bin:/usr/bin:/bin",
        },
        "prep": None,
        "cmd": lambda s, v: [_QDB, *_QDB_OPTS],
        "env_variant": lambda v: {"QDB_CAIRO_COMMIT_MODE": v["mode"]},
        "variants": [
            {
                "name": "sync",
                "cls": "strict",
                "mode": "sync",
                "how": "server property cairo.commit.mode=sync (env QDB_CAIRO_COMMIT_MODE=sync)",
            },
            {"name": "nosync", "cls": "default", "mode": "nosync", "how": "cairo.commit.mode=nosync (the default)"},
        ],
    },
    "arcadedb_server": {
        "image": "arcadedata/arcadedb@sha256:49036720b1678b9c7a6dbf22fc34a812c8d7bed15508c22cbb02c0dddc0ca16a",
        "version": "26.8.1",
        "uid": 1000,
        "gid": 1000,
        "port": 12480,
        "cwd": "/home/arcadedb",
        "mounts": [("data", "/home/arcadedb/databases")],
        "pkgs": [],
        "env": {
            "JAVA_HOME": "/opt/java/openjdk",
            "PATH": "/opt/java/openjdk/bin:/usr/local/bin:/usr/bin:/bin",
            "ARCADEDB_OPTS_MEMORY": "-Xms1G -Xmx1G",
        },
        "env_variant": lambda v: {
            "JAVA_OPTS": f"-Darcadedb.server.rootPassword=playwithdata -Darcadedb.server.httpIncomingHost=127.0.0.1 -Darcadedb.server.httpIncomingPort=12480 -Darcadedb.txWalFlush={v['flush']}"
        },
        "cmd": lambda s, v: ["/home/arcadedb/bin/server.sh"],
        "variants": [
            {
                "name": "txWalFlush_1",
                "cls": "strict",
                "flush": "1",
                "how": "JVM property -Darcadedb.txWalFlush=1 (data-only sync of the WAL at commit)",
            },
            {
                "name": "txWalFlush_2",
                "cls": "strict",
                "flush": "2",
                "how": "JVM property -Darcadedb.txWalFlush=2 (WAL data and metadata sync at commit)",
            },
            {
                "name": "txWalFlush_0",
                "cls": "bounded",
                "flush": "0",
                "how": "JVM property -Darcadedb.txWalFlush=0 (no flush at commit)",
            },
        ],
    },
    "redis": {
        "image": "redis@sha256:13ad9044b4b2fd2abe4c5aad8c384b0504a71006fa33f023fc68998453a2eeca",
        "version": "8.10.2",
        "uid": 999,
        "gid": 999,
        "port": 16379,
        "cwd": "/data",
        "mounts": [("data", "/data")],
        "pkgs": [],
        "cmd": lambda s, v: [
            "/usr/local/bin/redis-server",
            "--port",
            str(s["port"]),
            "--bind",
            "127.0.0.1",
            "--protected-mode",
            "no",
            "--dir",
            "/data",
            *v["flags"],
        ],
        "variants": [
            {
                "name": "aof_always",
                "cls": "strict",
                "flags": ["--appendonly", "yes", "--appendfsync", "always"],
                "how": "config or flags: appendonly yes, appendfsync always",
            },
            {
                "name": "aof_everysec",
                "cls": "bounded",
                "flags": ["--appendonly", "yes", "--appendfsync", "everysec"],
                "how": "appendonly yes, appendfsync everysec",
            },
            {
                "name": "default",
                "cls": "default",
                "flags": [],
                "how": "no flag: appendonly no, RDB snapshots (the image default)",
            },
        ],
    },
}

EMBEDDED = {
    "arcadedb-jvm": {
        "version": "26.8.1, JVM in process (PyPI package arcadedb-embedded==26.8.1)",
        "pkgs": ["arcadedb-embedded==26.8.1"],
        "variants": [
            {
                "name": "txWalFlush_1",
                "cls": "strict",
                "how": "JVM argument -Darcadedb.txWalFlush=1 given to the bindings at database creation",
            },
            {"name": "txWalFlush_2", "cls": "strict", "how": "JVM argument -Darcadedb.txWalFlush=2"},
            {"name": "txWalFlush_0", "cls": "bounded", "how": "JVM argument -Darcadedb.txWalFlush=0"},
        ],
    },
    "sqlite": {
        "version": "the sqlite3 library of the uv Python 3.12 (see the readback)",
        "pkgs": [],
        "variants": [
            {"name": "strict", "cls": "strict", "how": "PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL"},
            {"name": "wal_extra", "cls": "strict", "how": "PRAGMA journal_mode=WAL; PRAGMA synchronous=EXTRA"},
            {"name": "bounded", "cls": "bounded", "how": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL"},
            {
                "name": "library_default",
                "cls": "default",
                "how": "no PRAGMA: journal_mode=DELETE, synchronous=FULL (the compiled defaults)",
            },
        ],
    },
    "sqlite_vec": {
        "version": "sqlite-vec 0.1.9",
        "pkgs": ["sqlite-vec==0.1.9"],
        "variants": [
            {
                "name": "strict",
                "cls": "strict",
                "how": "PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL (on the connection that loads sqlite-vec)",
            },
            {"name": "bounded", "cls": "bounded", "how": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL"},
        ],
    },
    "duckdb": {
        "version": "2.0.1",
        "pkgs": ["duckdb==2.0.1"],
        "variants": [
            {"name": "default", "cls": "strict", "how": "no setting exists: the default is the only configuration"}
        ],
    },
    "ladybug": {
        "version": "0.23.1",
        "pkgs": ["ladybug==0.23.1"],
        "variants": [
            {"name": "default", "cls": "strict", "how": "no setting found: the default is the only configuration"}
        ],
    },
    "chroma": {
        "version": "1.5.9",
        "pkgs": ["chromadb==1.5.9"],
        "variants": [
            {"name": "default", "cls": "strict", "how": "no setting exposed: the default is the only configuration"}
        ],
    },
    "lancedb": {
        "version": "0.39.0",
        "pkgs": ["lancedb==0.39.0"],
        "variants": [
            {"name": "default", "cls": "strict", "how": "no setting exposed: the default is the only configuration"}
        ],
    },
    "surrealdb_embedded": {
        "version": "SDK 2.0.0 (core 2.3.10), SurrealKV",
        "pkgs": ["surrealdb==2.0.0"],
        "variants": [
            {
                "name": "sync_data",
                "cls": "strict",
                "env": {"SURREAL_SYNC_DATA": "true"},
                "how": "environment variable SURREAL_SYNC_DATA=true before the datastore opens",
            },
            {"name": "default", "cls": "default", "env": {}, "how": "variable unset"},
        ],
    },
}
