#!/usr/bin/env python3
"""Shared metrics helpers for the benchmark lanes.

Stdlib-only (so every backend image can import it): latency summary stats,
on-disk size, a raw-latency sidecar dump, and a small timing context manager.
"""

import os
import sys
import time

# WHERE A CELL'S DATABASE LIVES (#180). Every embedded cell builds its database, and every comparator its file or directory, under one directory read
# once here from BENCH_WORKDIR. The default is /tmp, so a container run and every published row are unchanged. A hand run on a host that mounts /tmp
# in memory sets BENCH_WORKDIR to a directory on disk, and two runs that need to coexist set two. Lane scripts build a path with `workdir_path(name)`;
# test_workdir.py fails when one names a literal /tmp/ path.
WORKDIR = os.path.abspath(os.environ.get("BENCH_WORKDIR", "").strip() or "/tmp")


def workdir_path(name):
    """`name` (a file or directory name, no slash at the start) under the cell workdir."""
    return os.path.join(WORKDIR, name)


# THE INSTRUMENT VERSION. Rows measured under different query sets, timers, or
# durability settings cannot share a table, so every row names the instrument
# it was measured with and make_paper_tables refuses to mix them within a
# table (DECISIONS #84). The default instrument is "2026-11"; "2026-12" (exact peak,
# settled disk and the sampled breakdown per phase, #352) is measured only when
# BENCH_INSTRUMENT=2026-12 is exported, and every line of it is gated with
# `instrument_at_least("2026-12")`. Rows
# stamped "2026-10" (and the September rows without the field) belong to the
# retired instruments and are never produced again (DECISIONS #196). The stamp and
# the selector stay, so a later instrument is added to INSTRUMENTS and gated with
# `instrument_at_least`, never with the env. A BENCH_INSTRUMENT other than a member
# of INSTRUMENTS is refused, so a launcher that still exports an old value fails
# at import instead of measuring something else under the new stamp.
INSTRUMENTS = ("2026-11", "2026-12")
INSTRUMENT = os.environ.get("BENCH_INSTRUMENT", "2026-11")
if INSTRUMENT not in INSTRUMENTS:
    raise SystemExit(
        f"BENCH_INSTRUMENT={INSTRUMENT!r}: this harness measures only {', '.join(INSTRUMENTS)} "
        "(the 2026-10 and September instruments are retired, DECISIONS #196). Unset it, or set it to the instrument above."
    )


def instrument_at_least(version):
    """True when the instrument being measured is `version` or later (the ids sort as text)."""
    if version not in INSTRUMENTS:
        raise ValueError(f"unknown instrument {version!r}")
    return INSTRUMENT >= version


# THE JPYPE VERSION THE CAMPAIGN MEASURES (CAMPAIGN 7 row 73). The embedded
# ArcadeDB arms cross from Python into the JVM through JPype, so its per-call
# cost is part of every embedded number: a laptop A/B of JPype 1.7.1 against its
# master (240 commits ahead, unreleased) moved raw call costs by 15 to 25
# percent and removed a leak of one Python object per boxed number returned
# from Java. The wheel declares `jpype1>=1.5.0` with no upper bound, so an image
# built on the day of the next release would have changed the instrument in the
# middle of a run and split its rows. Dockerfile.bench installs
# `jpype1==${JPYPE_VERSION}` with this default; make_2611_stages.py --check
# refuses a Dockerfile whose default is not this constant, and every stage
# refuses an image or a repo venv that runs another one.
# 1.8.1 since 2026-12-23 (humemai/mmdbbench#788): moved between passes, so no pass is split.
JPYPE_PIN = "1.8.1"


def jvm_fields():
    """The JVM THIS process started, as the JVM itself reports it: {"jvm_input_args": ..., "jvm_java_version": ...}.

    `jvm_input_args` is the command line the running JVM received, space-joined, from
    `ManagementFactory.getRuntimeMXBean().getInputArguments()` (the -D settings, -X flags, --add-modules and
    --add-opens the bindings and this harness passed), not the arguments the harness meant to pass.
    `jvm_java_version` is `System.getProperty("java.version")` of that JVM. The JVM counterpart of
    `native_isolate_args`: both are None when the process runs no JVM (a comparator arm, a served ArcadeDB
    client, the native build, or a JVM not started yet, so stamp it after the arm has run). Never imports JPype
    or starts a JVM, so asking cannot change what ran. A JVM that cannot be asked records "unreadable (...)",
    never a guess, and never stops the cell.
    """
    out = {"jvm_input_args": None, "jvm_java_version": None}
    mod = sys.modules.get("jpype")
    try:
        if mod is None or not mod.isJVMStarted():
            return out
        bean = mod.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean()
        out["jvm_input_args"] = " ".join(str(a) for a in bean.getInputArguments())
        out["jvm_java_version"] = str(mod.JClass("java.lang.System").getProperty("java.version"))
    except Exception as e:
        out["jvm_input_args"] = out["jvm_java_version"] = f"unreadable ({e.__class__.__name__})"
    return out


