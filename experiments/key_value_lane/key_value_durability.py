"""The durability class of the key-value lane (design 3.0 and 6.6): the default class `bounded` for every timed write, and the `strict` check cell.

`bounded` is the class of every timed write cell: no sync on the commit path, a background flush, an interval of 1 s or less where the engine has one. `strict` is
the check cell (workload A, solo, n=3, small size only): an acknowledged commit is on stable storage before the acknowledgement. An engine with no setting for a background flush
(DuckDB) runs its normal cells and is flagged `stricter`; it has only the one cell. Each engine's setting is explicit, is read back from the running engine onto the
row (`durability_class`, `durability_setting`, `durability_readback`), and the row carries the loss window of design 6.6 so that the page can build "Durability as
configured". The 6.6 text of an engine is `DESIGN_ROWS` below, generated from the design page and compared with it by a test; nothing is typed twice.
"""

CLASSES = ("bounded", "strict")
DEFAULT_CLASS = "bounded"
CHECK_CLASS = "strict"
CHECK_WORKLOAD = "A"  # YCSB workload A, the update-heavy mix: the lane's smallest write operation (design 3.0)
CHECK_REPS = 3  # the check cell runs solo, n=3, and is not part of the parallel pass (design 3.0)
STRICTER = "stricter"  # page text: `stricter than the class`
UNREACHABLE = "class unreachable"

# (design 6.6 engine name, `bounded` setting, loss window, window within 1 s, flag), copied from the first two generated tables of docs/next-design.md 6.6
DESIGN_ROWS = {
    "sqlite": (
        "SQLite (also under sqlite-vec)",
        "WAL, synchronous=NORMAL",
        "until the next WAL checkpoint: 1,000 pages by default (wal_autocheckpoint), about 4 MB of WAL; no time bound at a low write rate",
        "no",
        "none",
    ),
    "duckdb": (
        "DuckDB",
        "none: no relaxed setting",
        "none: syncs at every commit",
        "not applicable",
        "stricter than the class",
    ),
    "postgresql": (
        "PostgreSQL (all variants)",
        "synchronous_commit=off, fsync=on",
        "600 ms (3 x wal_writer_delay of 200 ms, read back)",
        "yes",
        "none",
    ),
    "mongodb": (
        "MongoDB",
        "write concern {w: 1, j: false}, storage.journal.commitIntervalMs 100",
        "100 ms (journal synced every commitIntervalMs, also at 128 kB of buffered records and at a new journal file)",
        "yes",
        "none",
    ),
    "surrealdb": (
        "SurrealDB served",
        "RocksDB path option sync=1s (a duration; never is the counted variant)",
        "1 s (documented: periodic background flush at the given interval); the duration form is not counted in the audit",
        "yes",
        "none",
    ),
    "surrealdb_embedded": (
        "SurrealDB embedded",
        "sync=1s on the store path (SurrealKV, SDK 3.0.0, core 4.0.0)",
        "not verified (the sync=<duration> option of the 3.x and 4.x pages is a background flush at that interval; it was not counted for the embedded core)",
        "not verified",
        "none",
    ),
    "arangodb": (
        "ArangoDB",
        "waitForSync=false (collection), rocksdb.sync-interval at its default",
        "100 ms (rocksdb.sync-interval, read back)",
        "yes",
        "none",
    ),
    "cratedb": (
        "CrateDB",
        "translog.durability='ASYNC', translog.sync_interval='1s'",
        "1 s (configured; the default is 5 s); the audit counted the 5 s interval, not 1 s",
        "yes",
        "none",
    ),
    "redis": (
        "Redis",
        "appendonly yes, appendfsync everysec",
        "1 s (documented: 'you may lose 1 second of data')",
        "yes",
        "none",
    ),
    "arcadedb": (
        "ArcadeDB (embedded and served)",
        "arcadedb.txWalFlush=0, set explicitly at process start (ARCADEDB_JVM_ARGS for arcadedb-jvm, ARCADEDB_NATIVE_ISOLATE_ARGS for arcadedb, JAVA_OPTS for the server); the engine sets 1 in production server mode when it is not set",
        "OS writeback, no time bound (the settings page lists no flush interval)",
        "no",
        "none",
    ),
}


