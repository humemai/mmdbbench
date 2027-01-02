"""One set of vector index settings in every test that builds a vector index (#1315)."""

import glob
import json
import os
import struct
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.join(HERE, "table_lanes"), os.path.join(HERE, "cross_model_lane")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

from vector_lane import index_settings  # noqa: E402


def test_a_new_search_list_opens_the_humemdb_handle_again_and_the_index_reports_the_settings(tmp_path):
    humemdb = pytest.importorskip("humemdb")

    class E(index_settings.HumemDBSearchList):
        opened = []

        def _connect(self, path):
            self.opened.append(self.search_list_size)
            self.cx = humemdb.connect(path, search_list_size=self.search_list_size)

    e = E()
    e.path = str(tmp_path / "v.db")
    e._connect(e.path)
    e.cx.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, embedding BLOB)")
    e.cx.execute("INSERT INTO t VALUES (1, ?)", (struct.pack("<2f", 1.0, 0.0),))
    e.cx.cypher(
        "CREATE VECTOR INDEX v IF NOT EXISTS FOR (d:t) ON d.embedding OPTIONS {indexConfig: {`vector.dimensions`: 2, "
        f"`vector.similarity_function`: 'cosine', {index_settings.HUMEMDB_OPTIONS}}}}}"
    )
    got = index_settings.humemdb_index_settings(e.cx, "v")
    assert int(got["bits"]) == 32 and int(got["build_list_size"]) == index_settings.BUILD_EFFORT
    e.set_search_list(400)
    e.set_search_list(400)  # the same value keeps the handle
    assert E.opened == [None, 400]
    e.cx.close()


def test_a_search_effort_and_a_store_of_other_settings_are_refused(tmp_path):
    import cross_model_cli
    import cross_model_effort as ceff

    class Engine:
        def set_effort(self, v):
            return v

    rec = {"mode": "ladder", "chosen": 80}
    with pytest.raises(RuntimeError, match="qualify again"):
        ceff.apply(Engine(), rec)
    assert ceff.apply(Engine(), dict(rec, index_settings=index_settings.TAG)) == 80
    with pytest.raises(SystemExit, match="load it again"):  # no load record: nothing says what built the store
        cross_model_cli.check_store(str(tmp_path))
    (tmp_path / "load.json").write_text(json.dumps({"build_s": 1}))
    with pytest.raises(SystemExit, match="load it again"):
        cross_model_cli.check_store(str(tmp_path))
    (tmp_path / "load.json").write_text(json.dumps({"index_settings": index_settings.TAG}))
    cross_model_cli.check_store(str(tmp_path))


def test_vector_forms_found_on_other_settings_are_dropped_before_they_are_used(tmp_path):
    import cross_model_cli as cli

    path = str(tmp_path / "forms.json")
    old = {
        "CM01": {"outcome": "over cap"},
        "CM02": {"effort": {"mode": "exact_fallback"}},
        "CM06": {"outcome": "answered"},
    }
    with open(path, "w") as fh:
        json.dump(old, fh)
    assert cli.read_forms(path, None) == {}
    cli.stamp_forms(path)
    with open(path) as fh:
        stamped = json.load(fh)
    assert stamped == {"_index_settings": cli.FORMS_SETTINGS}
    stamped["CM01"] = {"outcome": "over cap"}  # as the supervisor adds one
    with open(path, "w") as fh:
        json.dump(stamped, fh)
    cli.stamp_forms(path)
    assert cli.read_forms(path, None) == stamped


def test_no_vector_index_is_created_without_the_settings():
    """Every file that creates a vector index reads the one module of settings, so a new index cannot keep a database's defaults by accident."""
    marks = (
        "CREATE VECTOR INDEX ",
        "LSM_VECTOR METADATA",
        "USING hnsw (",
        "HNSW DIMENSION ",
        "CALL CREATE_VECTOR_INDEX",
    )
    creating = []
    for path in glob.glob(os.path.join(HERE, "**", "*.py"), recursive=True):
        name = os.path.relpath(path, HERE)
        if os.path.basename(name).startswith("test_") or name.endswith("index_settings.py"):
            continue
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        if any(m in text for m in marks):
            creating.append(name)
            assert "index_settings import" in text or "import index_settings" in text, name
    assert creating


def test_an_arcadedb_index_built_otherwise_is_an_error():
    meta = {"maxConnections": 32, "beamWidth": 100, "quantization": "NONE", "encoding": "FLOAT32"}
    rows = [{"name": "Article_0_1", "metadata": {}}, {"name": "Article[embedding]", "metadata": meta}]
    assert index_settings.arcadedb_index_settings(rows, "Article[embedding]")["maxConnections"] == "32"
    for key, other in (("maxConnections", 16), ("beamWidth", 200), ("quantization", "INT8"), ("encoding", None)):
        bad = [{"name": "Article[embedding]", "metadata": {**meta, key: other}}]
        with pytest.raises(RuntimeError, match="read back as"):
            index_settings.arcadedb_index_settings(bad, "Article[embedding]")
    with pytest.raises(RuntimeError, match="no settings"):
        index_settings.arcadedb_index_settings(rows, "Paper[embedding]")


class _Listing:
    """A connection that answers `SHOW_INDEXES` and `TABLE_INFO` as LadybugDB 0.24.1 does."""

    def __init__(self, definition, column_type="FLOAT[4]"):
        self.answers = {
            "SHOW_INDEXES": [["Doc", "ix", ["embedding"], definition]],
            "TABLE_INFO": [[column_type, "embedding"]],
        }

    def execute(self, statement):
        left = list(next(v for k, v in self.answers.items() if k in statement))
        return type("R", (), {"has_next": lambda _: bool(left), "get_next": lambda _: left.pop(0)})()


def test_a_ladybug_index_built_otherwise_is_an_error():
    good = "CALL CREATE_VECTOR_INDEX('Doc', 'ix', 'embedding', mu := 16, ml := 32, pu := 0.05, metric := 'cosine', efc := 100);"
    assert index_settings.ladybug_index_settings(_Listing(good), "Doc", "ix")["ml"] == 32
    for bad in (
        _Listing(good.replace("mu := 16", "mu := 30")),
        _Listing(good.replace(", efc := 100", "")),
        _Listing(good, "DOUBLE[4]"),
    ):
        with pytest.raises(RuntimeError, match="read back as"):
            index_settings.ladybug_index_settings(bad, "Doc", "ix")
