"""The matrix and the verdict of the adapter smoke (experiments/adapter_ci.py, .github/workflows/adapter-smoke.yml). No docker and no engine runs here."""

import json
import os
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import adapter_ci as ci  # noqa: E402


def names(jobs):
    return {f"{j['lane']}/{j['name']}" for j in jobs}


def test_full_matrix_has_the_served_adapters_of_every_lane():
    jobs, skipped = ci.build_matrix()
    n = names(jobs)
    for want in (
        "document/postgresql",
        "document/arangodb",
        "document/mongodb",
        "document/elasticsearch",
        "document/surrealdb",
        "key_value/redis",
        "key_value/arcadedb_server",
        "document/reference",
        "key_value/reference",
        "table/postgresql",
        "table/mongodb",
        "table/arangodb",
        "table/surrealdb",
        "table/reference",
        "time_series/reference",
    ):
        assert want in n, want
    assert skipped == []


def test_stub_engines_get_no_job():
    n = names(ci.build_matrix()[0])
    ci.registry("key_value")
    stubs = sys.modules["key_value_engines"].STUBS  # whatever is still a stub in the lane's kit
    assert not {f"key_value/{x}" for x in stubs} & n and "document/couchbase" not in n


def test_redis_job_pulls_the_pinned_digest_and_the_adapter_runs_in_it():
    job = next(j for j in ci.build_matrix()[0] if j["lane"] == "key_value" and j["name"] == "redis")
    assert "@sha256:" in job["pull_image"] and "latest" not in job["pull_image"] and job["pull_image"] == ci.REDIS_IMAGE
    assert (
        "service_image" not in job and "service_port" not in job
    )  # no job starts a server: the adapter runs its steps in the pinned image (`one_container`)
    kv = open(os.path.join(HERE, "key_value_lane", "key_value_engines.py")).read()
    assert "class KVRedis(redis_server.RedisServer, tl.Engine):" in kv and "KV_REDIS_IMAGE" in kv


def test_pull_request_matrix_takes_only_the_lanes_that_changed():
    jobs, _ = ci.build_matrix(["experiments/key_value_lane/key_value_cells.py"])
    assert {j["lane"] for j in jobs} == {"key_value"}
    jobs, _ = ci.build_matrix(["experiments/document_lanes/document_cells.py"])
    assert {j["lane"] for j in jobs} == {"document"}
    jobs, _ = ci.build_matrix(["experiments/runner.py"])
    assert jobs == []


def test_shared_harness_or_this_workflow_brings_every_lane():
    for f in (
        "experiments/table_lanes/table_core.py",
        "experiments/adapter_ci.py",
        "experiments/vendor_memory.py",
        "experiments/time_limits.py",
        ".github/workflows/adapter-smoke.yml",
    ):
        assert {j["lane"] for j in ci.build_matrix([f])[0]} == set(ci.LANES), f


def test_the_expected_red_list_marks_jobs_and_a_typo_fails(monkeypatch, capsys):
    monkeypatch.setenv("EXPECTED_RED", "document/mongodb")
    jobs, _ = ci.build_matrix()
    assert [j["name"] for j in jobs if j["expected_red"]] == ["mongodb"]
    monkeypatch.setenv("EXPECTED_RED", "document/nosuch")

    class A:
        changed_from, lanes, backends = "", "", ""

    assert ci.cmd_matrix(A) == 1
    assert "do not exist" in capsys.readouterr().err


def test_workflow_lists_nothing_that_does_not_exist_and_pins_actions_by_sha():
    text = open(os.path.join(HERE, "..", ".github", "workflows", "adapter-smoke.yml")).read()
    assert "max-parallel: 20" in text
    assert ":latest" not in text
    for line in text.splitlines():
        if "uses:" in line and not line.lstrip().startswith("#"):
            assert "@" in line and len(line.split("@")[1].split()[0]) == 40, line
    line = next(x for x in text.splitlines() if x.startswith("  EXPECTED_RED:"))
    listed = {x.strip() for x in line.split('"')[1].split(",") if x.strip()}
    assert listed <= names(ci.build_matrix()[0])