# DECISIONS #81: the matched durability class is "relaxed" (a commit returns
# without waiting for the disk). An engine that cannot be relaxed declares a
# `durability` string starting with this prefix and is the named exception on
# its tables; fairness_check F8 refuses anything else.
STRICT_PREFIX = "fsync at commit"

# A THIRD ANSWER: an engine whose behaviour at commit could not be
# established carries this mark rather than a class, and fairness_check refuses
# it on any backend not named as an exception. None is named since BUGS F165
# (SurrealDB served, the one engine that carried it, has a setting after all).
UNVERIFIED_MARK = "not verified"


# WHAT A DURABILITY STRING MEANS, read from the string itself. Since #90 a row
# also carries an explicit `durability_class` field, which is what the CELL
# asked for; this classifies what the ENGINE reported, and fairness_check
# compares the two. A mismatch is a cell that asked for one setting and got
# another, which is the failure mode a flag the server ignores produces.
STRICT_MARKS = (
    "txWalFlush=2",
    "txWalFlush=1:",
    "synchronous=FULL",
    "j=true",
    "commit.mode=sync",
    "SURREAL_SYNC_DATA=true",  # the rows measured on SDK 2.0.0 (published before #501) carry this text
    "waitForSync=true",
    "synchronous_commit=on",
    # the colon keeps "=1:" from matching the relaxed "=100000"
    "flush-every-n-tx=1:",
    "appendfsync=always",
    "sync=every",
    "translog.durability=REQUEST",
)


def durability_class(text):
    """'relaxed', 'strict', 'unverified', or None when the row recorded nothing."""
    if not text:
        return None
    t = str(text)
    if UNVERIFIED_MARK in t:
        return "unverified"
    if t.startswith(STRICT_PREFIX) or any(m in t for m in STRICT_MARKS):
        return "strict"
    return "relaxed"


