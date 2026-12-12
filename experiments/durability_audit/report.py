#!/usr/bin/env python3
"""Render the measured table of docs/durability-audit.md from results/*.json (see audit.py for the README).

The figures in the doc are generated here, never typed: `python report.py --update ../../docs/durability-audit.md`
replaces the text between the two marker comments. Without --update it prints the table. `--update-design ../../docs/next-design.md`
does the same for the two `bounded` tables of section 6.6 of the design (settings and counts, loss windows), whose figures come from
results/*.json and kill_tests/*.json; the loss windows that no file holds are typed from the vendor page named in the row.
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BEGIN, END = "<!-- BEGIN GENERATED: measured table -->", "<!-- END GENERATED: measured table -->"
BBEGIN, BEND = "<!-- BEGIN GENERATED: bounded tables -->", "<!-- END GENERATED: bounded tables -->"


def load(results=HERE / "results"):
    rows = []
    for f in sorted(results.glob("*__*.json")):
        d = json.loads(f.read_text())
        rows.append(d)
    return rows


def top_file(d):
    files = d.get("windows", {}).get("commits", {}).get("synced_files", {})
    if files:
        p, c = next(iter(files.items()))
        return f"`{p}` {sum(c.values())}"
    df = d.get("windows", {}).get("commits", {}).get("dsync_files", {})
    if df:
        p, n = next(iter(df.items()))
        return f"`{p}` {n} (O_DSYNC writes)"
    return "none"


def table(rows):
    out = [
        "| Engine | Version | Variant | Class | Deployment | Calls per commit | Per call type | File with most calls | Reading |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for d in rows:
        if "error" in d:
            out.append(
                f"| {d['engine']} | {d['version_pinned']} | {d['variant']} | {d['class']} | {d['deployment']} | not measured | | | {d['error'][:90].replace('|', '/')} |"
            )
            continue
        c = d["windows"]["commits"]
        types = ", ".join(f"{k} {v}" for k, v in sorted(c["counts"].items())) or "none"
        if c["dsync_writes"]:
            types += f", O_DSYNC writes {c['dsync_writes']}"
        v = d["verdict"]
        out.append(
            f"| {d['engine']} | {d['version_pinned']} | {d['variant']} | {d['class']} | {d['deployment'].split(',')[0]} | "
            f"{d['calls_per_commit']:.3f} | {types} | {top_file(d)} | {v['reading']} (background {v['background_per_commit']:.3f}, after last commit {v['calls_in_the_2s_after_the_last_commit']}) |"
        )
    return "\n".join(out)


# One entry per roster engine: (result engine key, strict variant, default variant or None, setting, how it is set, read-back, flag, documentation).
# The setting texts are typed from the vendor documentation or the engine's own read-back; every ratio is generated from results/*.json.
DOC = [
    (
        "arangodb",
        "strict",
        "default",
        "collection property `waitForSync=true`",
        "set per collection at creation (`POST /_api/collection`), or per request `?waitForSync=true`",
        "`GET /_api/collection/<c>/properties`; `GET /_admin/options` for `rocksdb.sync-interval`",
        "reachable",
        "read this run (HTTP API page; its default is not stated there, the read-back gives `false`)",
    ),
    (
        "arcadedb-jvm",
        "txWalFlush_1",
        "txWalFlush_0",
        "JVM property `arcadedb.txWalFlush=1` (flush without metadata, `fdatasync`) or `2` (full flush, `fsync`)",
        "JVM argument at process start (`ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, `ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`); `ALTER DATABASE arcadedb.txWalFlush N` reads back at once but the open database does not change its syncing until it is closed and reopened (ArcadeData/arcadedb#15265)",
        "`SELECT settings FROM schema:database` (key `arcadedb.txWalFlush`, with its default 0 and description), read after a reopen and paired with the `fdatasync` count against commits: a read-back alone is not proof",
        "reachable",
        "the settings page fetched this run did not cover it; the engine's own description text comes back with the read-back",
    ),
    (
        "arcadedb_server",
        "txWalFlush_1",
        "txWalFlush_0",
        "JVM property `arcadedb.txWalFlush=1` (flush without metadata, `fdatasync`) or `2` (full flush, `fsync`)",
        "`-Darcadedb.txWalFlush=1` in `JAVA_OPTS` of the server at start",
        "`SELECT settings FROM schema:database` over the HTTP command endpoint",
        "reachable",
        "the settings page fetched this run did not cover it; the engine's own description text comes back with the read-back",
    ),
    (
        "cratedb",
        "request",
        None,
        "table setting `translog.durability='REQUEST'`",
        "`CREATE TABLE ... WITH (\"translog.durability\"='REQUEST')` or `ALTER TABLE ... SET (...)`",
        "`SELECT settings['translog'] FROM information_schema.tables`",
        "reachable (REQUEST is the default)",
        "read this run",
    ),
    (
        "duckdb",
        "default",
        None,
        "none exists",
        "not configurable",
        "`SELECT name, value FROM duckdb_settings()` shows no sync setting",
        "stricter by construction",
        "not read this run; the settings table was read back",
    ),
    (
        "elasticsearch",
        "request",
        None,
        "index setting `index.translog.durability=request`",
        "index settings at creation or `PUT /<index>/_settings`",
        "`GET /<index>/_settings?include_defaults=true&flat_settings=true`",
        "reachable (request is the default)",
        "read this run",
    ),
    (
        "lancedb",
        "default",
        None,
        "none exists",
        "not configurable",
        "none",
        "class unreachable",
        "search only: no page states whether the local writer syncs",
    ),
    (
        "ladybug",
        "default",
        None,
        "none found",
        "not configurable",
        "`CALL current_setting(...)` has no sync setting (see the JSON)",
        "stricter by construction",
        "not read this run",
    ),
    (
        "memgraph",
        "strict",
        "default",
        "flag `--storage-wal-file-flush-every-n-tx=1`",
        "command-line flag or the config file",
        "`SHOW CONFIG`",
        "reachable",
        "read this run",
    ),
    (
        "mongodb",
        "j_true",
        "default_rwc",
        "write concern `{w: 1, j: true}` (or `w: majority` with `writeConcernMajorityJournalDefault: true`)",
        "client write concern on each operation or the connection string",
        "`db.adminCommand({getDefaultRWConcern: 1})`, `rs.conf().writeConcernMajorityJournalDefault`, `serverStatus().wiredTiger.log`",
        "reachable",
        "read this run",
    ),
    (
        "neo4j",
        "default",
        None,
        "none found in `SHOW SETTINGS`",
        "not configurable",
        "`SHOW SETTINGS` (no key about flush)",
        "see the measured row",
        "read this run (the transaction-log page does not state when the log is forced)",
    ),
    (
        "postgresql",
        "strict",
        "bounded",
        "`synchronous_commit=on` with `fsync=on`",
        "`postgresql.conf` or `-c` flag; per session `SET`",
        "`SELECT current_setting('synchronous_commit')`",
        "reachable (on is the default; `bounded` is off)",
        "not read this run; the read-back was taken",
    ),
    (
        "qdrant",
        "default",
        None,
        "none found (`wal_config` sets only capacity)",
        "`wait=true` on the upsert is the strongest acknowledgement",
        "`GET /collections/<c>` shows `wal_config`",
        "no relaxed setting found",
        "page read this run does not cover fsync",
    ),
    (
        "questdb",
        "sync",
        "nosync",
        "server property `cairo.commit.mode=sync`",
        "`server.conf` or env `QDB_CAIRO_COMMIT_MODE`",
        "`SELECT * FROM (SHOW PARAMETERS)`",
        "reachable",
        "documentation host unreachable this run (DNS failure)",
    ),
    (
        "redis",
        "aof_always",
        "default",
        "`appendonly yes` with `appendfsync always`",
        "config file or `--appendonly yes --appendfsync always`",
        "`CONFIG GET appendfsync`, `INFO persistence`",
        "reachable",
        "read this run",
    ),
    (
        "sqlite",
        "strict",
        "library_default",
        "`PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL`",
        "per connection",
        "`PRAGMA journal_mode; PRAGMA synchronous`",
        "reachable",
        "not read this run; the PRAGMA read-back was taken",
    ),
    (
        "sqlite_vec",
        "strict",
        None,
        "the same two PRAGMAs on the connection that loads sqlite-vec",
        "per connection",
        "`PRAGMA synchronous`",
        "reachable",
        "not read this run",
    ),
    (
        "surrealdb_embedded",
        "sync_data",
        "default",
        "environment variable `SURREAL_SYNC_DATA=true`",
        "environment before the datastore opens",
        "none (environment only)",
        "reachable",
        "the 3.x CLI page read this run documents `?sync=every` on the path, not this variable (this is SDK 2.0.0, core 2.3.10)",
    ),
    (
        "surrealdb_server",
        "sync_every",
        "default",
        "datastore path option `sync=every`",
        "`surreal start rocksdb:/data/db?sync=every`",
        "the server's startup log",
        "reachable",
        "read this run",
    ),
    (
        "timescaledb",
        "strict",
        None,
        "`synchronous_commit=on` (PostgreSQL's; a hypertable adds none)",
        "as PostgreSQL",
        "`SELECT current_setting('synchronous_commit')`",
        "reachable",
        "not read this run",
    ),
    (
        "chroma",
        "default",
        None,
        "none exposed",
        "not configurable",
        "none",
        "stricter by construction",
        "not read this run",
    ),
]


def summary(rows):
    by = {(d["engine"], d["variant"]): d for d in rows}

    def cell(e, v):
        d = by.get((e, v))
        if d is None:
            return "not measured"
        if "error" in d:
            return "not measured: " + d["error"][:60].replace("|", "/")
        return f"{d['calls_per_commit']:.3f} ({v})"

    out = [
        "| Engine | Strict setting | How it is set | Read-back | Calls per commit, strict variant | Calls per commit, vendor default | Flag | Documentation |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for e, sv, dv, setting, how, rb, flag, docs in DOC:
        out.append(
            f"| {e} | {setting} | {how} | {rb} | {cell(e, sv)} | {cell(e, dv) if dv else 'same as strict or not applicable'} | {flag} | {docs} |"
        )
    return "\n".join(out)


# The `bounded` class (design 6.6). One entry per engine row of the design: (display name, (result engine, bounded variant) or None,
# bounded setting, read-back, window, fits one second, process kill, flag, source). A window or a kill text may be a function of
# (results by (engine, variant), kill tests by engine) so that its figure is read from the files; a plain string is typed from the page
# named in the source column, or is `not verified`. Nothing is typed that a file holds.
def _pg_window(engine):
    return lambda by, kills: _pg_window_of(by, engine)


def _pg_window_of(by, engine):
    r = by[(engine, "bounded")]["probe"]["readback"]
    assert r["wal_writer_delay"].endswith("ms") and r["synchronous_commit"] == "off"
    d = int(r["wal_writer_delay"][:-2])
    return f"{3 * d} ms (3 x `wal_writer_delay` of {d} ms, read back)"


def _arango_window(by, kills):
    return f"{by[('arangodb', 'default')]['probe']['readback']['rocksdb_options']['rocksdb.sync-interval']} ms (`rocksdb.sync-interval`, read back)"


def _memgraph_window(by, kills):
    n = int(by[("memgraph", "default")]["probe"]["readback"]["storage_wal_file_flush_every_n_tx"])
    return f"{n:,} transactions (`--storage-wal-file-flush-every-n-tx`, read back), no time bound"


def _kill(engine, survives):
    def f(by, kills):
        k = kills[engine]
        what = f"{k['lost']:,} of {k['acked']:,} acknowledged rows lost in one `kill -9` test ({k['engine']} {k['version'].split(' ')[0]}; the operating system stayed up)"
        return (survives + "; " if survives else "") + what

    return f


NOT_TESTED = "not tested; not verified"
NOT_COUNTED = (
    "not counted yet",
    "",
)  # an engine whose class is registered and whose audit variant has not been run (the audit runs on the benchmark cores)
BOUNDED = [
    (
        "ArcadeDB (embedded and served)",
        ("arcadedb-jvm", "txWalFlush_0"),
        "`arcadedb.txWalFlush=0`, set explicitly at process start (`ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, `ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`, `JAVA_OPTS` for the server); the engine sets 1 in `production` server mode when it is not set",
        "`SELECT settings FROM schema:database` (key `arcadedb.txWalFlush`), read after a reopen, plus the `fdatasync` count against commits: in the embedded engine `ALTER DATABASE arcadedb.txWalFlush N` reads back at once but takes effect only after the database is closed and reopened (ArcadeData/arcadedb#15265), so a read-back alone is not proof",
        "OS writeback, no time bound (the settings page lists no flush interval)",
        "no",
        NOT_TESTED,
        "",
        "[ArcadeDB settings](https://docs.arcadedb.com/arcadedb/reference/settings)",
    ),
    (
        "SQLite (also under sqlite-vec)",
        ("sqlite", "bounded"),
        "WAL, `synchronous=NORMAL`",
        "`PRAGMA journal_mode; PRAGMA synchronous`",
        "until the next WAL checkpoint: 1,000 pages by default (`wal_autocheckpoint`), about 4 MB of WAL; no time bound at a low write rate",
        "no",
        _kill("sqlite", "survives (documented: durable across application crashes)"),
        "",
        "[SQLite WAL](https://www.sqlite.org/wal.html), [pragmas](https://www.sqlite.org/pragma.html)",
    ),
    (
        "HumemDB",
        NOT_COUNTED,
        '`humemdb.connect(path, durability="relaxed")`: WAL with `synchronous=NORMAL`; stated in `report.py`, not read from an audit result, until the HumemDB audit runs',
        "`PRAGMA journal_mode; PRAGMA synchronous`",
        "not verified (the page says the commits since the last sync of the log may be lost at a power cut or an operating system crash; no interval is stated and none was counted)",
        "not verified",
        "survives a crash of the process (documented); not tested",
        "",
        "[HumemDB transactions, Durability](https://github.com/humemai/humemdb/blob/main/docs/transactions.md#durability)",
    ),
    (
        "DuckDB",
        None,
        "none: no relaxed setting",
        "`SELECT name, value FROM duckdb_settings()`",
        "none: syncs at every commit",
        "not applicable",
        "not applicable",
        "stricter than the class",
        "[durability audit](durability-audit.md)",
    ),
    (
        "LadybugDB",
        None,
        "none: no relaxed setting found",
        "`CALL current_setting(...)`",
        "none: syncs at every commit",
        "not applicable",
        "not applicable",
        "stricter than the class",
        "[durability audit](durability-audit.md)",
    ),
    (
        "Neo4j",
        None,
        "none: no relaxed setting found",
        "`SHOW SETTINGS`",
        "none: syncs at every commit",
        "not applicable",
        "not applicable",
        "stricter than the class",
        "[durability audit](durability-audit.md)",
    ),
    (
        "PostgreSQL (all variants)",
        ("postgresql", "bounded"),
        "`synchronous_commit=off`, `fsync=on`",
        "`SELECT current_setting('synchronous_commit'), current_setting('wal_writer_delay')`",
        _pg_window("postgresql"),
        "yes",
        _kill("postgresql", "loses the window (documented)"),
        "",
        "[PostgreSQL asynchronous commit](https://www.postgresql.org/docs/current/wal-async-commit.html)",
    ),
    (
        "TimescaleDB",
        ("timescaledb", "bounded"),
        "`synchronous_commit=off`, as PostgreSQL",
        "as PostgreSQL",
        _pg_window("timescaledb"),
        "yes",
        "as PostgreSQL (the same server)",
        "",
        "as PostgreSQL",
    ),
    (
        "MongoDB",
        ("mongodb", "j_false"),
        "write concern `{w: 1, j: false}`, `storage.journal.commitIntervalMs` 100",
        "`db.adminCommand({getCmdLineOpts: 1})`; the write concern of the collection handle",
        "100 ms (journal synced every `commitIntervalMs`, also at 128 kB of buffered records and at a new journal file)",
        "yes",
        "loses the window (documented: buffered journal records can be lost on a hard shutdown of `mongod`); not tested",
        "",
        "[MongoDB journaling](https://www.mongodb.com/docs/manual/core/journaling/), [configuration options](https://www.mongodb.com/docs/manual/reference/configuration-options/)",
    ),
    (
        "SurrealDB embedded",
        NOT_COUNTED,
        "`sync=1s` on the store path (SurrealKV, SDK 3.0.0, core 4.0.0)",
        "none (the path the store opened with)",
        "not verified (the `sync=<duration>` option of the 3.x and 4.x pages is a background flush at that interval; it was not counted for the embedded core)",
        "not verified",
        NOT_TESTED,
        "",
        "[SurrealDB start](https://surrealdb.com/docs/surrealdb/cli/start)",
    ),
    (
        "SurrealDB served",
        ("surrealdb_server", "sync_never"),
        "RocksDB path option `sync=1s` (a duration; `never` is the counted variant)",
        "the server's startup log line `Sync mode: ...`",
        "1 s (documented: periodic background flush at the given interval); the duration form is not counted in the audit",
        "yes",
        NOT_TESTED,
        "",
        "[SurrealDB start](https://surrealdb.com/docs/surrealdb/cli/start)",
    ),
    (
        "ArangoDB",
        ("arangodb", "default"),
        "`waitForSync=false` (collection), `rocksdb.sync-interval` at its default",
        "`GET /_api/collection/c/properties`; `GET /_admin/options`",
        _arango_window,
        "yes",
        NOT_TESTED,
        "",
        "[ArangoDB server options](https://docs.arango.ai/arangodb/stable/components/arangodb-server/options/)",
    ),
    (
        "Memgraph",
        ("memgraph", "default"),
        "WAL on, `--storage-wal-file-flush-every-n-tx=100000` set explicitly",
        "`SHOW CONFIG`",
        _memgraph_window,
        "no",
        NOT_TESTED,
        "",
        "[Memgraph configuration](https://memgraph.com/docs/database-management/configuration)",
    ),
    (
        "CrateDB",
        ("cratedb", "async"),
        "`translog.durability='ASYNC'`, `translog.sync_interval='1s'`",
        "`SELECT settings['translog'] FROM information_schema.tables WHERE table_name = 't'`",
        "1 s (configured; the default is 5 s); the audit counted the 5 s interval, not 1 s",
        "yes",
        "documented only as 'a failure'; not verified",
        "",
        "[CrateDB CREATE TABLE](https://docs.cratedb.com/projects/crate-reference/en/latest/sql/statements/create-table.html)",
    ),
    (
        "Elasticsearch",
        ("elasticsearch", "async"),
        "`index.translog.durability=async`, `index.translog.sync_interval=1s`",
        "`GET /i/_settings?include_defaults=true&flat_settings=true`",
        "1 s (configured; the default is 5 s, the minimum 100 ms); the audit counted the 5 s interval, not 1 s",
        "yes",
        "loses the window (documented: acknowledged writes since the last commit are discarded after a JVM crash); not tested",
        "",
        "[Elasticsearch translog](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)",
    ),
    (
        "QuestDB",
        ("questdb", "nosync"),
        "`cairo.commit.mode=nosync` (the vendor default; `async` is not counted)",
        "`SELECT * FROM (SHOW PARAMETERS) WHERE property_path LIKE 'cairo.commit%'`",
        "OS writeback, no time bound (documented: the operating system writes the data to the disk later)",
        "no",
        NOT_TESTED,
        "",
        "[QuestDB cairo settings](https://questdb.com/docs/configuration/cairo-engine/)",
    ),
    (
        "Redis",
        ("redis", "aof_everysec"),
        "`appendonly yes`, `appendfsync everysec`",
        "`CONFIG GET appendonly appendfsync`; `INFO persistence`",
        "1 s (documented: 'you may lose 1 second of data')",
        "yes",
        _kill("redis", ""),
        "",
        "[Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)",
    ),
    (
        "Chroma",
        None,
        "none: no relaxed setting exposed",
        "none",
        "none: syncs at every commit",
        "not applicable",
        "not applicable",
        "stricter than the class",
        "[durability audit](durability-audit.md)",
    ),
    (
        "LanceDB",
        None,
        "none: class unreachable, to be confirmed with its maintainers",
        "none",
        "not verified (no sync at commit was counted; no documented background flush)",
        "not verified",
        "not applicable",
        "class unreachable",
        "[durability audit](durability-audit.md)",
    ),
    (
        "Qdrant",
        None,
        "none: no relaxed setting found",
        "`GET /collections/c`",
        "none: about one sync per upsert",
        "not applicable",
        "not applicable",
        "stricter than the class",
        "[durability audit](durability-audit.md)",
    ),
]


COUNT_NOTE = {"CrateDB": ", at the 5 s default interval", "Elasticsearch": ", at the 5 s default interval"}


def load_kills(d=HERE / "kill_tests"):
    return {json.loads(f.read_text())["engine"]: json.loads(f.read_text()) for f in sorted(d.glob("*.json"))}


def _calls(by, key):
    if key is None:
        return "not applicable"
    if key == NOT_COUNTED:
        return "not counted yet"
    d = by.get(key)
    if d is None or "error" in d:
        return "not measured"
    return f"{d['calls_per_commit']:.3f} (`{key[1]}`)"


def bounded_tables(rows, kills):
    by = {(d["engine"], d["variant"]): d for d in rows}
    a = [
        "| Engine | `bounded` setting (timed) | Durability calls per commit, counted variant | Read-back |",
        "|---|---|---|---|",
    ]
    b = [
        "| Engine | Loss window | Fits 1 s | At a kill of the database process | Flag | Source |",
        "|---|---|---|---|---|---|",
    ]
    for name, key, setting, rb, window, fits, kill, flag, src in BOUNDED:
        w = window(by, kills) if callable(window) else window
        k = kill(by, kills) if callable(kill) else kill
        a.append(f"| {name} | {setting} | {_calls(by, key)}{COUNT_NOTE.get(name, '')} | {rb} |")
        b.append(f"| {name} | {w} | {fits} | {k} | {flag or 'none'} | {src} |")
    return "\n".join(a) + "\n\n" + "\n".join(b)


def update_block(path, begin, end, text):
    p = Path(path)
    s = p.read_text()
    assert s.count(begin) == 1 and s.count(end) == 1, "markers missing"
    head, rest = s.split(begin)
    _, tail = rest.split(end)
    p.write_text(head + begin + "\n\n" + text + "\n\n" + end + tail)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update")
    ap.add_argument("--update-design")
    a = ap.parse_args()
    rows = load()
    if a.update_design:
        update_block(a.update_design, BBEGIN, BEND, bounded_tables(rows, load_kills()))
        return 0
    t = "### Strict setting per engine\n\n" + summary(rows) + "\n\n### Every measured variant\n\n" + table(rows)
    if not a.update:
        print(t)
        return 0
    p = Path(a.update)
    s = p.read_text()
    assert s.count(BEGIN) == 1 and s.count(END) == 1, "markers missing"
    head, rest = s.split(BEGIN)
    _, tail = rest.split(END)
    p.write_text(head + BEGIN + "\n\n" + t + "\n\n" + END + tail)
    return 0


if __name__ == "__main__":
    sys.exit(main())