def test_judge_fails_a_wrong_answer_and_allows_declared_cannot_express():
    forms = {
        "D01": {"outcome": "answered"},
        "D02": {"outcome": "rewrite"},
        "D03": {"outcome": "cannot express", "error": "no multi-document insert"},
    }
    problems, declared = ci.judge(forms, {})
    assert problems == [] and declared == [("D03", "no multi-document insert")]
    forms["D04a"] = {"outcome": "wrong", "tried": [{"form": "d04a", "status": "wrong", "note": "x"}]}
    forms["D05"] = {"outcome": "error", "error": "boom"}
    problems, _ = ci.judge(forms, {"ttl": {"status": "error", "error": "e"}})
    assert len(problems) == 3
    assert ci.judge({}, {})[0] == ["no cell was qualified (no forms file)"]


def test_matrix_json_is_valid(capsys):
    class A:
        changed_from, lanes, backends = "", "document", "postgresql"

    assert ci.cmd_matrix(A) == 0
    out = json.loads(capsys.readouterr().out)
    assert len(out["include"]) == 1 and out["include"][0]["name"] == "postgresql"


def test_the_key_value_arcadedb_server_image_is_pulled_by_digest():
    job = next(j for j in ci.build_matrix()[0] if j["lane"] == "key_value" and j["name"] == "arcadedb_server")
    assert "@sha256:" in job["pull_image"]
    assert all(j["pull_image"] == "" for j in ci.build_matrix()[0] if j["name"] == "reference")


def test_table_lane_has_a_job_for_the_served_class_and_one_for_the_reference_engines():
    jobs = [j for j in ci.build_matrix()[0] if j["lane"] == "table"]
    assert {j["name"] for j in jobs} == {
        "postgresql",
        "mongodb",
        "arangodb",
        "surrealdb",
        "surrealdb_embedded",
        "humemdb",
        "humemdb_server",
        "reference",
    }
    assert next(j for j in jobs if j["name"] == "reference")["backends"] == "sqlite,duckdb"
    assert not [j["name"] for j in jobs if j["java"]]
    # the table lane's own files bring it into a pull request's matrix
    assert "table" in {j["lane"] for j in ci.build_matrix(["experiments/table_lanes/table_standin.py"])[0]}


def test_table_lane_steps_make_the_stand_in_first_and_read_its_manifest():
    steps, common = ci.lane_steps("table", "/w", "0-3", 3)
    assert steps[0][0] == "standin-data" and [s[0] for s in steps] == ["standin-data", "check-data", "prepare"]
    assert common[common.index("--manifest") + 1] == "/w/data/inputs.json"
    assert ci.engine_steps("table", "postgresql") == [("load", []), ("qualify", []), ("readback", [])]


def test_the_vector_lane_list_matches_the_kit():
    """adapter_ci.py cannot import the kit (it needs numpy), so its list of arms, packages and images is checked here against `vector_lane`."""
    from vector_lane import __main__ as vm
    from vector_lane import engines as ve

    listed = {a for arms in ci.VECTOR_JOBS.values() for a in arms}
    assert listed <= set(ve.ENGINES) and set(ve.SCHEDULED) <= listed
    assert listed == set(ci.VECTOR_ARMS)
    for arm in listed:
        assert ci.VECTOR_ARMS[arm]["deps"] == [d.format(spec=ci.ARCADEDB_SPEC) for d in vm.ARM_DEPS[arm]], arm
        image = getattr(ve.ENGINES[arm], "container_image", None)
        built = ci.VECTOR_ARMS[arm].get("build")
        assert (built[0] if built else ci.VECTOR_ARMS[arm]["image"]) == (image or ""), arm
        if built:
            assert (
                os.path.exists(os.path.join(HERE, "..", built[1]))
                and "FROM mongo@sha256:" in open(os.path.join(HERE, "..", built[1])).read()
            )


