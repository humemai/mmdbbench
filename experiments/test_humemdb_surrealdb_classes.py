"""The HumemDB classes of the document, time-series and lifecycle lanes and the HumemDB and SurrealDB arms of the vector lane (humemai/mmdbbench#788).

What CI can check without the packages: the registration, the pin, the design row, the storage choice (the DDL text), and the declared `cannot express` reasons. The classes run for real in
`adapter_ci.py run --lane <lane> --backend humemdb` (and `--lane vector --backend surrealdb`), which the adapter-smoke workflow does with the packages installed; the tests below that need the
package are skipped when it is not installed.
"""

import os
import sys
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for sub in (
    "document_lanes",
    "time_series_lane",
    "lifecycle_lane",
    "table_lanes",
    "key_value_lane",
    "text_search_lane",
    "",
):
    p_ = os.path.join(HERE, sub) if sub else HERE
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import adapter_ci as ci  # noqa: E402
import document_engines as de  # noqa: E402
import humemdb_pin  # noqa: E402
import lifecycle_engines as le  # noqa: E402
import time_series_engines as te  # noqa: E402
from vector_lane import engines as ve  # noqa: E402


def test_the_humemdb_classes_are_registered_with_the_release_pin_and_an_own_job():
    assert de.ENGINES["humemdb"].EXTRA_DEPS == [humemdb_pin.REQUIREMENT] and "humemdb" not in de.STUBS
    assert (
        te.ENGINES["humemdb"].EXTRA_DEPS == [humemdb_pin.REQUIREMENT] and te.ENGINES["humemdb"].DESIGN_ROW == "humemdb"
    )
    assert le.ENGINES["humemdb"].EXTRA_DEPS == [humemdb_pin.REQUIREMENT] and le.classes_of("humemdb") == (
        "bounded",
        "strict",
    )
    for lane in ("document", "time_series", "lifecycle"):
        assert "humemdb" in ci.served_engines(lane)[0], lane


def test_the_time_series_table_is_keyed_by_series_and_time_without_rowid():
    schema = types.SimpleNamespace(m={"cpu": (["hostname", "region"], [("usage_user", "f")])})
    (ddl,) = te.ENGINES["humemdb"].ddl(te.ENGINES["humemdb"].__new__(te.ENGINES["humemdb"]), schema)
    assert 'PRIMARY KEY (hostname, "time")) WITHOUT ROWID' in ddl and '"time" BIGINT NOT NULL' in ddl
    inst = te.ENGINES["humemdb"].__new__(te.ENGINES["humemdb"])
    assert inst.index_ddl(schema) == [
        'CREATE INDEX ix_cpu_time ON cpu ("time")'
    ]  # the key is the (hostname, time) index


def test_the_document_class_keeps_the_sqlite_texts_and_the_four_indexes():
    cls = de.ENGINES["humemdb"]
    assert cls.index_plan(cls.__new__(cls)) == de.DocSQLite.index_plan(de.DocSQLite.__new__(de.DocSQLite))
    assert cls.REPLACE_STMT == de.DocSQLite.REPLACE_STMT and cls.d08 is de.DocSQLite.d08


def test_the_lifecycle_class_has_a_window_that_is_not_verified_and_both_classes():
    assert le.window_spec("humemdb") == ("unverified", None)
    assert le.BOUNDED_BY_KEY["humemdb"]["window"].startswith("not verified")
    assert le.BY_KEY["humemdb"]["strict"].startswith('`durability="strict"`')


def test_the_vector_arms_say_why_the_inner_product_cannot_be_expressed():
    for arm in ("humemdb", "surrealdb"):
        cls = ve.ENGINES[arm]
        assert cls.metrics == frozenset({"l2", "cosine"}) and "https://" in cls.CANNOT["ip"], arm
        with pytest.raises(ve.CannotExpress, match="https://"):
            cls.check_metric("ip")
    assert ve.ENGINES["humemdb"].breadth_kind == "search_list_size" and ve.ENGINES["surrealdb"].breadth_kind == "ef"
    assert ve.ENGINES["humemdb"].DESIGN_ROW == "humemdb" and ve.ENGINES["surrealdb"].DESIGN_ROW == "surrealdb_embedded"


def test_the_new_arms_are_in_the_smoke_jobs_and_in_the_schedule_of_the_registration():
    assert ci.VECTOR_JOBS["humemdb"] == ["humemdb"] and ci.VECTOR_JOBS["surrealdb"] == ["surrealdb"]
    assert "humemdb" in ve.SCHEDULED and "surrealdb" in ve.SCHEDULED  # joined by the amendment of 2026-12-18 (#788)


def test_the_humemdb_vector_arm_finds_the_exact_nearest_and_reads_the_class_back(tmp_path):
    pytest.importorskip("humemdb")
    np = pytest.importorskip("numpy")
    rng = np.random.default_rng(3)
    base, q = rng.normal(size=(300, 16)).astype("f4"), rng.normal(size=(5, 16)).astype("f4")
    for metric in ("l2", "cosine"):
        for cls in ("bounded", "strict"):
            eng = ve.HumemDB(ve.Config(16, metric, 1, workdir=str(tmp_path / f"{metric}{cls}"), durability=cls))
            eng.open()
            eng.load(base)
            eng.build_index()
            assert eng.row_count() == 300
            b = base / np.linalg.norm(base, axis=1, keepdims=True) if metric == "cosine" else base
            for x in q:
                x_ = x / np.linalg.norm(x) if metric == "cosine" else x
                want = np.argsort(-(b @ x_) if metric == "cosine" else ((b - x_) ** 2).sum(1))[:10].tolist()
                assert eng.search(x, 10) == want
            assert eng.durability_fields()["durability_readback"]["synchronous"] == (
                "NORMAL" if cls == "bounded" else "FULL"
            )
            eng.close()


def test_sqlite_and_humemdb_share_the_time_series_layout_and_the_keyed_table():
    import key_value_engines as ke

    assert te.TsSQLite.ddl is te.TsKeyedLayout.ddl and te.ENGINES["humemdb"].ddl is te.TsKeyedLayout.ddl
    assert te.TsSQLite.index_ddl is te.ENGINES["humemdb"].index_ddl
    assert ke.KVSQLite.TABLE_DDL == ke.KVHumemDB.TABLE_DDL and ke.KVSQLite.TABLE_DDL.endswith("WITHOUT ROWID")
    assert ke.KVHumemDB.OWN_JOB and ke.KVHumemDB.EXTRA_DEPS == [humemdb_pin.REQUIREMENT]


def test_the_surrealdb_embedded_forms_are_registered_beside_the_served_ones():
    import key_value_engines as ke
    import text_search_engines as tx

    assert de.ENGINES["surrealdb_embedded"].klass == "in-process" and de.ENGINES["surrealdb"].klass == "served"
    assert ke.ENGINES["surrealdb_embedded"].klass == "in-process" and ke.ENGINES["surrealdb"].klass == "served"
    assert tx.ENGINES["surrealdb_embedded"].klass == "in-process" and tx.ENGINES["surrealdb"].klass == "served"
    assert ve.ENGINES["surrealdb_server"].container_image.startswith("surrealdb/surrealdb@sha256:")