# Per engine (the `backend` name of a row): the 6.6 row it follows, and for each class the setting text and the settings dict that the read-back must show.
# The read-back keys are those of the engine's own `settings()`. `humemdb` is not in the audit: its setting is the library's `durability` argument, whose two values
# are the strict (default) and the relaxed one; its window is that of SQLite's WAL mode, and the page says it is not read by the audit.
SPECS = {
    "sqlite": {
        "design": "sqlite",
        "bounded": ("WAL, synchronous=NORMAL", {"journal_mode": "WAL", "synchronous": "NORMAL"}),
        "strict": ("WAL, synchronous=FULL", {"journal_mode": "WAL", "synchronous": "FULL"}),
    },
    "duckdb": {
        "design": "duckdb",
        "flag": STRICTER,
        "bounded": ("none: no relaxed setting; syncs at every commit", {"fsync": "at commit"}),
        "strict": ("none: no relaxed setting; syncs at every commit", {"fsync": "at commit"}),
    },
    "redis": {
        "design": "redis",
        "bounded": ("appendonly yes, appendfsync everysec", {"appendonly": "yes", "appendfsync": "everysec"}),
        "strict": ("appendonly yes, appendfsync always", {"appendonly": "yes", "appendfsync": "always"}),
    },
    "postgresql": {
        "design": "postgresql",
        "bounded": (
            "synchronous_commit=off, fsync=on; wal_writer_delay at its 200 ms default, read back",
            {"synchronous_commit": "off", "fsync": "on", "wal_writer_delay": "200ms"},
        ),
        "strict": ("synchronous_commit=on, fsync=on", {"synchronous_commit": "on", "fsync": "on"}),
    },
    "mongodb": {
        "design": "mongodb",
        "bounded": (
            "write concern {w: 1, j: false}, journalCommitInterval 100 ms (set at the start of mongod, read back with getParameter)",
            {"write_concern_w": 1, "write_concern_j": False, "journalCommitInterval": 100},
        ),
        "strict": (
            "write concern {w: 1, j: true}, journalCommitInterval 100 ms",
            {"write_concern_w": 1, "write_concern_j": True, "journalCommitInterval": 100},
        ),
    },
    "surrealdb": {
        "design": "surrealdb",
        "bounded": (
            "RocksDB path option sync=1s (surreal start rocksdb:...?sync=1s); read back from the startup log",
            {"sync_mode": "background syncing on interval", "wal_flush_interval_ms": 1000},
        ),
        "strict": (
            "RocksDB path option sync=every (surreal start rocksdb:...?sync=every); read back from the startup log",
            {"sync_mode": "every transaction commit"},
        ),
    },
    "surrealdb_embedded": {
        "design": "surrealdb_embedded",
        "bounded": (
            "SurrealKV store path option sync=1s (surrealkv://...?sync=1s); read back from the path the store opened with",
            {"sync": "1s"},
        ),
        "strict": (
            "SurrealKV store path option sync=every (surrealkv://...?sync=every); read back from the path the store opened with",
            {"sync": "every"},
        ),
    },
    "arangodb": {
        "design": "arangodb",
        "bounded": (
            "collection property waitForSync=false, rocksdb.sync-interval at its default of 100 ms; read back from the collection and from /_admin/options",
            {"waitForSync": False, "rocksdb.sync-interval": 100},
        ),
        "strict": (
            "collection property waitForSync=true, rocksdb.sync-interval 100 ms; read back from the collection and from /_admin/options",
            {"waitForSync": True, "rocksdb.sync-interval": 100},
        ),
    },
    "cratedb": {
        "design": "cratedb",
        "bounded": (
            "translog.durability='ASYNC', translog.sync_interval='1s' on the table; read back from information_schema.tables",
            {"translog.durability": "ASYNC", "translog.sync_interval_ms": 1000},
        ),
        "strict": (
            "translog.durability='REQUEST' on the table; read back from information_schema.tables",
            {"translog.durability": "REQUEST"},
        ),
    },
    "humemdb": {
        "design": None,
        "bounded": (
            'humemdb.connect(path, durability="relaxed"); read back PRAGMA journal_mode and synchronous',
            {"journal_mode": "WAL", "synchronous": "NORMAL"},
        ),
        "strict": (
            'humemdb.connect(path, durability="strict") (the library default); read back PRAGMA journal_mode and synchronous',
            {"journal_mode": "WAL", "synchronous": "FULL"},
        ),
        "window": "as SQLite in WAL mode with synchronous=NORMAL (HumemDB sets it for `relaxed`); not read by the durability audit, so not verified",
        "fits_1s": "not verified",
    },
}
for _n, _how in (
    (
        "arcadedb",
        "arcadedb.txWalFlush={n} set at process start (JVM argument through ARCADEDB_NATIVE_ISOLATE_ARGS, native build)",
    ),
    (
        "arcadedb_jvm",
        "arcadedb.txWalFlush={n} set at process start (JVM argument through ARCADEDB_JVM_ARGS, arcadedb-jvm)",
    ),
    ("arcadedb_server", "arcadedb.txWalFlush={n} set at process start (JAVA_OPTS of the server container)"),
    (
        "arcadedb_server_native",
        "arcadedb.txWalFlush={n} set at process start (a `-D` argument of the native server executable, which has no JAVA_OPTS)",
    ),
):
    SPECS[_n] = {
        "design": "arcadedb",
        "bounded": (_how.format(n=0), {"txWalFlush": 0}),
        "strict": (_how.format(n=1), {"txWalFlush": 1}),
    }
