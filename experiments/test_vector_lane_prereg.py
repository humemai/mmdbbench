"""vector_lane: the code agrees with PREREG-vector-lane.md, which was committed before it (humemai/mmdbbench#265). A change to either is a visible change."""

import os
import re

from vector_lane import datasets, engines, schedule, scoring, verdict

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "vector_lane", "PREREG-vector-lane.md"), encoding="utf-8") as _f:
    TEXT = _f.read()


def test_the_ladder_is_the_listed_one():
    m = re.search(r"The ladder of breadths is fixed here.*?: ([0-9, ]+)\.", TEXT)
    assert tuple(int(x) for x in m.group(1).split(",")) == scoring.LADDER


def test_target_k_seed_and_bound_constants():
    assert "recall@10 is at least 0.95" in TEXT and (scoring.K, scoring.TARGET) == (10, 0.95)
    assert f"seed ({schedule.SEED})" in TEXT and schedule.NEEDED == 3
    assert f"constant {verdict.K_BOUND}" in TEXT and f"{int(verdict.FLOOR * 100)} percent floor" in TEXT
    assert f"above {int(verdict.UNDECIDABLE * 100)} percent" in TEXT


def test_tolerances_and_sizes_are_the_listed_ones():
    s = datasets.SPECS
    assert "`wiki768` 1e-4" in TEXT and "`caselaw1536` 1e-5" in TEXT and "`sift1m` and `deep96` 1e-3" in TEXT
    assert (s["wiki768"].tol, s["caselaw1536"].tol, s["sift1m"].tol, s["deep96"].tol) == (1e-4, 1e-5, 1e-3, 1e-3)
    assert "first 5,000 of the 89,812" in TEXT and s["caselaw1536"].n_queries == 5000


def test_the_pinned_versions_and_slots_are_the_listed_ones():
    assert "DuckDB 2.0.1" in TEXT and "pgvector 0.8.7" in TEXT
    assert "cpus 0 to 5" in TEXT and "cpus 6 to 11" in TEXT and "24 GiB" in TEXT


def test_no_em_dash_and_no_private_path_in_the_public_text():
    assert "—" not in TEXT and ".notes" not in TEXT and "/home/" not in TEXT


def test_the_registration_has_the_durability_section_with_the_generated_table():
    import bounded_class as bc

    keys = sorted(
        [
            "arangodb",
            "arcadedb",
            "duckdb",
            "ladybugdb",
            "mongodb",
            "postgresql",
            "qdrant",
            "redis",
            "sqlite",
            "chroma",
            "lancedb",
        ],
        key=lambda k: bc.ROWS[k]["label"],
    )
    assert "## 9. Durability class and load path" in TEXT and bc.generated_block(keys) in TEXT
    for needle in (
        "-Darcadedb.txWalFlush=0",
        "ARCADEDB_NATIVE_ISOLATE_ARGS",
        "synchronous=NORMAL",
        "synchronous_commit=off",
        "`stricter`",
        "would not be proof",
        "not built",
        "`durability_class_engine`",
        "no `strict` check cell",
    ):
        assert needle in TEXT, needle
    assert "arcadedb-embedded" not in TEXT


def test_the_durability_table_matches_the_engines_of_the_first_cut():
    import bounded_class as bc

    assert {engines.ENGINES[a].DESIGN_ROW for a in engines.SCHEDULED} <= set(bc.ROWS)
    assert engines.ArcadeNative.TX_WAL_FLUSH == {"bounded": 0, "strict": 1} and engines.SqliteBase.SYNCHRONOUS == {
        "bounded": "NORMAL",
        "strict": "FULL",
    }
    assert engines.PgVector.SYNC_COMMIT == {"bounded": "off", "strict": "on"}


def test_section_12_registers_the_whole_host_parallel_study_and_the_code_agrees():
    assert "## 12. One whole-host parallel study replaces the solo and anchor passes" in TEXT
    for needle in (
        "2026-12-08",
        "7,200 s",
        "sqlite_vec1/sift1m@aa",
        "fails on its own 3 times",
        "`MemoryMax`",
        "peaks are learned first",
        "`rows_CALIBRATION.jsonl`",
        "`ceil(1.2 x its peak)`",
        "`container_peak_mib`",
        "cpus 18 and 19",
        "`host_co_runners`",
        "`throttle_ms`",
        "`memory_peak_mib`",
        "`did not finish`",
        "seed 20261203",
        "300 seeded shuffles",
    ):
        assert needle in TEXT, needle
    assert (schedule.RUN_CAP_S, schedule.NEEDED, schedule.CONTROL_CELL) == (
        3730,
        3,
        "sqlite_vec1/sift1m",
    )  # the whole-cell limit plus the supervisor's grace and stop wait (#881)
    assert "with no default in the code" in TEXT