def test_judge_vector_fails_low_recall_a_wrong_class_and_a_read_back_that_failed():
    ok = {
        "backend": "qdrant",
        "dataset": "cohere1m",
        "outcome": "reached",
        "recall10": 0.97,
        "gt_source": "bruteforce-smoke",
        "durability_class_engine": "bounded",
        "durability_readback": {"flush_interval_sec": 5},
    }
    assert ci.judge_vector([ok], "bounded") == ([], [])
    served = {**ok, "container_image": "qdrant/qdrant@sha256:0", "cpu_window_client_s": 0.04}
    assert ci.judge_vector([{**served, "cpu_window_server_s": 0.45}], "bounded") == ([], [])
    assert "not on the meter" in ci.judge_vector([{**served, "cpu_window_server_s": 0.0}], "bounded")[0][0]
    assert "not on the meter" in ci.judge_vector([served], "bounded")[0][0]  # a server that could not be read
    by_class = {**ok, "engine_class": "served", "cpu_window_client_s": 0.04}
    assert "not on the meter" in ci.judge_vector([by_class], "bounded")[0][0]
    composed = {**by_class, "engine_class": "composed"}
    assert "not on the meter" in ci.judge_vector([composed], "bounded")[0][0]
    embedded = {
        **by_class,
        "engine_class": "in-process",
        "image": "surrealdb/surrealdb@sha256:0",
    }  # the image is inherited
    assert ci.judge_vector([{**embedded, "cpu_window_server_s": 0.0}], "bounded") == ([], [])
    cannot = {"backend": "sqlite_vec1", "dataset": "wiki768", "outcome": "cannot express", "reason": "no ip distance"}
    assert ci.judge_vector([cannot], "bounded") == ([], [("sqlite_vec1/wiki768@bounded", "no ip distance")])
    assert len(ci.judge_vector([{**cannot, "reason": None}], "bounded")[0]) == 1
    assert len(ci.judge_vector([{**ok, "recall10": 0.5}], "bounded")[0]) == 1
    assert len(ci.judge_vector([ok], "strict")[0]) == 1
    assert len(ci.judge_vector([{**ok, "durability_readback": {"error": "boom"}}], "bounded")[0]) == 1
    assert len(ci.judge_vector([{**ok, "outcome": "error", "error": "x"}], "bounded")[0]) == 1
    assert ci.judge_vector([], "bounded")[0] == ["no cell was run (no smoke rows)"]
    near = {
        **ok,
        "outcome": "not reached",
        "recall10": 0.949,
        "best_recall10": 0.949,
    }  # a fresh graph index a few points under the target: the smoke passes it (#500)
    assert ci.judge_vector([near], "bounded") == ([], [])
    from vector_lane import scoring

    assert scoring.SMOKE_BEST_FLOOR == ci.SMOKE_BEST_FLOOR
    assert len(ci.judge_vector([{**near, "best_recall10": 0.8}], "bounded")[0]) == 1
    assert len(ci.judge_vector([{**near, "durability_readback": {"error": "boom"}}], "bounded")[0]) == 1


def test_a_change_to_the_vector_kit_brings_the_vector_lane_only():
    jobs, _ = ci.build_matrix(["experiments/vector_lane/engines.py"])
    assert {j["lane"] for j in jobs} == {"vector"}
    jobs, _ = ci.build_matrix(["experiments/test_vector_lane_engines_and_cell.py"])
    assert {j["lane"] for j in jobs} == {"vector"}


def test_the_vector_lane_has_a_job_for_the_reference_engines_and_each_served_engine():
    n = names(ci.build_matrix()[0])
    assert {"vector/reference", "vector/pgvector", "vector/qdrant"} <= n


