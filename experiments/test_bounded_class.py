"""bounded_class: the durability classes of the text search, time series and vector kits (design 3.0 and 6.6, #354). The rows are the page's own words, checked against
the page; the count check has its rules for both classes. Offline and fast."""

import os

import pytest

import bounded_class as bc

HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split(" | ")]


def page_rows():
    """The three tables of design 6.6, read from the page: the `bounded` setting table, the loss window table and the `strict` setting table."""
    gen = DESIGN[
        DESIGN.index("<!-- BEGIN GENERATED: bounded tables -->") : DESIGN.index(
            "<!-- END GENERATED: bounded tables -->"
        )
    ]
    tabs, cur = [], []
    for ln in gen.splitlines():
        if ln.startswith("|"):
            cur.append(ln)
        elif cur:
            tabs.append(cur)
            cur = []
    tabs.append(cur) if cur else None
    i = DESIGN.index("#### The `strict` setting of the check cells")
    strict = []
    for ln in DESIGN[i:].splitlines():
        if ln.startswith("|"):
            strict.append(ln)
        elif strict:
            break
    return [cells(x) for x in tabs[0][2:]], [cells(x) for x in tabs[1][2:]], [cells(x) for x in strict[2:]]


def test_the_rows_are_the_pages_own_words_in_the_pages_order():
    t1, t2, st = page_rows()
    assert len(t1) == len(t2) == len(st) == len(bc.ROWS) == 20
    for (key, r), a, b, s in zip(bc.ROWS.items(), t1, t2, st):
        assert r == {"label": a[0], "bounded": a[1], "window": b[1], "fits_1s": b[2], "flag": b[4], "strict": s[1]}, key
        assert a[0] == b[0] and a[0].split(" (")[0] == s[0].split(" (")[0], key


def test_the_settings_of_the_engines_of_the_three_kits_are_the_designs():
    r = bc.ROWS
    assert (
        "arcadedb.txWalFlush=0" in r["arcadedb"]["bounded"]
        and "ARCADEDB_JVM_ARGS" in r["arcadedb"]["bounded"]
        and "JAVA_OPTS" in r["arcadedb"]["bounded"]
    )
    assert r["sqlite"]["bounded"] == "WAL, `synchronous=NORMAL`" and r["sqlite"]["strict"] == "WAL, `synchronous=FULL`"
    assert "synchronous_commit=off" in r["postgresql"]["bounded"] and r["timescaledb"]["bounded"].startswith(
        "`synchronous_commit=off`"
    )
    assert (
        "cairo.commit.mode=nosync" in r["questdb"]["bounded"]
        and r["questdb"]["fits_1s"] == "no"
        and r["questdb"]["window"].startswith("OS writeback, no time bound")
    )
    assert (
        "translog.durability='ASYNC'" in r["cratedb"]["bounded"]
        and "translog.sync_interval='1s'" in r["cratedb"]["bounded"]
    )
    assert (
        "index.translog.durability=async" in r["elasticsearch"]["bounded"]
        and "index.translog.sync_interval=1s" in r["elasticsearch"]["bounded"]
    )
    assert (
        r["lancedb"]["flag"] == "class unreachable"
        and "to be confirmed with its maintainers" in r["lancedb"]["bounded"]
    )
    for k in ("duckdb", "ladybugdb", "neo4j", "chroma", "qdrant"):
        assert r[k]["flag"] == "stricter than the class" and bc.flag_of(k) == "stricter" and not bc.has_check_cell(k), k
    assert bc.flag_of("lancedb") == "class unreachable" and not bc.has_check_cell("lancedb")
    assert all(
        bc.has_check_cell(k)
        for k in ("sqlite", "postgresql", "arcadedb", "questdb", "cratedb", "elasticsearch", "redis", "mongodb")
    )
    assert bc.flag_of(None) is None and bc.has_check_cell(None)


def test_only_the_two_classes_are_registered_and_a_read_only_cell_opens_in_the_default():
    assert bc.CLASSES == ("bounded", "strict") and bc.DEFAULT_CLASS == "bounded"
    for bad in ("loose", "none", "", None):
        with pytest.raises(ValueError, match="'bounded'"):
            bc.check_class(bad)
    assert [bc.class_of_cell(c) for c in ("-", None, "", "bounded", "strict")] == [
        "bounded",
        "bounded",
        "bounded",
        "bounded",
        "strict",
    ]
    with pytest.raises(ValueError):
        bc.class_of_cell("loose")


def test_setting_and_window_follow_the_class():
    assert (
        bc.setting_of("sqlite", "bounded") == "WAL, `synchronous=NORMAL`"
        and bc.setting_of("sqlite", "strict") == "WAL, `synchronous=FULL`"
    )
    assert bc.window_of("sqlite", "bounded")[1] == "no" and bc.window_of("sqlite", "strict") == (
        "none: an acknowledged commit is synced before it is acknowledged",
        "yes",
    )
    assert (
        bc.setting_of("duckdb", "bounded") == "none: no relaxed setting"
        and bc.window_of("duckdb", "bounded")[1] == "not applicable"
    )
    f = bc.row_fields("postgresql", "bounded", {"synchronous_commit": "off"})
    assert (
        f["durability_readback"] == {"synchronous_commit": "off"}
        and f["loss_window"].startswith("600 ms")
        and f["loss_window_fits_1s"] == "yes"
    )
    assert (
        bc.not_in_design("surrealdb")["loss_window"] == "not verified"
        and "no row in section 6.6" in bc.not_in_design("surrealdb")["durability_note"]
    )
    with pytest.raises(KeyError, match="no row in design 6.6"):
        bc.row_of("milvus")


