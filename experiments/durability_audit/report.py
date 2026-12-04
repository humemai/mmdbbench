#!/usr/bin/env python3
"""Render the measured table of docs/durability-audit.md from results/*.json (see audit.py for the README).

The figures in the doc are generated here, never typed: `python report.py --update ../../docs/durability-audit.md`
replaces the text between the two marker comments. Without --update it prints the table.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BEGIN, END = "<!-- BEGIN GENERATED: measured table -->", "<!-- END GENERATED: measured table -->"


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
    out = ["| Engine | Version | Variant | Class | Deployment | Calls per commit | Per call type | File with most calls | Reading |",
           "|---|---|---|---|---|---|---|---|---|"]
    for d in rows:
        if "error" in d:
            out.append(f"| {d['engine']} | {d['version_pinned']} | {d['variant']} | {d['class']} | {d['deployment']} | not measured | | | {d['error'][:90].replace('|', '/')} |")
            continue
        c = d["windows"]["commits"]
        types = ", ".join(f"{k} {v}" for k, v in sorted(c["counts"].items())) or "none"
        if c["dsync_writes"]:
            types += f", O_DSYNC writes {c['dsync_writes']}"
        v = d["verdict"]
        out.append(f"| {d['engine']} | {d['version_pinned']} | {d['variant']} | {d['class']} | {d['deployment'].split(',')[0]} | "
                   f"{d['calls_per_commit']:.3f} | {types} | {top_file(d)} | {v['reading']} (background {v['background_per_commit']:.3f}, after last commit {v['calls_in_the_2s_after_the_last_commit']}) |")
    return "\n".join(out)


# One entry per roster engine: (result engine key, strict variant, default variant or None, setting, how it is set, read-back, flag, documentation).
# The setting texts are typed from the vendor documentation or the engine's own read-back; every ratio is generated from results/*.json.
DOC = [
    ("arangodb", "strict", "default", "collection property `waitForSync=true`", "set per collection at creation (`POST /_api/collection`), or per request `?waitForSync=true`", "`GET /_api/collection/<c>/properties`; `GET /_admin/options` for `rocksdb.sync-interval`", "reachable", "read this run (HTTP API page; its default is not stated there, the read-back gives `false`)"),
    ("arcadedb_embedded", "txWalFlush_1", "txWalFlush_0", "JVM property `arcadedb.txWalFlush=1` (flush without metadata, `fdatasync`) or `2` (full flush, `fsync`)", "JVM argument given to the bindings when the database is created; also settable per database", "`SELECT settings FROM schema:database` (key `arcadedb.txWalFlush`, with its default 0 and description)", "reachable", "the settings page fetched this run did not cover it; the engine's own description text comes back with the read-back"),
    ("arcadedb_server", "txWalFlush_1", "txWalFlush_0", "JVM property `arcadedb.txWalFlush=1` (flush without metadata, `fdatasync`) or `2` (full flush, `fsync`)", "`-Darcadedb.txWalFlush=1` in `JAVA_OPTS` of the server, or per database", "`SELECT settings FROM schema:database` over the HTTP command endpoint", "reachable", "the settings page fetched this run did not cover it; the engine's own description text comes back with the read-back"),
    ("cratedb", "request", None, "table setting `translog.durability='REQUEST'`", "`CREATE TABLE ... WITH (\"translog.durability\"='REQUEST')` or `ALTER TABLE ... SET (...)`", "`SELECT settings['translog'] FROM information_schema.tables`", "reachable (REQUEST is the default)", "read this run"),
    ("duckdb", "default", None, "none exists", "not configurable", "`SELECT name, value FROM duckdb_settings()` shows no sync setting", "stricter by construction", "not read this run; the settings table was read back"),
    ("elasticsearch", "request", None, "index setting `index.translog.durability=request`", "index settings at creation or `PUT /<index>/_settings`", "`GET /<index>/_settings?include_defaults=true&flat_settings=true`", "reachable (request is the default)", "read this run"),
    ("lancedb", "default", None, "none exists", "not configurable", "none", "class unreachable", "search only: no page states whether the local writer syncs"),
    ("ladybug", "default", None, "none found", "not configurable", "`CALL current_setting(...)` has no sync setting (see the JSON)", "stricter by construction", "not read this run"),
    ("memgraph", "strict", "default", "flag `--storage-wal-file-flush-every-n-tx=1`", "command-line flag or the config file", "`SHOW CONFIG`", "reachable", "read this run"),
    ("mongodb", "j_true", "default_rwc", "write concern `{w: 1, j: true}` (or `w: majority` with `writeConcernMajorityJournalDefault: true`)", "client write concern on each operation or the connection string", "`db.adminCommand({getDefaultRWConcern: 1})`, `rs.conf().writeConcernMajorityJournalDefault`, `serverStatus().wiredTiger.log`", "reachable", "read this run"),
    ("neo4j", "default", None, "none found in `SHOW SETTINGS`", "not configurable", "`SHOW SETTINGS` (no key about flush)", "see the measured row", "read this run (the transaction-log page does not state when the log is forced)"),
    ("postgresql", "strict", "relaxed", "`synchronous_commit=on` with `fsync=on`", "`postgresql.conf` or `-c` flag; per session `SET`", "`SELECT current_setting('synchronous_commit')`", "reachable (on is the default; the relaxed class is off)", "not read this run; the read-back was taken"),
    ("qdrant", "default", None, "none found (`wal_config` sets only capacity)", "`wait=true` on the upsert is the strongest acknowledgement", "`GET /collections/<c>` shows `wal_config`", "no relax setting found", "page read this run does not cover fsync"),
    ("questdb", "sync", "nosync", "server property `cairo.commit.mode=sync`", "`server.conf` or env `QDB_CAIRO_COMMIT_MODE`", "`SELECT * FROM (SHOW PARAMETERS)`", "reachable", "documentation host unreachable this run (DNS failure)"),
    ("redis", "aof_always", "default", "`appendonly yes` with `appendfsync always`", "config file or `--appendonly yes --appendfsync always`", "`CONFIG GET appendfsync`, `INFO persistence`", "reachable", "read this run"),
    ("sqlite", "strict", "library_default", "`PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL`", "per connection", "`PRAGMA journal_mode; PRAGMA synchronous`", "reachable", "not read this run; the PRAGMA read-back was taken"),
    ("sqlite_vec", "strict", None, "the same two PRAGMAs on the connection that loads sqlite-vec", "per connection", "`PRAGMA synchronous`", "reachable", "not read this run"),
    ("surrealdb_embedded", "sync_data", "default", "environment variable `SURREAL_SYNC_DATA=true`", "environment before the datastore opens", "none (environment only)", "reachable", "the 3.x CLI page read this run documents `?sync=every` on the path, not this variable (this is SDK 2.0.0, core 2.3.10)"),
    ("surrealdb_server", "sync_every", "default", "datastore path option `sync=every`", "`surreal start rocksdb:/data/db?sync=every`", "the server's startup log", "reachable", "read this run"),
    ("timescaledb", "strict", None, "`synchronous_commit=on` (PostgreSQL's; a hypertable adds none)", "as PostgreSQL", "`SELECT current_setting('synchronous_commit')`", "reachable", "not read this run"),
    ("chroma", "default", None, "none exposed", "not configurable", "none", "stricter by construction", "not read this run"),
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
    out = ["| Engine | Strict setting | How it is set | Read-back | Calls per commit, strict variant | Calls per commit, vendor default | Flag | Documentation |",
           "|---|---|---|---|---|---|---|---|"]
    for e, sv, dv, setting, how, rb, flag, docs in DOC:
        out.append(f"| {e} | {setting} | {how} | {rb} | {cell(e, sv)} | {cell(e, dv) if dv else 'same as strict or not applicable'} | {flag} | {docs} |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update")
    a = ap.parse_args()
    rows = load()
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
