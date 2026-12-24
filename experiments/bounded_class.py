"""The durability classes of the text search, time series and vector lane kits (design 3.0 and 6.6, #353 and #354).

Two classes are registered. `bounded` is the class of every timed write: no sync on the commit path, the engine or the operating system flushes in
the background, the flush interval 1 s or less wherever the engine has one. `strict` (an acknowledged commit is on stable storage before it is
acknowledged) is the check cell, one small cell per write lane family, run solo at the small size beside its `@bounded` twin. An engine with no setting that loosens the commit
(DuckDB, LadybugDB, Neo4j, Chroma, Qdrant) has only its one cell, flagged `stricter`. An engine whose class cannot be reached (LanceDB) is flagged
`class unreachable`. A read-only cell commits nothing and has no class (`-`); its engine is still opened in the default class.

`ROWS` holds the cells of the two tables of section 6.6 of `docs/next-design.md` for the engines of these kits, generated from that page and never typed.
`test_bounded_class.py` parses the page again and fails when one cell differs, so a change of 6.6 is a change here. Nothing in it says that two engines are
equal in durability: the class is comparable, not identical.
"""

import json
import os
import shutil
import subprocess
import sys

BOUNDED, STRICT, NO_CLASS = "bounded", "strict", "-"
CLASSES = (BOUNDED, STRICT)
DEFAULT_CLASS = BOUNDED
FLAGS = {"none": None, "stricter than the class": "stricter", "class unreachable": "class unreachable"}
# the check at a class (design 3.0): durability calls per commit in a short untimed pass of the same operations
BOUNDED_MAX_PER_COMMIT = 0.25  # "well under one": the counted bounded settings of the audit are 0.000 to 0.122
STRICT_MIN_PER_COMMIT = 1.0