def test_the_vector_lane_has_no_job_for_a_database_the_next_pass_does_not_run_there_and_the_mongo_image_is_built_by_the_other_lanes():
    jobs = ci.build_matrix()[0]
    vec = {j["name"] for j in jobs if j["lane"] == "vector"}
    assert not vec & {"mongodb", "redis", "ladybugdb"} and "reference" in vec
    composed = {"composed_qdrant_neo4j_sqlite"}
    mongo = [j for j in jobs if j["build_image"] and j["name"] not in composed]
    assert {(j["lane"], j["name"]) for j in mongo} == {("text_search", "mongodb_search"), ("cross_model", "mongodb")}
    assert all(
        j["build_image"] == "dbbench:mongo-search"
        and j["pull_image"] == ""
        and j["build_file"].endswith("Dockerfile.mongosearch")
        for j in mongo
    )
    assert {j["name"] for j in jobs if j["build_image"].startswith("dbbench:composed-")} == {
        "composed_qdrant_neo4j_sqlite"
    }


def test_the_two_arcadedb_arms_have_a_job_each_and_only_the_jvm_one_sets_up_java():
    jobs = {j["name"]: j for j in ci.build_matrix()[0] if j["lane"] == "vector"}
    assert (
        jobs["arcadedb_native"]["backends"] == "arcadedb_native" and jobs["arcadedb_jvm"]["backends"] == "arcadedb_jvm"
    )
    assert jobs["arcadedb_jvm"]["java"] == "21" and all(j["java"] == "" for n, j in jobs.items() if n != "arcadedb_jvm")
    assert (
        "arcadedb==26.12.1.post1" in ci.VECTOR_ARMS["arcadedb_native"]["deps"]
        and "arcadedb-jvm==26.12.1.post1" in ci.VECTOR_ARMS["arcadedb_jvm"]["deps"]
    )


def test_lifecycle_lane_has_a_job_for_each_served_class_and_one_for_the_reference_engines():
    jobs = [j for j in ci.build_matrix()[0] if j["lane"] == "lifecycle"]
    assert {j["name"] for j in jobs} == {
        "postgresql",
        "redis",
        "mongodb",
        "surrealdb_served",
        "surrealdb_embedded",
        "neo4j",
        "arangodb",
        "arcadedb",
        "arcadedb_embedded",
        "arcadedb_embedded_native",
        "arcadedb_server_native",
        "humemdb",
        "humemdb_server",
        "qdrant",
        "ladybugdb",
        "reference",
    }
    assert next(j for j in jobs if j["name"] == "reference")["backends"] == "sqlite"
    assert all(
        "@sha256:" in j["pull_image"]
        for j in jobs
        if j["name"]
        not in (
            "reference",
            "surrealdb_embedded",
            "lancedb",
            "chroma",
            "ladybugdb",
            "humemdb",
            "arcadedb_embedded",
            "arcadedb_embedded_native",
        )
    )
    assert next(j for j in jobs if j["name"] == "redis")["pull_image"] == ci.REDIS_IMAGE
    by = {j["name"]: j for j in jobs}
    assert (
        by["arcadedb_server_native"]["pull_image"].split()[0].endswith(ci.arcadedb_build.image("native").split("@")[-1])
    )
    assert (
        by["arcadedb_embedded"]["java"] == "21" and by["arcadedb_embedded_native"]["java"] == ""
    )  # the native wheel has no JVM
    assert "lifecycle" in {j["lane"] for j in ci.build_matrix(["experiments/lifecycle_lane/lifecycle_served.py"])[0]}