def test_the_sync_count_rules_at_both_classes():
    assert bc.sync_check("bounded", 3, 300)["status"] == "ok"  # the audit counts 0.001 to 0.122 at bounded
    bad = bc.sync_check("bounded", 300, 300)
    assert bad["status"] == "failed" and "did not take" in bad["reason"]
    assert bc.sync_check("strict", 303, 300)["status"] == "ok"
    no_group = bc.sync_check("strict", 6, 300)
    assert no_group["status"] == "failed" and "not strict" in no_group["reason"]
    assert (
        bc.sync_check("strict", 6, 300, group_commit_shown=True)["status"] == "ok"
    )  # a group commit that the row shows
    assert bc.sync_check("bounded", 0, 0)["status"] == "not run"
    with pytest.raises(ValueError):
        bc.sync_check("loose", 1, 1)


def test_a_stricter_engine_is_held_to_the_strict_rule_in_its_one_cell():
    assert bc.sync_check_for("duckdb", "bounded", 300, 300)["status"] == "ok"
    low = bc.sync_check_for("duckdb", "bounded", 0, 300)
    assert low["status"] == "failed" and "stricter than the class" in low["rule"] and low["class"] == "bounded"
    assert (
        bc.sync_check_for("sqlite", "bounded", 300, 300)["status"] == "failed"
    )  # another engine at bounded is held to bounded
    assert bc.sync_check_for("sqlite", "strict", 300, 300)["status"] == "ok"


def test_no_tracer_is_not_run_and_never_a_pass(monkeypatch, tmp_path):
    import shutil

    monkeypatch.setattr(shutil, "which", lambda name: None)
    got = bc.count_sync_calls("print(1)", 10, str(tmp_path))
    assert got["status"] == "not run" and "strace" in got["reason"] and "calls" not in got


def test_a_child_that_does_not_print_its_window_is_not_run(tmp_path):
    import shutil

    if shutil.which("strace") is None:
        pytest.skip("no strace on this host")
    got = bc.count_sync_calls("print('no window')", 10, str(tmp_path), cpus="")
    assert got["status"] == "not run" and "calls" not in got


def test_the_generated_block_is_replaced_in_place_and_is_stable():
    text = "before\n" + bc.generated_block(["sqlite"]) + "\nafter\n"
    again = bc.splice(text, ["sqlite", "duckdb"])
    assert (
        again.startswith("before\n")
        and again.endswith("\nafter\n")
        and again.count(bc.BLOCK_BEGIN) == 1
        and "| DuckDB |" in again
    )
    assert bc.splice(again, ["sqlite", "duckdb"]) == again
    assert "—" not in bc.generated_block(list(bc.ROWS)) and "arcadedb-embedded" not in bc.generated_block(list(bc.ROWS))


def test_readback_classes_writes_each_class_and_fails_on_a_difference(tmp_path):
    class Eng:
        def __init__(self, cls, drift=False):
            self.durability, self.drift, self.opened = cls, drift, False

        def open(self, run_dir):
            self.opened = True

        def close(self):
            self.opened = False

        def settings_ok(self):
            return (not self.drift), ({} if not self.drift else {"sync": ("off", "on")})

        def durability_fields(self):
            return {"durability_readback": {"sync": "on"}}

    path = str(tmp_path / "rb.json")
    run = lambda cls: str(tmp_path / f"run-{cls}")  # noqa: E731
    args = (lambda e, d: e.open(d), run)
    assert bc.readback_classes(path, bc.CLASSES, Eng, *args) == 0
    got = __import__("json").load(open(path))
    assert set(got) == {"bounded", "strict"} and got["strict"]["settings_ok"] and got["strict"]["applied"] == "strict"
    assert bc.readback_classes(path, bc.CLASSES, lambda c: Eng(c, drift=c == "strict"), *args) == 1

    # a read-back for the row that failed fails the class; an empty one (an engine with no setting) does not
    class Err(Eng):
        def durability_fields(self):
            return {"durability_readback": {"error": "boom"}}

    class Empty(Eng):
        def durability_fields(self):
            return {"durability_readback": {}}

    assert bc.readback_classes(path, ["bounded"], Err, *args) == 1
    assert "boom" in str(__import__("json").load(open(path))["bounded"]["differs"])
    assert bc.readback_classes(path, ["bounded"], Empty, *args) == 0
    assert bc.readback_classes(path, bc.CLASSES, Eng, *args) == 0
    # one class per process merges into the file
    assert bc.readback_classes(path, bc.CLASSES, Eng, *args, only_class="strict") == 0
    assert set(__import__("json").load(open(path))) == {"bounded", "strict"}

    # an engine that cannot be opened is a failed record, not a crash
    def boom(e, d):
        raise RuntimeError("no engine")

    assert bc.readback_classes(path, ["bounded"], Eng, boom, run) == 1
    assert __import__("json").load(open(path))["bounded"]["settings_ok"] is False