ALIASES = {"duckdb_threads": "duckdb"}  # a row set of the same engine: same class, same flag


def spec_of(name):
    return SPECS.get(ALIASES.get(name, name))


def require_class(klass):
    """The registered classes are `bounded` and `strict`; any other value is an error that names the fix."""
    if klass not in CLASSES:
        raise ValueError(
            f"durability class {klass!r} is not registered: the classes are {', '.join(CLASSES)} (design 3.0); pass one of them, or leave the option out for {DEFAULT_CLASS!r}"
        )
    return klass


def init_engine(eng, cpus, mem_gb, durability):
    """What the base `table_engines.Engine.__init__` sets, with this lane's own class check (the lane does not depend on what the table lanes register)."""
    eng.cpus, eng.mem_gb, eng.durability = cpus, mem_gb, require_class(durability)
    eng.cx = None
    eng.extra = {}


def class_flag(name):
    s = spec_of(name)
    return s.get("flag") if s else None


def classes_of(name):
    """The cells an engine has per write workload: both classes, or only `bounded` for an engine flagged `stricter` or `class unreachable` (it has the one cell)."""
    return (DEFAULT_CLASS,) if class_flag(name) else CLASSES


def check_clients(clients):
    """The check cell runs at the smallest registered client count: one client, so that no group commit shares a sync between clients."""
    return min(clients)


def expectation(name, klass):
    """The settings dict that the read-back must show for this engine at this class."""
    return dict(spec_of(name)[require_class(klass)][1])


def setting_text(name, klass):
    return spec_of(name)[require_class(klass)][0]


def design_row(name):
    s = spec_of(name)
    return DESIGN_ROWS[s["design"]] if s and s.get("design") else None


def window_of(name):
    """(loss window text, within 1 s) from design 6.6, or the engine's own entry where it is not in the audit."""
    r = design_row(name)
    if r:
        return r[2], r[3]
    s = spec_of(name) or {}
    return s.get("window", "not verified"), s.get("fits_1s", "not verified")


def row_fields(name, klass, readback):
    """What a row says about durability beyond its `durability_class` (which is the cell's: `-` for a read-only cell, never overwritten here): the setting, the read-back, the
    loss window, whether it is within 1 s, and the flag (design 3.0, "What the page shows")."""
    window, fits = window_of(name)
    if klass == CHECK_CLASS and not class_flag(name):
        window, fits = "none: an acknowledged commit is on stable storage before the acknowledgement", "not applicable"
    out = {
        "durability_setting": setting_text(name, klass),
        "durability_readback": readback,
        "loss_window": window,
        "window_within_1s": fits,
    }
    flag = class_flag(name)
    if flag:
        out["class_flag"] = flag
    return out


def judge_sync_count(klass, calls, commits, group_commit=False):
    """The check of design 3.0 on a short untimed pass: calls of `fsync` and `fdatasync` against commits. At `bounded` the calls per commit must be well under one (the
    setting took effect); at `strict` they must be at least one, or fewer only when the row shows the engine acknowledges after a shared sync (group commit).
    Returns (ok, text)."""
    require_class(klass)
    if commits <= 0:
        return False, "no commit was counted"
    per = calls / commits
    if klass == "bounded":
        ok = per < BOUNDED_MAX_PER_COMMIT
        return ok, f"{per:.3f} sync calls per commit at bounded" + (
            "" if ok else f": not well under one (limit {BOUNDED_MAX_PER_COMMIT}); the setting did not take"
        )
    ok = per >= 1.0 or group_commit
    return ok, f"{per:.3f} sync calls per commit at strict" + (
        "" if ok else ": fewer than one per commit and no group commit shown; the engine is not strict"
    )


BOUNDED_MAX_PER_COMMIT = 0.25  # "well under one": the audit's bounded counts are 0.000 to 0.020 (design 6.6), Elasticsearch's 0.122 at the 5 s interval is the highest

ARCADE_TX_WAL_FLUSH = {
    "bounded": 0,
    "strict": 1,
}  # `arcadedb.txWalFlush`: 0 no flush at commit, 1 data-only sync at commit (design 6.6)
HUMEMDB_DURABILITY = {"bounded": "relaxed", "strict": "strict"}  # the `durability` argument of `humemdb.connect`