# generated from docs/next-design.md section 6.6 (the two tables of the bounded section and the strict table)
ROWS = {
    "arcadedb": {
        "label": "ArcadeDB (embedded and served)",
        "bounded": "`arcadedb.txWalFlush=0`, set explicitly at process start (`ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, `ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`, `JAVA_OPTS` for the server); the engine sets 1 in `production` server mode when it is not set",
        "window": "OS writeback, no time bound (the settings page lists no flush interval)",
        "fits_1s": "no",
        "flag": "none",
        "strict": "`txWalFlush=1`, data-only sync at every commit",
    },
    "sqlite": {
        "label": "SQLite (also under sqlite-vec)",
        "bounded": "WAL, `synchronous=NORMAL`",
        "window": "until the next WAL checkpoint: 1,000 pages by default (`wal_autocheckpoint`), about 4 MB of WAL; no time bound at a low write rate",
        "fits_1s": "no",
        "flag": "none",
        "strict": "WAL, `synchronous=FULL`",
    },
    "humemdb": {
        "label": "HumemDB",
        "bounded": '`humemdb.connect(path, durability="relaxed")`: WAL with `synchronous=NORMAL`; stated in `report.py`, not read from an audit result, until the HumemDB audit runs',
        "window": "not verified (the page says the commits since the last sync of the log may be lost at a power cut or an operating system crash; no interval is stated and none was counted)",
        "fits_1s": "not verified",
        "flag": "none",
        "strict": '`durability="strict"`: WAL with `synchronous=FULL` (`fullfsync=ON` on macOS)',
    },
    "duckdb": {
        "label": "DuckDB",
        "bounded": "none: no relaxed setting",
        "window": "none: syncs at every commit",
        "fits_1s": "not applicable",
        "flag": "stricter than the class",
        "strict": "fsync at commit, not configurable",
    },
    "ladybugdb": {
        "label": "LadybugDB",
        "bounded": "none: no relaxed setting found",
        "window": "none: syncs at every commit",
        "fits_1s": "not applicable",
        "flag": "stricter than the class",
        "strict": "fsync at commit, not configurable",
    },
    "neo4j": {
        "label": "Neo4j",
        "bounded": "none: no relaxed setting found",
        "window": "none: syncs at every commit",
        "fits_1s": "not applicable",
        "flag": "stricter than the class",
        "strict": "fsync at commit, no setting found in `SHOW SETTINGS`",
    },
    "postgresql": {
        "label": "PostgreSQL (all variants)",
        "bounded": "`synchronous_commit=off`, `fsync=on`",
        "window": "600 ms (3 x `wal_writer_delay` of 200 ms, read back)",
        "fits_1s": "yes",
        "flag": "none",
        "strict": "`synchronous_commit=on`",
    },
    "timescaledb": {
        "label": "TimescaleDB",
        "bounded": "`synchronous_commit=off`, as PostgreSQL",
        "window": "600 ms (3 x `wal_writer_delay` of 200 ms, read back)",
        "fits_1s": "yes",
        "flag": "none",
        "strict": "`synchronous_commit=on`",
    },
    "mongodb": {
        "label": "MongoDB",
        "bounded": "write concern `{w: 1, j: false}`, `storage.journal.commitIntervalMs` 100",
        "window": "100 ms (journal synced every `commitIntervalMs`, also at 128 kB of buffered records and at a new journal file)",
        "fits_1s": "yes",
        "flag": "none",
        "strict": "`w=1, j=true`",
    },
    "surrealdb_embedded": {
        "label": "SurrealDB embedded",
        "bounded": "`sync=1s` on the store path (SurrealKV, SDK 3.0.0, core 4.0.0)",
        "window": "not verified (the `sync=<duration>` option of the 3.x and 4.x pages is a background flush at that interval; it was not counted for the embedded core)",
        "fits_1s": "not verified",
        "flag": "none",
        "strict": "`sync=every` on the store path",
    },
    "surrealdb_served": {
        "label": "SurrealDB served",
        "bounded": "RocksDB path option `sync=1s` (a duration; `never` is the counted variant)",
        "window": "1 s (documented: periodic background flush at the given interval); the duration form is not counted in the audit",
        "fits_1s": "yes",
        "flag": "none",
        "strict": "`sync=every`",
    },
    "arangodb": {
        "label": "ArangoDB",
        "bounded": "`waitForSync=false` (collection), `rocksdb.sync-interval` at its default",
        "window": "100 ms (`rocksdb.sync-interval`, read back)",
        "fits_1s": "yes",
        "flag": "none",
        "strict": "`waitForSync=true`",
    },
    "memgraph": {
        "label": "Memgraph",
        "bounded": "WAL on, `--storage-wal-file-flush-every-n-tx=100000` set explicitly",
        "window": "100,000 transactions (`--storage-wal-file-flush-every-n-tx`, read back), no time bound",
        "fits_1s": "no",
        "flag": "none",
        "strict": "flush every transaction",
    },
    "cratedb": {
        "label": "CrateDB",
        "bounded": "`translog.durability='ASYNC'`, `translog.sync_interval='1s'`",
        "window": "1 s (configured; the default is 5 s); the audit counted the 5 s interval, not 1 s",
        "fits_1s": "yes",
        "flag": "none",
        "strict": "translog `REQUEST`",
    },
    "elasticsearch": {
        "label": "Elasticsearch",
        "bounded": "`index.translog.durability=async`, `index.translog.sync_interval=1s`",
        "window": "1 s (configured; the default is 5 s, the minimum 100 ms); the audit counted the 5 s interval, not 1 s",
        "fits_1s": "yes",
        "flag": "none",
        "strict": "`index.translog.durability=request`",
    },
    "questdb": {
        "label": "QuestDB",
        "bounded": "`cairo.commit.mode=nosync` (the vendor default; `async` is not counted)",
        "window": "OS writeback, no time bound (documented: the operating system writes the data to the disk later)",
        "fits_1s": "no",
        "flag": "none",
        "strict": "`cairo.commit.mode=sync`",
    },
    "redis": {
        "label": "Redis",
        "bounded": "`appendonly yes`, `appendfsync everysec`",
        "window": "1 s (documented: 'you may lose 1 second of data')",
        "fits_1s": "yes",
        "flag": "none",
        "strict": "AOF `appendfsync always`",
    },
    "chroma": {
        "label": "Chroma",
        "bounded": "none: no relaxed setting exposed",
        "window": "none: syncs at every commit",
        "fits_1s": "not applicable",
        "flag": "stricter than the class",
        "strict": "fsync at commit, not configurable",
    },
    "lancedb": {
        "label": "LanceDB",
        "bounded": "none: class unreachable, unconfirmed",
        "window": "not verified (no sync at commit was counted; no documented background flush)",
        "fits_1s": "not verified",
        "flag": "class unreachable",
        "strict": "cannot reach strict",
    },
    "qdrant": {
        "label": "Qdrant",
        "bounded": "none: no relaxed setting found",
        "window": "none: about one sync per upsert",
        "fits_1s": "not applicable",
        "flag": "stricter than the class",
        "strict": "WAL appended at every acknowledged upsert (`wait=true`)",
    },
}