# HOW EVERY DEFAULT IN THE LANES' DURABILITY MAPS WAS CHECKED.
#
# DECISIONS #81 asks for the engine's own answer, not its reputation, and the
# string a lane writes onto a row is a published claim. Measured on the laptop
# on 2026-09-14 against the pinned images and wheels; a claim that could not be
# established says so in the string itself instead of asserting a class.
#
#   ArcadeDB    GlobalConfiguration.TX_WAL_FLUSH read out of the running
#               engine: default 0, current 0, "0 = no flush" (wheel 26.8.1).
#   SQLite      PRAGMA journal_mode and synchronous read back (wal, 1), and
#               strace: 50 commits -> 8 fsync, so a commit does not sync.
#   DuckDB      strace: 50 commits -> 55 fsync, one per commit; and
#               duckdb_settings() at 1.5.4 (the pin from DECISIONS #103d to 2026-10-23, 1.5.6 after)
#               offers no commit-sync knob at all, only checkpoint and
#               WAL-autocheckpoint thresholds. Hence "not configurable".
#   LadybugDB   strace: 50 auto-commit writes -> 56 fdatasync, one per
#               commit; ladybug 0.20.4's Database() takes no sync option.
#   PostgreSQL  read per row, not asserted: each adapter runs
#   family      SHOW synchronous_commit on connect and records the answer.
#   MongoDB     server 8.2.12 and 9.0.4 (read on both): getParameter
#               journalCommitInterval = 100 ms; the rest of this entry was read on 8.2.12 only (history, 9.0.4 not re-read):
#               the implicit default write concern is w:majority with
#               writeConcernMajorityJournalDefault true, which the timed
#               writes override with w=1, j=false.
#   ArangoDB    server 3.12.11 /_admin/options: database.wait-for-sync false,
#               rocksdb.use-fsync false, rocksdb.sync-interval 100 ms; a
#               freshly created collection reads back waitForSync false.
#   SurrealDB   embedded (SDK 2.0.0, core 2.3.10; historical, see the audit) strace A/B: with
#   embedded    SURREAL_SYNC_DATA unset, 6 fsync at both 50 and 250 commits;
#               with it true, 56 and 256. SDK 3.0.0 (core 4.0.0, humemai/mmdbbench#501):
#               the default syncs at every commit (212 fdatasync for 200 commits), the
#               variable has no effect, and the class is the store path option
#               `sync=1s` (25 calls in all) or `sync=every`.
#   SurrealDB   3.2.4 RocksDB: `sync=never|every|<interval>` on the storage
#   served      path (rocksdb:/path?sync=never). Its startup log prints the
#               mode at INFO; the default is "Sync mode: every transaction
#               commit" (BUGS F165: what this block said until 2026-10-02,
#               "no sync setting" and "not verified", came from searching the
#               SURREAL_* variable names; the setting is not one of them, and
#               every October serverlog carried the default's line). strace
#               on the laptop, 1,000 writes: one fdatasync per commit at the
#               default (5.3 ms each, wall clock), none at sync=never; a
#               read-only BEGIN/COMMIT also syncs. The runner reads the mode
#               back before the client starts (surreal_sync_mode).
#   Neo4j       2026.08.1 SHOW SETTINGS: no durability or sync setting exists
#               (the tx_log settings are buffer, preallocation, and rotation
#               only), so it cannot be relaxed; that it forces the log at
#               commit is Neo4j's documented behaviour, not measured here.
#               RE-MEASURED at the October pin (laptop, 2026-09-19), because
#               this claim names a version and the pin moved 2026.07.1 ->
#               2026.08.1. Unchanged: a SHOW SETTINGS filtered on
#               durab|sync|fsync|flush returns only the three
#               server.memory.pagecache.* entries, which are page-cache flush
#               knobs and not commit durability, and db.tx_log.* is still
#               exactly buffer.size, preallocate, rotation.retention_policy
#               and rotation.size.
#   LadybugDB   RE-MEASURED at 0.21.2 (laptop, 2026-10-02) after the move from
#               0.20.4: 56 fdatasync at 50 auto-commit writes and 256 at 250,
#               one per commit, as before.
#
# One string per engine, defined here, so two lanes cannot describe the same
# engine differently and a re-check lands in one place.
DURABILITY_ARCADEDB = "txWalFlush=0 (engine default): no flush at commit"
DURABILITY_SQLITE = "WAL, synchronous=NORMAL: synced at checkpoint, not at commit"
DURABILITY_MONGODB = "write concern w=1, j=false (journal flushed every 100 ms)"
DURABILITY_SURREAL_EMBEDDED = "SurrealKV, sync=1s on the store path: background flush, no sync at commit"
DURABILITY_SURREAL_SERVER = "RocksDB, sync=never: no sync at commit (the OS flushes)"
DURABILITY_PG_OFF = "synchronous_commit=off"
# Defined here, not in arango_common, so at_class() can map it like every other
# engine's; arango_common re-exports this name as its DURABILITY.
DURABILITY_ARANGO = "waitForSync=false (default); RocksDB WAL synced every 100 ms"
DURABILITY_REDIS = "appendonly=no, RDB save '3600 1 300 100 60 10000' (image default): nothing is synced at commit"

# ---------------------------------------------------------------------------
# BOTH DURABILITY SETTINGS, ON THE WRITES (DECISIONS #90, superseding the
# single-setting half of #81).
#
# "Every timed write operation runs twice, once with each setting: the six
# document operations, the three graph writes, and the cross-model
# transaction. Bulk ingest stays at one setting, because an fsync per batch at
# ten million vectors is hours and teaches nothing the write cells do not.
# Reads are untouched."
#
# Most engines cannot switch this per operation -- ArcadeDB's txWalFlush is per
# database, SurrealDB's is a server flag -- so this is an AXIS on
# the cell, not two measurements inside one: runner.py takes --durability, the
# class reaches the lane as BENCH_DURABILITY, and the row records
# `durability_class` beside the `durability` string the engine itself reports.
# `durability_class` is part of the canonical key, so a strict cell cannot
# shadow the relaxed one it sits beside.
CLASS_RELAXED = "relaxed"
CLASS_STRICT = "strict"
DURABILITY_CLASS = os.environ.get("BENCH_DURABILITY", CLASS_RELAXED).strip() or CLASS_RELAXED
if DURABILITY_CLASS not in (CLASS_RELAXED, CLASS_STRICT):
    raise SystemExit(f"BENCH_DURABILITY must be 'relaxed' or 'strict', not {DURABILITY_CLASS!r}")

