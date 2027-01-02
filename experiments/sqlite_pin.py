"""The one SQLite every SQLite arm runs, and the one HumemDB carries (humemai/mmdbbench#796): the SQLite rows exist to show HumemDB's overhead, so both run the same library version.

HumemDB's wheel bundles its own SQLite (`humemdb.sqlite_version`). The stock `sqlite3` of a Python image or a `uv` Python has another one (3.46.1 in `python:3.12-slim`, 3.50.4 in the `uv` Python 3.12), and the version cannot be changed in either. The SQLite arms therefore import `sqlean`, the PyPI package `sqlean.py`, which is CPython's own `sqlite3` module (same C code, same Python API and call cost) compiled against a SQLite amalgamation of the version named in its own version number. The arms write `import sqlean as sqlite3`.

Moving to a later HumemDB means changing `VERSION` here to the SQLite that release carries and nothing else; `test_sqlite_pin.py` fails when the two differ, when the installed `sqlean.py` is not this version, and when the compile options differ in a way that is not listed in `COMPILE_OPTION_DIFFERENCES`.

    uv run --no-project --with sqlean.py==3.55.0 --with humemdb==0.13.0 python -I experiments/sqlite_pin.py   # print both builds' version and compile options
"""

VERSION = "3.55.0"  # the SQLite inside humemdb 0.13.0 (`humemdb.sqlite_version`)
PACKAGE_VERSION = (
    VERSION  # sqlean.py names the SQLite it is built against; a later build of the same SQLite appends its own number
)
REQUIREMENT = f"sqlean.py=={PACKAGE_VERSION}"

# `PRAGMA compile_options` of the two builds, read 2026-12-18 on sqlean.py 3.54.1.0 and humemdb 0.4.0 and 0.4.1, and again 2026-12-22 on 0.5.0 and 0.5.1 with the same sets; on 2026-12-25 on sqlean.py 3.55.0 and humemdb 0.6.0 (SQLite 3.55.0), the same names again (Linux x86_64, CPython 3.12); not read again for 0.7.0 to 0.11.0, which keep the same `libsqlite3-sys`; read again on 2027-01-02 on humemdb 0.13.0, the same names. `test_sqlite_pin.py` is the check. Options present in only one of them,
# with what each means for the SQLite rows. The test compares the real sets against this list, so a new build that differs elsewhere is noticed.
COMPILE_OPTION_DIFFERENCES = {
    "sqlean_only": {
        "ENABLE_DBPAGE_VTAB": "adds the `sqlite_dbpage` virtual table; not used",
        "ENABLE_EXPLAIN_COMMENTS": "adds comments to EXPLAIN output; no effect on queries",
        "ENABLE_FTS4": "FTS4 is compiled in; the lanes use FTS5, which both have",
        "ENABLE_GEOPOLY": "the geopoly extension; not used",
        "ENABLE_MATH_FUNCTIONS": "the SQL math functions (`ln`, `sqrt`, ...); the lanes call none",
        "ENABLE_STMTVTAB": "adds the `sqlite_stmt` virtual table; not used",
        "EXTRA_INIT": "registers sqlean's own extension loader; no effect on queries",
        "LIKE_DOESNT_MATCH_BLOBS": "LIKE does not match BLOB values; the lanes use LIKE on text only",
        "MAX_MMAP_SIZE": "1 TiB against 0x7fff0000 in HumemDB's build; the default mmap size is 0 in both (`DEFAULT_MMAP_SIZE=0`), and no arm sets `PRAGMA mmap_size`",
        "MAX_VARIABLE_NUMBER": "250000 against 32766 in HumemDB's build; a statement binds far fewer parameters",
    },
    "humemdb_only": {
        "DEFAULT_FOREIGN_KEYS": "`PRAGMA foreign_keys` is ON by default in HumemDB's build and OFF in sqlean's; no SQLite arm declares a foreign key, and any arm that does must set the pragma",
        "ENABLE_API_ARMOR": "extra argument checks in the C API; negligible",
        "ENABLE_COLUMN_METADATA": "column-metadata API, which the Rust binding uses",
        "ENABLE_LOAD_EXTENSION": "extension loading is compiled in (sqlean builds without it); no SQLite arm loads an extension (sqlite-vec is a dropped arm and keeps the stock module)",
        "ENABLE_FTS3_PARENTHESIS": "FTS3 and FTS4 query syntax with parentheses; the lanes use FTS5",
        "HAVE_ISNAN": "uses the C library's isnan; no effect on queries",
        "SOUNDEX": "the soundex() SQL function; not used",
    },
}


def versions():
    """(sqlean's SQLite version, humemdb's SQLite version, sqlean.py's package version): reads the installed packages."""
    import importlib.metadata as md

    import humemdb
    import sqlean

    return sqlean.sqlite_version, humemdb.sqlite_version, md.version("sqlean.py")


def compile_options():
    """(sqlean's, humemdb's) `PRAGMA compile_options` as sorted lists, each read through its own connection."""
    import tempfile

    import humemdb
    import sqlean

    a = sorted(r[0] for r in sqlean.connect(":memory:").execute("PRAGMA compile_options"))
    with tempfile.TemporaryDirectory() as d:
        c = humemdb.connect(d + "/x.db")
        b = sorted(r[0] for r in c.execute("PRAGMA compile_options").fetchall())
    return a, b


def option_key(opt):
    """`MAX_VARIABLE_NUMBER=250000` and `MAX_VARIABLE_NUMBER=32766` are one option with two values: the key is the name."""
    return opt.split("=")[0]


if __name__ == "__main__":
    s, h, p = versions()
    print(f"sqlean.py {p}: SQLite {s}; humemdb: SQLite {h}; pinned SQLite {VERSION}")
    a, b = compile_options()
    print("sqlean_only:", sorted(set(a) - set(b)))
    print("humemdb_only:", sorted(set(b) - set(a)))