def test_judge_lifecycle_passes_answered_cells_and_names_every_other_outcome():
    def row(b, w, k, **kw):
        return {
            "backend": b,
            "workload": w,
            "durability_class": k,
            "outcome": "answered",
            "settings_ok": True,
            "completed": True,
            "kills_done": 10,
            "failures": [],
            **kw,
        }

    def both(b):
        return ("bounded", "strict")

    ok = [
        row("postgresql", "growth", "bounded"),
        row("postgresql", "kill", "bounded"),
        row("postgresql", "kill", "strict"),
    ]
    assert ci.judge_lifecycle(ok, ["postgresql"], both) == ([], [])
    assert len(ci.judge_lifecycle(ok[:2], ["postgresql"], both)[0]) == 1  # the strict check cell has no row
    assert (
        len(
            ci.judge_lifecycle([*ok[:2], row("postgresql", "kill", "strict", outcome="wrong")], ["postgresql"], both)[0]
        )
        == 1
    )
    assert (
        len(
            ci.judge_lifecycle([*ok[:2], row("postgresql", "kill", "strict", failures=["INV2"])], ["postgresql"], both)[
                0
            ]
        )
        == 1
    )
    assert (
        len(
            ci.judge_lifecycle([*ok[:2], row("postgresql", "kill", "strict", completed=False)], ["postgresql"], both)[0]
        )
        == 1
    )
    assert (
        len(
            ci.judge_lifecycle([*ok[:2], row("postgresql", "kill", "strict", settings_ok=False)], ["postgresql"], both)[
                0
            ]
        )
        == 1
    )
    assert ci.judge_lifecycle([], ["postgresql"], both)[0][0] == "no cell was run (no rows)"

    def only_bounded(b):
        return ("bounded",)

    assert ci.judge_lifecycle(
        [row("duckdb", "growth", "bounded"), row("duckdb", "kill", "bounded")], ["duckdb"], only_bounded
    ) == ([], [])

    # a registered INV3 finding of an engine with no multi-statement transaction passes and is printed; the collateral INV2 and INV5 of the same cut do not fail the cell
    def finding(**kw):
        base = {
            "outcome": "wrong",
            "completed": False,
            "transaction": "no multi-statement transaction",
            "summary": "INV2,INV3 failed in 9 kills",
        }
        return row("cratedb", "kill", "bounded", **{**base, **kw})

    cr = [row("cratedb", "growth", "bounded")]
    for fails in (
        ["INV3"],
        ["INV2", "INV3"],
        ["INV2", "INV3", "INV5"],
    ):  # rows of the original INV5 rule carry no `inv5_rule`
        problems, declared = ci.judge_lifecycle([*cr, finding(failures=fails)], ["cratedb"], only_bounded)
        assert problems == [] and len(declared) == 1 and declared[0][1].startswith("finding: ")
    for fails in (
        ["INV3"],
        ["INV2", "INV3"],
    ):  # under the rule of 2026-12-12 the in-window deletes are in INV2, never in INV5
        problems, declared = ci.judge_lifecycle(
            [*cr, finding(failures=fails, inv5_rule="2026-12-12")], ["cratedb"], only_bounded
        )
        assert problems == [] and len(declared) == 1 and declared[0][1].startswith("finding: ")
    # per kill: INV2 beside INV3 on the same kill is collateral, whatever the other kills did without failing
    ok_kills = [{"failures": []}, {"failures": ["INV2", "INV3"], "settings_ok": True}]
    problems, declared = ci.judge_lifecycle(
        [*cr, finding(failures=["INV2", "INV3"], kills=ok_kills)], ["cratedb"], only_bounded
    )
    assert problems == [] and len(declared) == 1
    # an unregistered violation still fails: another invariant, no INV3, an engine with a transaction, or a wrong setting
    for kw in (
        # the merged set looks like a finding, but kill 1 lost acknowledged writes out of window with a valid prefix (INV2 alone): a real loss
        {"failures": ["INV2", "INV3"], "kills": [{"failures": ["INV2"]}, {"failures": ["INV3"]}]},
        {"failures": ["INV2", "INV3"], "kills": [{"failures": []}, {"failures": ["INV2"]}, {"failures": ["INV3"]}]},
        {"failures": ["INV1", "INV3"]},
        {"failures": ["INV3", "INV4"]},
        {"failures": ["INV2"]},
        {"failures": ["INV2", "INV5"]},
        {
            "failures": ["INV2", "INV3", "INV5"],
            "inv5_rule": "2026-12-12",
        },  # an INV5 the new rule leaves is a row that came back
        {"failures": ["INV3"], "transaction": None},
        {"failures": ["INV3"], "settings_ok": False},
        {
            "failures": ["INV2", "INV3"],
            "kills": [{"settings_ok": True}, {"settings_ok": False, "failures": ["INV2", "INV3"]}],
        },  # a restart read back another setting
    ):
        assert len(ci.judge_lifecycle([*cr, finding(**kw)], ["cratedb"], only_bounded)[0]) == 1, kw

    # at strict the finding may carry INV3 alone
    def strict_row(fails):
        return row("cratedb", "kill", "strict", outcome="wrong", completed=False, transaction="x", failures=fails)

    def only_strict(b):
        return ("strict",)

    assert ci.judge_lifecycle([*cr, strict_row(["INV3"])], ["cratedb"], only_strict)[0] == []
    assert len(ci.judge_lifecycle([*cr, strict_row(["INV2", "INV3"])], ["cratedb"], only_strict)[0]) == 1