# ARCADEDB'S STRICT CLASS IS txWalFlush=1 FROM THE 26.10.1 MEASUREMENT (CAMPAIGN section 7 row 5, the user's decision of
# 2026-10-04). `2` is FileChannel.force(true), the log's data AND metadata at every commit, one fsync; SQLite's FULL in WAL
# mode is one fdatasync, which is `1` (force(false)). Upstream's own transactions documentation (concepts/transactions.adoc,
# docs commit c52695ba66) calls `1` "Safe against power loss. Recommended for production." and says `2` has "No additional
# recovery value over `1`", with no measurable difference in performance; the server's production mode defaults to 1. So 1 is
# the setting matched BY EFFECT to SQLite's, not the flattering choice the knob-free-for-them rule guards against. The October
# rows were measured at 2 and say so (DURABILITY_ARCADEDB_STRICT_FULL_SYNC); the page keeps the sentence that names the change
# for as long as such a row stands behind a table (export_web._ARCADEDB_FULL_SYNC).
ARCADE_STRICT_TX_WAL_FLUSH = 1
DURABILITY_ARCADEDB_STRICT = "txWalFlush=1: the WAL is flushed with a data-only sync (fdatasync) at every commit"
DURABILITY_SQLITE_STRICT = "WAL, synchronous=FULL: synced at every commit"
DURABILITY_MONGODB_STRICT = "write concern w=1, j=true (the journal is synced before the ack)"
DURABILITY_SURREAL_EMBEDDED_STRICT = "SurrealKV, sync=every on the store path: sync at commit"
DURABILITY_SURREAL_SERVER_STRICT = "RocksDB, sync=every (the engine default): synced at every commit"
DURABILITY_ARANGO_STRICT = "waitForSync=true: the commit waits for the WAL sync"
DURABILITY_PG_ON = "synchronous_commit=on"
DURABILITY_REDIS_STRICT = "appendonly=yes, appendfsync=always: the AOF is fdatasynced at every write"

# relaxed string -> strict string, for the engines that HAVE the knob.
STRICT_OF = {
    DURABILITY_ARCADEDB: DURABILITY_ARCADEDB_STRICT,
    DURABILITY_SQLITE: DURABILITY_SQLITE_STRICT,
    DURABILITY_MONGODB: DURABILITY_MONGODB_STRICT,
    DURABILITY_SURREAL_EMBEDDED: DURABILITY_SURREAL_EMBEDDED_STRICT,
    DURABILITY_SURREAL_SERVER: DURABILITY_SURREAL_SERVER_STRICT,
    DURABILITY_PG_OFF: DURABILITY_PG_ON,
    DURABILITY_ARANGO: DURABILITY_ARANGO_STRICT,
    DURABILITY_REDIS: DURABILITY_REDIS_STRICT,
}


def at_class(relaxed_string, cls=None):
    """The durability string this engine runs at the requested class.

    An engine with no knob returns its own string unchanged in both classes;
    `has_no_setting` is what tells a table to print one number and say so.
    """
    cls = cls or DURABILITY_CLASS
    if cls != CLASS_STRICT:
        return relaxed_string
    return STRICT_OF.get(relaxed_string, relaxed_string)


def arcade_jvm_args(base="", cls=None):
    """The embedded engine's JVM arguments with the durability flag appended.

    ArcadeDB's setting is a system property read at database open, so it is a
    JVM argument on this side and a JAVA_OPTS entry on the served side; the
    runner does the served half. txWalFlush=0 is the engine default and is
    passed EXPLICITLY at the relaxed class too, so the row's claim is a flag
    this process set rather than a default someone remembered.
    """
    flush = str(ARCADE_STRICT_TX_WAL_FLUSH) if (cls or DURABILITY_CLASS) == CLASS_STRICT else "0"
    arg = f"-Darcadedb.txWalFlush={flush}"
    ram = arcade_query_ram_opt()
    if ram:
        arg = f"{arg} {ram}"
    return f"{base} {arg}".strip() if base else arg


# THE QUERY HEAP BUDGET OVERRIDE (DECISIONS #175, CAMPAIGN section 7): OFF unless the environment asks. ArcadeDB 26.10.1 gives all the queries
# of a JVM one budget for their in-heap buffers (default half the heap). On a 12-core host a parallel GROUP BY with about 2M groups (TPC-H SF10
# top_parts) is refused at 16 GB. The repair stage for those cells sets the variable; every other run leaves it unset and runs the engine default,
# so a row that carries `arcadedb_query_max_heap_ram_mb` says the budget was raised and a row without it says it was not.
QUERY_RAM_ENV = "BENCH_ARCADE_QUERY_MAX_HEAP_RAM_MB"
QUERY_RAM_PROPERTY = "arcadedb.queryMaxHeapRAM"


