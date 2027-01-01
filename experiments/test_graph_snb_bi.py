"""LDBC SNB BI in the graph OLAP lane (experiments/graph_lanes/graph_snb_bi.py, humemai/mmdbbench#993): off by default, the stand-in answered by the SQLite
reference, and every graph database registered with the 20 queries and a text for each.

No JVM and no server here, and docker only for the MongoDB comparison (skipped without its image); the engines themselves are checked by the adapter smoke
(`adapter_ci.graph_suite_check`).
"""

import argparse
import json
import os
import subprocess
import shutil
import sys
from types import SimpleNamespace

import pytest

import cell_budget
import one_container

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(HERE, "graph_lanes")
for p_ in (GL, os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import graph_cells as gc  # noqa: E402
import graph_cli  # noqa: E402
import graph_snb as snb  # noqa: E402
import graph_snb_bi as bi  # noqa: E402


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("snbbiroot"))
    bi.generate(r, "micro")
    return r


def test_snb_bi_is_off_unless_the_data_root_is_snb_bi(root, tmp_path):
    default = gc.cell_list(["sqlite", "ladybugdb"], gc.scale_name("small"))
    assert not [c for c in default if c["workload"] in bi.IDS]
    on = gc.cell_list(["sqlite"], bi.scale_name(root, "micro"))
    assert [c["workload"] for c in on] == [w for q in bi.IDS for w in (q, *(f"{q}.{n}clients" for n in (1, 2, 4)))]


def test_every_database_has_the_twenty_queries():
    assert len(bi.IDS) == 20
    for name, eng in bi.ENGINES.items():
        assert sorted(eng.FORMS) == sorted(bi.IDS), name
        assert all(callable(getattr(eng, forms[0])) for forms in eng.FORMS.values()), name
    text = bi.query_texts()
    for title in ("Neo4j", "ArcadeDB", "LadybugDB", "HumemDB", "ArangoDB", "SurrealDB", "MongoDB"):
        assert title in text


def test_every_rewrite_says_why():
    for folder, _, files in os.walk(bi.QUERIES):
        if os.path.basename(folder) in ("cypher", "snb_bi_queries"):
            continue
        for name in files:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                assert "rewrite:" in fh.read(), os.path.join(folder, name)


def test_the_reference_answers_the_stand_in(root, tmp_path):
    work = str(tmp_path / "study")
    args = argparse.Namespace(
        data_root=root, work=work, cpus="0-1", mem_gb=1, profile="micro", backend="sqlite", cap_s=60
    )
    assert graph_cli.cmd_prepare(args) == 0 and graph_cli._load_body(args) == 0 and graph_cli.cmd_qualify(args) == 0
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert sorted(forms) == sorted(bi.IDS)
    assert {f["outcome"] for f in forms.values()} <= {"answered", "rewrite"}, forms


def _with_rows(sqlite):
    cases = bi.positive_bindings(sqlite)
    yield "BI16", {**cases["BI16"], "maxKnowsLimit": 4}
    yield from cases.items()


def _run_in_the_image(image, test, work):
    """Run `test` as the one container of a test of the database in `image`, and remove that container."""
    cidfile = str(work / "container.cid")
    cmd = one_container.command(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", test],
        image=image,
        cidfile=cidfile,
        cpus="0-1",
        cores=2,
        memory_mib=4096,
        python=sys.executable,
        env={**os.environ, "TABLELANES_MEM_LIMIT_MB": "4096"},  # the limit the driver records for its container
        rw=[str(work)],
    )
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        assert done.returncode == 0 and "1 passed" in done.stdout, done.stdout[-4000:] + done.stderr[-2000:]
    finally:
        cid = one_container.container_id(cidfile)
        if cid:
            subprocess.run(["docker", "rm", "-f", "-v", cid], capture_output=True)


def test_mongodb_answers_as_the_reference(tmp_path):
    """Every binding of every query, compared with the SQLite reference on a stand-in. The server starts only in a test's one container, so the test runs itself in
    the MongoDB image (#1112)."""
    mongo = bi.ENGINES["mongodb"]
    why = mongo.unavailable_reason()
    if why:
        pytest.skip(why)
    if not one_container.inside():
        _run_in_the_image(mongo.IMAGE, f"{__file__}::test_mongodb_answers_as_the_reference", tmp_path)
        return
    one_container.adopt()
    sqlite = bi.ENGINES["sqlite"](cpus="0-1", mem_gb=2)
    root = str(tmp_path / "root")
    bi.generate(root, "smoke")
    sqlite.load(root, str(tmp_path / "sqlite"))
    sqlite.open(str(tmp_path / "sqlite"), str(tmp_path / "sqlite" / "run"), False)
    eng = mongo(cpus="0-1", mem_gb=4)
    store = str(tmp_path / "mongodb")
    eng.load(root, store)
    try:
        eng.open(store, str(tmp_path / "run"), False)
        cases = [(q, p) for q, ps in bi.bindings(root).items() for p in ps] + list(_with_rows(sqlite))
        for q, p in cases:
            want = sqlite.sql(q, p)
            assert getattr(eng, eng.form(q))(q, p) == want, (q, p)
    finally:
        eng.close()
        sqlite.close()