def check_class(cls):
    """The class an engine is opened in. Anything but the two registered classes is refused with the rule."""
    if cls not in CLASSES:
        raise ValueError(
            f"durability class {cls!r} is not registered: the classes of the next run are 'bounded' (every timed write) and 'strict' (the check cell), design 3.0"
        )
    return cls


def class_of_cell(cell_class):
    """The class an engine is opened in for a cell: the cell's class, or the default for a read-only cell (`-`)."""
    return DEFAULT_CLASS if cell_class in (None, NO_CLASS, "") else check_class(cell_class)


def row_of(key):
    if key not in ROWS:
        raise KeyError(f"{key!r} has no row in design 6.6 (known: {', '.join(ROWS)})")
    return ROWS[key]


def flag_of(key):
    """None, `stricter` or `class unreachable`, from the Flag column of 6.6. None for an engine that is not in 6.6 (`key` None)."""
    return None if key is None else FLAGS[row_of(key)["flag"]]


def has_check_cell(key):
    """The `strict` check cell exists for an engine that has a setting that loosens the commit. A `stricter` engine has only its one cell, and a
    `class unreachable` engine has no strict setting to name. An engine that is not in 6.6 (`key` None) gets the check cell: nothing says it is stricter."""
    return flag_of(key) is None


def setting_of(key, cls):
    """The setting the class asks of an engine, in the words of 6.6."""
    r = row_of(key)
    if cls == STRICT and flag_of(key) is None:
        return r["strict"]
    return r["bounded"]


def window_of(key, cls):
    """(loss window, within 1 s) at a class, in the words of 6.6. At `strict` the window is none."""
    r = row_of(key)
    if cls == STRICT and flag_of(key) is None:
        return "none: an acknowledged commit is synced before it is acknowledged", "yes"
    return r["window"], r["fits_1s"]


def row_fields(key, cls, readback):
    """What a row carries about its class, besides `durability_class`: the setting asked in the words of 6.6, the setting READ BACK from the running
    engine (never the one asked for), the loss window and whether it is within 1 s, and the engine's row of 6.6. The flag is added by the kit under its
    own key."""
    check_class(cls)
    window, fits = window_of(key, cls)
    return {
        "durability_setting": setting_of(key, cls),
        "durability_readback": readback,
        "loss_window": window,
        "loss_window_fits_1s": fits,
        "durability_design_row": row_of(key)["label"],
    }


def not_in_design(engine):
    """The fields of a row whose engine has no row in 6.6 (the page says `not verified`; nothing is borrowed from another engine)."""
    return {
        "durability_setting": "no row in design 6.6",
        "durability_readback": None,
        "loss_window": "not verified",
        "loss_window_fits_1s": "not verified",
        "durability_design_row": None,
        "durability_note": f"{engine} has no row in section 6.6 of the design",
    }


# the kits name one fact in two ways: those on this module and the table lanes say `durability_flag` and `loss_window_fits_1s`, key-value and lifecycle
# say `class_flag` and `window_within_1s`
FLAG_NAMES = ("durability_flag", "class_flag")
WITHIN_NAMES = ("loss_window_fits_1s", "window_within_1s")
DURABILITY_FIELDS = ("flag", "setting", "loss_window", "within_1s")
FLAG_TEXT = {
    "stricter": "stricter than the class"
}  # the page's words (design 3.0); the other flags are shown as written


# several lanes read back their whole `settings()`: these keys are memory, threads, build identity or prose and say nothing about durability. A list of
# what to hide, not of what to show, so that a durability key nobody listed is still printed
NOT_DURABILITY = frozenset(
    "class_flag heap heap_requested heap_max_bytes_read_back jvm_heap_max_mib pagecache memory_source memory_limit container_memory_gb cache_size "
    "wiredTigerCacheSizeGB maxmemory maxmemory-policy threads OMP_NUM_THREADS allocated_processors server.io-threads server.maximal-threads "
    "storage_engine replica_set replica_set_members index.refresh_interval hnsw.ef_search hnsw.iterative_scan hnsw.max_scan_tuples db_version "
    "sqlite_version members collections applied_by synchronous_legend via note".split()
)


def _as_text(value):
    if not isinstance(value, dict):
        return str(value)
    parts = []
    for k, v in value.items():
        if k in NOT_DURABILITY or k.startswith("arcadedb_") or k.endswith("_asked"):  # asked is not read back
            continue
        if not isinstance(v, dict):
            parts.append(f"{k}={v}")
        elif inner := _as_text(v):
            parts.append(f"{k}=({inner})")
    return ", ".join(parts)