def arcade_query_ram_mb():
    """The budget in MB the environment asks for, or None (the engine default). A value that is not a positive whole number ends the run:
    0 or a negative number DISABLES the budget in the engine, which is not what this override is for."""
    raw = os.environ.get(QUERY_RAM_ENV, "").strip()
    if not raw:
        return None
    try:
        n = int(raw)
    except ValueError:
        n = 0
    if n <= 0:
        raise SystemExit(
            f"{QUERY_RAM_ENV}={raw!r}: a positive number of MB is required (0 or a negative value would disable the engine's budget)"
        )
    return n


def arcade_query_ram_opt():
    n = arcade_query_ram_mb()
    return f"-D{QUERY_RAM_PROPERTY}={n}" if n else ""


def engine_database_settings(db):
    """{key: value} of the database-scoped settings the ENGINE reports for an open database, asked in SQL so it is one code path on both
    builds (the native package has no JPype): `SELECT settings FROM schema:database` lists every GlobalConfiguration entry of SCOPE.DATABASE
    with the value in force for that database (checked at engine e353330c5c, FetchFromSchemaDatabaseStep, and on the native wheel).
    JVM-scoped settings (arcadedb.queryMaxHeapRAM) are not in the list.
    """
    row = db.query("sql", "SELECT settings FROM schema:database").first()
    return {s["key"]: s["value"] for s in (row.get("settings") or [])}


def sqlite_synchronous(cls=None):
    return "FULL" if (cls or DURABILITY_CLASS) == CLASS_STRICT else "NORMAL"


def journal_ack(cls=None):
    """MongoDB's j, ArangoDB's waitForSync: True at the strict class."""
    return (cls or DURABILITY_CLASS) == CLASS_STRICT


def engine_backend():
    """ "native" or "jvm": the package this process loaded, else the build of the ArcadeDB server it talks to (BENCH_ARCADEDB_SERVER_BUILD, set by the runner on a served ArcadeDB arm's client), else None. Lanes that set engine_version by hand stamp it too."""
    try:
        import _arcadedb_import

        got = _arcadedb_import.loaded_backend()
    except Exception:
        got = None
    # A served ArcadeDB arm's client container never imports the package: the runner names the build of the SERVER it started (#222).
    return got or os.environ.get("BENCH_ARCADEDB_SERVER_BUILD", "").strip() or None


class timed:
    """`with timed() as t: ...` then read t.s (elapsed seconds)."""

    def __enter__(self):
        self._t0 = time.time()
        self.s = 0.0
        return self

    def __exit__(self, *exc):
        self.s = time.time() - self._t0
        return False


# ---------------------------------------------------------------------------
# RESULT EQUIVALENCE (DECISIONS #88).
#
# A benchmark that never checks the answer measures how fast an engine can be
# wrong. Until 2026-09-14 the only cross-engine correctness in this harness was
# recall against ground truth on the vector lanes and the torn-state comparison
# in the cross-model trial: every other lane recorded latency, throughput, and
# for a few queries a row count. An adapter that silently dropped a filter, a
# group, or a join condition would have shown up as a lead rather than as a bug.
#
# So every timed query whose answer is deterministic records a canonical digest
# of that answer on its row, plus a short readable sample so a disagreement can
# be READ rather than only detected, and equivalence_check.py refuses a table
# whose engines disagree at the same scale.
#
# Three rules that are not negotiable, because each of them is a way to make
# the check pass while proving nothing:
#
#   1. The digest is computed from the object the TIMED call returned, outside
#      the timed section. Re-running the query to digest it would digest a
#      second execution -- a different transaction, a different cache state,
#      and on a lane with writes a different database.
#   2. An engine that cannot express a query records
#      "unexpressible: <reason>", never a blank. Silence is indistinguishable
#      from agreement, and that is exactly the failure #88 was written after.
#   3. Normalisation is identical for every engine. Anything that varies with
#      the driver -- tuple versus dict, int versus double, a trailing space, a
#      timezone-aware datetime -- is normalised away BEFORE hashing, so a
#      digest mismatch means the ANSWERS differ and nothing else.

MISSING_TOKEN = "<missing>"
class _Missing:
    __slots__ = ()

    def __repr__(self):
        return MISSING_TOKEN


_MISSING = _Missing()