def test_an_engine_class_adds_its_own_packages_and_java_to_its_job():
    ci.registry("time_series")

    class Fake:
        EXTRA_DEPS = ["arcadedb-jvm==26.12.1.post1"]
        JAVA = "21"

    real = ci.registry
    ci.registry = lambda lane: {"fake": Fake}
    try:
        assert ci.engine_deps("time_series", ["fake"])[-1] == "arcadedb-jvm==26.12.1.post1"
        assert ci.engine_deps("time_series", ["fake"]).count("duckdb==2.0.1") == 1
    finally:
        ci.registry = real


def test_the_document_lane_arcadedb_embedded_has_a_job_with_its_wheel_and_java():
    job = next(j for j in ci.build_matrix()[0] if j["lane"] == "document" and j["name"] == "arcadedb_embedded")
    assert job["java"] == "21" and job["backends"] == "arcadedb_embedded"
    assert "arcadedb-jvm==26.12.1.post1" in ci.engine_deps("document", ["arcadedb_embedded"])


def test_the_text_search_lane_arcadedb_has_a_job_with_its_wheel_and_java():
    job = next(j for j in ci.build_matrix()[0] if j["lane"] == "text_search" and j["name"] == "arcadedb_embedded")
    assert job["java"] == "21" and "arcadedb-jvm==26.12.1.post1" in ci.engine_deps("text_search", ["arcadedb_embedded"])
    srv = next(j for j in ci.build_matrix()[0] if j["lane"] == "text_search" and j["name"] == "arcadedb_server")
    assert srv["java"] == "" and "@sha256:" in srv["pull_image"]


def test_the_text_search_lane_neo4j_has_a_job_with_its_driver():
    job = next(j for j in ci.build_matrix()[0] if j["lane"] == "text_search" and j["name"] == "neo4j")
    assert job["backends"] == "neo4j" and "neo4j==6.4.1" in ci.engine_deps("text_search", ["neo4j"])


def _rec(cls, ok=True, flag=None, back=None):
    return {
        "applied": cls,
        "settings_ok": ok,
        "differs": {} if ok else {"x": ("1", "2")},
        "row_fields": {"durability_readback": {"x": "1"} if back is None else back, "durability_flag": flag},
    }


def test_judge_readback_fails_a_class_that_differs_is_missing_or_was_not_read_back():
    both = {"bounded": _rec("bounded"), "strict": _rec("strict")}
    assert ci.judge_readback(both) == []
    # the setting read back differs from the one the class asks
    assert len(ci.judge_readback({**both, "strict": _rec("strict", ok=False)})) == 1
    # the engine ran in another class than the one applied
    assert len(ci.judge_readback({**both, "strict": {**_rec("strict"), "applied": "bounded"}})) == 1
    # a read-back that could not be taken
    assert len(ci.judge_readback({**both, "strict": _rec("strict", back={"error": "boom"})})) == 1
    # an empty read-back is a failure for an engine with a setting, and fine for a flagged one that has none
    assert len(ci.judge_readback({"bounded": _rec("bounded", back={}), "strict": both["strict"]})) == 1
    assert ci.judge_readback({"bounded": _rec("bounded", flag="stricter", back={})}) == []
    # nothing read back, no bounded, or no strict for an engine with a check cell
    assert ci.judge_readback({}) != [] and ci.judge_readback({"strict": both["strict"]}) != []
    assert len(ci.judge_readback({"bounded": both["bounded"]})) == 1
    # an engine flagged stricter has the one class
    assert ci.judge_readback({"bounded": _rec("bounded", flag="stricter")}) == []
    assert (
        ci.judge_readback(
            {"bounded": {**_rec("bounded"), "row_fields": {"durability_readback": {"x": 1}, "class_flag": "stricter"}}}
        )
        == []
    )