def durability_of(rows):
    """What the rows of one cell say about its durability, for the verdict and from there the page: {flag, setting, loss_window, within_1s}. The
    setting is the one READ BACK, never the one asked for. A fact that no row carries is left out, and the page says `not recorded`."""
    out, empty = {}, False
    for row in rows:
        back = row.get("durability_readback")
        if back is not None and not (isinstance(back, dict) and "error" in back):
            if text := _as_text(back):
                out.setdefault("setting", text)
            else:
                empty = True
        if row.get("loss_window"):
            out.setdefault("loss_window", str(row["loss_window"]))
        for name in WITHIN_NAMES:
            if row.get(name):
                out.setdefault("within_1s", str(row[name]))
        flags = [row[name] for name in FLAG_NAMES if row.get(name)]
        if flags:
            out["flag"] = FLAG_TEXT.get(flags[0], flags[0])
        # key-value and text search leave the flag out of a row that has none, so a row with its loss window and no flag says `none`
        elif "durability_flag" in row or "loss_window" in row:
            out.setdefault("flag", "none")
    # DuckDB, LadybugDB and Neo4j read back no durability key because they have none to set: that is recorded, not missing
    if empty and out.get("flag") == FLAG_TEXT["stricter"]:
        out.setdefault("setting", "no setting to read back")
    return out


BLOCK_BEGIN = "<!-- BEGIN GENERATED: durability rows (experiments/bounded_class.py, from design 6.6) -->"
BLOCK_END = "<!-- END GENERATED: durability rows -->"


def generated_block(keys):
    """The table of a lane's registration: for each engine of its roster that has a row in 6.6, the `bounded` setting, the loss window, whether it is within 1 s,
    the `strict` setting of the check cell and the flag, in the words of 6.6. Written into the PREREG between two markers, and a test regenerates it, so it
    is never typed and cannot drift from the page."""
    lines = [
        BLOCK_BEGIN,
        "",
        "| Engine (design 6.6) | `bounded` setting (timed) | Loss window | Within 1 s | `strict` setting (check cell) | Flag |",
        "|---|---|---|---|---|---|",
    ]
    for k in keys:
        r = row_of(k)
        strict = r["strict"] if r["flag"] == "none" else "none: one cell only"
        lines.append(f"| {r['label']} | {r['bounded']} | {r['window']} | {r['fits_1s']} | {strict} | {r['flag']} |")
    lines += ["", BLOCK_END]
    return "\n".join(lines)


def splice(text, keys):
    """`text` with the generated block of `keys` between its markers (the markers must be there once)."""
    a, b = text.index(BLOCK_BEGIN), text.index(BLOCK_END) + len(BLOCK_END)
    return text[:a] + generated_block(keys) + text[b:]


def sync_check(cls, calls, commits, group_commit_shown=False):
    """The `fsync` count check of design 3.0, for one class. `calls` are durability system calls (fsync, fdatasync, msync and the like) counted in a short
    untimed pass of `commits` single-operation commits. At `bounded` the calls per commit must be well under one, or the setting did not take. At `strict`
    an engine with fewer calls than commits must show that it acknowledges after a shared sync (group commit), or it is not strict."""
    check_class(cls)
    per = calls / commits if commits else None
    if per is None:
        return {
            "class": cls,
            "status": "not run",
            "reason": "no commits were counted",
            "calls": calls,
            "commits": commits,
            "calls_per_commit": None,
        }
    if cls == BOUNDED:
        ok = per < BOUNDED_MAX_PER_COMMIT
        why = (
            ""
            if ok
            else f"{per:.3f} durability calls per commit is not well under one: the bounded setting did not take"
        )
    else:
        ok = per >= STRICT_MIN_PER_COMMIT or group_commit_shown
        why = "" if ok else f"{per:.3f} durability calls per commit and no group commit shown: not strict"
    return {
        "class": cls,
        "status": "ok" if ok else "failed",
        "reason": why,
        "calls": calls,
        "commits": commits,
        "calls_per_commit": round(per, 3),
    }


def sync_check_for(key, cls, calls, commits, group_commit_shown=False):
    """`sync_check` for one engine's row of 6.6. An engine flagged `stricter` cannot be turned down: its one cell runs at its only setting, so it is held to the
    strict rule (at least one call per commit) and the result says why. The others are held to the rule of the class they ran in."""
    if flag_of(key) == "stricter":
        res = sync_check(STRICT, calls, commits, group_commit_shown)
        res.update(
            {
                "class": cls,
                "rule": "stricter than the class: the engine syncs at every commit and has no setting that loosens the commit, so it is held to the strict rule",
            }
        )
        return res
    return sync_check(cls, calls, commits, group_commit_shown)


