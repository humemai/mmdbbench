"""The embedded SurrealDB callers on the 3.x client (humemai/mmdbbench#546).

Two things this guards: no file names a `surreal_common` function that does not exist (the helper `apply_durability` of the 2.x core was removed, and one lifecycle caller kept calling it), and the
two arms that open the in-process core outside the table lanes (the lifecycle arm and the E2 hybrid arm) really send their statements: the 3.x `query()` returns a builder that sends nothing until
`.execute()`, so a call without it is a silent no-op.
"""

import ast
import glob
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


def test_every_surreal_common_name_a_file_uses_exists():
    import surreal_common

    missing = []
    for path in glob.glob(os.path.join(HERE, "**", "*.py"), recursive=True):
        if os.sep + "results" + os.sep in path:
            continue
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if (
                isinstance(n, ast.Attribute)
                and isinstance(n.value, ast.Name)
                and n.value.id == "surreal_common"
                and not hasattr(surreal_common, n.attr)
            ):
                missing.append(f"{os.path.relpath(path, HERE)}:{n.lineno} surreal_common.{n.attr}")
    assert not missing, missing


def test_the_lifecycle_arm_builds_its_situations_on_the_in_process_core(tmp_path, monkeypatch):
    pytest.importorskip("surrealdb")
    import l5_lifecycle_surreal as S
    import surreal_common

    monkeypatch.setattr(S, "DB", str(tmp_path / "lc"))
    monkeypatch.setattr(S, "URL", f"surrealkv://{tmp_path / 'lc'}")
    monkeypatch.setenv("BENCH_DURABILITY", "strict")
    import bench_common

    monkeypatch.setattr(bench_common, "DURABILITY_CLASS", "strict", raising=False)
    assert surreal_common.sync_of(surreal_common.with_sync(S.URL)) == "every"
    for situation, table, want in (("doc", "D", 25), ("graph", "P", 25)):
        S.build(situation, 25)
        db = S._open()
        try:
            got = db.query(f"SELECT count() AS n FROM {table} GROUP ALL").execute()[-1]
            assert got and got[0]["n"] == want, (situation, got)
            tables = db.query("INFO FOR DB").execute()[-1]["tables"]
            assert "scratch" in tables, tables  # the DEFINE TABLE of build() was sent, not only built
        finally:
            db.close()


def test_the_e2_hybrid_arm_sends_its_statements_on_the_in_process_core(tmp_path, monkeypatch):
    pytest.importorskip("surrealdb")
    np = pytest.importorskip("numpy")
    import bench_common
    import e2_hybrid as E

    monkeypatch.setattr(bench_common, "WORKDIR", str(tmp_path), raising=False)
    monkeypatch.setattr(E.SurrealE2, "URL", "surrealkv://" + str(tmp_path / "e2_surrealkv"))
    e = E.SurrealE2()
    try:
        vecs = np.random.default_rng(1).random((30, E.DIM), dtype=np.float32)
        e.build(vecs, [(i, (i + 1) % 30) for i in range(30)])
        e.hybrid_op(vecs[0])
        assert e.db.query("SELECT count() AS n FROM product GROUP ALL").execute()[-1][0]["n"] == 30
        assert e.db.query("SELECT views FROM product WHERE pid = 1").execute()[-1][0]["views"] >= 0
        before = e.db.query("SELECT math::sum(views) AS s FROM product GROUP ALL").execute()[-1][0]["s"]
        e.hybrid_op(vecs[0])
        after = e.db.query("SELECT math::sum(views) AS s FROM product GROUP ALL").execute()[-1][0]["s"]
        assert after > before  # the UPDATE of hybrid_op was sent
        with pytest.raises(Exception):
            e.hybrid_op(vecs[0], crash=True)
        assert (
            e.db.query("SELECT math::sum(views) AS s FROM product GROUP ALL").execute()[-1][0]["s"] == after
        )  # and the crash rolled back
    finally:
        e.db.close()