def test_the_jvm_engines_of_the_lanes_read_each_class_back_in_a_process_of_its_own():
    for lane, name in (
        ("key_value", "arcadedb_jvm"),
        ("document", "arcadedb_embedded"),
        ("graph", "arcadedb_embedded"),
    ):
        assert ci.engine_steps(lane, name)[-2:] == [
            ("readback", ["--only-class", "bounded"]),
            ("readback", ["--only-class", "strict"]),
        ], (lane, name)


def test_every_lane_that_writes_reads_the_class_back_in_its_smoke(tmp_path):
    for lane in ("document", "graph", "key_value"):
        name = next(iter(ci.registry(lane)))
        assert ci.engine_steps(lane, name)[-1][0] == "readback", lane
    assert set(ci.READBACK_LANES) == {"document", "graph", "key_value", "time_series", "cross_model"}
    (tmp_path / "durability_e.json").write_text(json.dumps({"bounded": _rec("bounded"), "strict": _rec("strict")}))
    (tmp_path / "durability_readback_e.json").write_text(json.dumps({"strict": _rec("strict", ok=False)}))
    assert len(ci.judge_readback(ci.read_readback(str(tmp_path), "e"))) == 1  # the later file's record of a class wins


def test_the_databases_that_are_no_longer_run_have_no_job():
    """humemai/mmdbbench#788: no job for a database that the next pass does not run; DuckDB has a job as a reference arm in the table lane and, as the second reference engine of its registration, in the time-series lane."""
    jobs, _ = ci.build_matrix()
    dropped = {
        "cratedb",
        "questdb",
        "memgraph",
        "duckdb_duckpgq",
        "postgresql_age",
        "lancedb",
        "chroma",
        "composed_sqlite_lance_ladybug",
    }
    assert not {j["name"] for j in jobs} & dropped
    for j in jobs:
        arms = j["backends"].split(",")
        assert "duckdb" not in arms or j["lane"] in ("table", "time_series"), j
        if j["lane"] == "vector":
            assert not set(arms) & {"sqlite_vec", "duckdb_vss", "redis", "mongodb", "ladybugdb"}, j
    assert next(j for j in jobs if j["lane"] == "table" and j["name"] == "reference")["backends"] == "sqlite,duckdb"
    assert next(j for j in jobs if j["lane"] == "vector" and j["name"] == "reference")["backends"] == "sqlite_vec1"


def test_the_text_search_job_builds_the_hybrid_store_before_it_qualifies():
    """T08 has a store of its own, built by `load --vectors` (#881): without that step every engine's T08 is `not run` in this job."""
    steps = ci.engine_steps("text_search", "sqlite")
    for cfg in ("aligned", "vendor"):
        args = ["--config", cfg, "--dataset", "nq"]
        order = [steps.index(s) for s in (("load", args), ("load", [*args, "--vectors"]), ("qualify", args))]
        assert order == sorted(order)
        assert ("load", ["--config", cfg, "--dataset", "cohere", "--vectors"]) not in steps


def test_asking_for_a_registry_again_does_not_lengthen_the_import_path():
    ci.registry("key_value")
    ci.registry("time_series")
    once = sorted(sys.path)
    for lane in ("key_value", "time_series", "key_value"):
        ci.registry(lane)
    assert sorted(sys.path) == once
    assert sys.path[0] == os.path.join(ci.HERE, ci.LANES["key_value"]["dir"])  # the lane asked for is searched first
    ci.registry("table")
    assert sys.path.count(os.path.join(ci.HERE, "table_lanes")) == 1