def count_sync_calls(child_code, commits, workdir, cpus="14,15"):
    """Count the durability calls of a short untimed pass: `child_code` (Python source) runs in a child under `strace -f` and must print one JSON line
    `{"t0": epoch seconds, "t1": epoch seconds}` around its `commits` single-statement autocommit writes. The parser and the window rule are those of
    the durability audit (`experiments/durability_audit/audit.py`). Returns {"calls", "commits", "tracer"}, or {"status": "not run", "reason"} when no
    tracer can run here. The tracer slows every call: the count is a count and never a timing."""
    import shutil

    if shutil.which("strace") is None:
        return {"status": "not run", "reason": "strace is not installed on this host"}
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(here, "durability_audit"))
    try:
        import audit
    finally:
        sys.path.pop(0)
    os.makedirs(workdir, exist_ok=True)
    log = os.path.join(workdir, "strace.log")
    argv = [
        "nice",
        "-n",
        "19",
        *(["taskset", "-c", cpus] if cpus and shutil.which("taskset") else []),
        "strace",
        "-f",
        "-ttt",
        "-y",
        "-qq",
        "-o",
        log,
        "-e",
        f"trace={audit.TRACE}",
        sys.executable,
        "-I",
        "-c",
        child_code,
    ]
    r = subprocess.run(argv, capture_output=True, text=True, timeout=900)
    window = None
    for line in r.stdout.splitlines():
        if line.startswith("{"):
            try:
                window = json.loads(line)
            except ValueError:
                pass
    if r.returncode or not window or not os.path.exists(log):
        return {"status": "not run", "reason": ("the traced child failed: " + (r.stderr or r.stdout)[-400:]).strip()}
    with open(log, errors="replace") as fh:
        summ = audit.summarize(fh, [("commits", window["t0"], window["t1"])])
    return {
        "calls": summ["commits"]["total_sync_calls"],
        "commits": commits,
        "counts": summ["commits"]["counts"],
        "tracer": "strace -f (experiments/durability_audit/audit.py parser)",
    }


def readback_classes(path, classes, make, open_engine, run_dir_of, only_class=""):
    """Untimed read-back of the classes of one engine, shared by the lane kits (#328 and #332 did it first): for each class the engine is built in it, opened with
    `open_engine(engine, run_dir)`, and asked for the setting it runs with (`settings_ok`: the setting read back from the running engine against the one the class asks, and
    `durability_fields`, the fields a write row carries). Writes `path` as {class: {applied, settings_ok, differs, row_fields}}. An engine that cannot be opened, or whose read-back
    cannot be taken, is a record with `settings_ok` false and its error. `only_class` reads one class and merges it into the file (an engine whose class is a process argument,
    such as ArcadeDB's JVM, reads one class per process). Returns 1 when any class read back differs from the class applied."""
    out = json.load(open(path)) if only_class and os.path.exists(path) else {}
    bad_any = False
    for cls in [c for c in classes if not only_class or c == only_class]:
        run_dir = run_dir_of(cls)
        eng = make(cls)
        try:
            open_engine(eng, run_dir)
            ok, bad = eng.settings_ok()
            fields = eng.durability_fields()
            out[cls] = {"applied": eng.durability, "settings_ok": bool(ok), "differs": bad, "row_fields": fields}
        except Exception as e:  # noqa: BLE001
            out[cls] = {
                "applied": cls,
                "settings_ok": False,
                "differs": {"error": f"{type(e).__name__}: {e}"[:400]},
                "row_fields": {},
            }
        finally:
            try:
                eng.close()
            except Exception:  # noqa: BLE001
                pass
            shutil.rmtree(run_dir, ignore_errors=True)
        r = out[cls]
        back = r["row_fields"].get("durability_readback") if r["settings_ok"] else None
        if (
            r["settings_ok"] and isinstance(back, dict) and "error" in back
        ):  # a read-back that could not be taken is a failed class, an empty one (a `stricter` engine) is not
            r["settings_ok"], r["differs"] = False, {"error": f"the read-back for the row failed: {back['error']}"}
        bad_any = bad_any or not r["settings_ok"] or r["applied"] != cls
        print(
            "readback",
            cls,
            "ok" if r["settings_ok"] else f"DIFFER {r['differs']}",
            r["row_fields"].get("durability_readback"),
        )
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    json.dump(out, open(path, "w"), indent=1, default=str)
    return 1 if bad_any else 0