@pytest.mark.parametrize("name", ["humemdb", "humemdb_server"])
def test_humemdb_answers_as_the_reference(name, tmp_path, monkeypatch):
    """Every binding of every query, compared with the SQLite reference on a stand-in, and rows of BI16, BI17, and BI20, whose drawn answers are empty."""
    pytest.importorskip("sqlean")
    pytest.importorskip("humemdb")
    # the server starts only inside a test's one container: the container and its budget check are stood in for, as in test_humemdb_server.py
    monkeypatch.setattr(one_container, "inside", lambda: True)
    monkeypatch.setattr(cell_budget, "scoped_pair", lambda pid: {"server": pid})
    sqlite = bi.ENGINES["sqlite"](cpus="0-1", mem_gb=2)
    root = str(tmp_path / "root")
    bi.generate(root, "smoke")
    sqlite.load(root, str(tmp_path / "sqlite"))
    sqlite.open(str(tmp_path / "sqlite"), str(tmp_path / "sqlite" / "run"), False)
    eng = bi.ENGINES[name](cpus="0-1", mem_gb=2)
    eng.load(root, str(tmp_path / "humemdb"))
    assert getattr(eng, "server", None) is None  # the server of a load ends with it
    try:
        eng.open(str(tmp_path / "humemdb"), str(tmp_path / "run"), True)
        cases = [(q, p) for q, ps in bi.bindings(root).items() for p in ps]
        cases += list(bi.positive_bindings(sqlite, include_bi20=True).items())
        # two people without a path: BI15 answers -1
        cases.append(("BI15", {**bi.bindings(root)["BI15"][0], "person2Id": -1}))
        for q, p in cases:
            assert getattr(eng, eng.form(q))(q, p) == sqlite.sql(q, p), (q, p)
        # BI15 removed the weights it wrote
        assert eng.query("SELECT count(*) FROM BI15_WEIGHT")[0][0] == 0
    finally:
        eng.close()
        sqlite.close()


def test_an_arcadedb_row_says_embedded_or_server():
    """The query language of the cell must not hide the ArcadeDB class's `FORM`, which `identity()` records as `arcadedb_form`."""
    for suite in (bi, snb):
        for name, eng in suite.ENGINES.items():
            if name.startswith("arcadedb"):
                assert eng.FORM == ("server" if "server" in name else "embedded"), (suite.SUITE, name)
                assert eng.QUERY_FORM == "cypher"


def test_the_reference_load_fails_on_a_skipped_file(root, tmp_path):
    broken = str(tmp_path / "root")
    shutil.copytree(root, broken)
    path = os.path.join(broken, "load", "Forum_hasTag_Tag.csv")
    with open(path, encoding="utf-8") as fh:
        header = fh.readline()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(header)
    eng = bi.ENGINES["sqlite"](cpus="0-1", mem_gb=1)
    with pytest.raises(RuntimeError, match="HAS_TAG"):
        eng.load(broken, str(tmp_path / "store"))


def test_an_olap_cell_runs_every_binding_and_repetition(monkeypatch):
    """Every binding once cold, then every timed repetition; no phase has a budget of its own."""
    ran = []
    # Charge each fake query exactly 10 ms without changing the watchdog's real clock.
    monkeypatch.setattr(gc, "time", SimpleNamespace(perf_counter=lambda: len(ran) / 100))

    class Fake:
        def equal(self, got, want):
            return True

        def cypher(self, q, b):
            ran.append(b)
            return []

    def run():
        ran.clear()
        return gc.run_query(Fake(), {"workload": "BI1"}, "cypher", {"BI1": list(range(4))}, {"BI1": [[]] * 4}, {}, None)

    row = run()
    assert (row["cold_bindings"], row["bindings"], row["repetitions"], row["w_reduced"]) == (4, 4, 3, False)
    assert ran == [0, 1, 2, 3] * 4


def test_the_parameters_are_the_first_five_published_sets_that_return_rows():
    rows = [(v, {"n": i}) for i in range(100) for v in ("16a", "16b")]
    got = bi._sample(rows, 5, bi.PICKS["1"])
    assert [(b["variant"], b["p"]["n"]) for b in got] == [
        (v, n) for a, b in zip(bi.PICKS["1"]["16a"], range(5)) for v, n in (("16a", a), ("16b", b))
    ]
    assert [b["p"]["n"] for b in bi._sample(rows, 5)] == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]  # a size without picks
    more = [b["p"]["n"] for b in bi._sample(rows, 7, bi.PICKS["1"]) if b["variant"] == "16a"]
    assert more == [*bi.PICKS["1"]["16a"], 0, 1]  # topped up from the start of the file
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
    from pick_snb_bi_parameters import positions

    assert positions(lambda n: [n] if n % 3 == 1 else [], range(100)) == [1, 4, 7, 10, 13]
    assert positions(lambda n: [], range(100)) == [0, 1, 2, 3, 4]
    assert positions(lambda n: [n] if n == 9 else [], range(100)) == [0, 1, 2, 3, 4]


@pytest.mark.parametrize("build", ("", "_native"))
@pytest.mark.parametrize("deployment", ("embedded", "server"))
def test_the_views_off_arm_of_each_arcadedb_build_builds_no_view(deployment, build):
    """#1346: the methods of the suite say `on`; the `_nogav` class must stay `off`, and its row is refused when the database has a view."""
    on, off = (bi.ENGINES[f"arcadedb_{deployment}{build}{view}"] for view in ("", "_nogav"))
    assert (on.ARM, off.ARM) == ("on", "off")
    eng = object.__new__(off)
    eng.views = lambda: []
    assert eng.analytics_arm()["arm"] == "off"
    eng.views = lambda: [{"name": "any", "status": "READY"}]
    with pytest.raises(RuntimeError, match="`off` arm but the database has"):
        eng.analytics_arm()
