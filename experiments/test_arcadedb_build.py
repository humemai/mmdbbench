"""The four ArcadeDB versions (humemai/mmdbbench#788): the names of each lane, the settings the native server takes, and the registries that hold them."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import adapter_ci as ci  # noqa: E402
import arcadedb_build as ab  # noqa: E402


def test_the_native_server_gets_the_tokens_it_can_take_and_the_rest_are_named():
    kept, dropped = ab.native_tokens(
        "-Xmx3g -XX:+UseG1GC -Darcadedb.server.rootPassword=x -Darcadedb.txWalFlush=1 -Darcadedb.txWalFlush=0"
    )
    assert kept == [
        "-Xmx3g",
        "-Darcadedb.server.rootPassword=x",
        "-Darcadedb.txWalFlush=0",
    ]  # the JVM keeps the last of a setting, the native executable the first: the last wins here
    assert dropped == ["-XX:+UseG1GC"]
    assert ab.env_args("native", "-Xmx3g") == [] and ab.command_args("jvm", "-Xmx3g") == []
    assert ab.env_args("jvm", "-Xmx3g")[1] == "JAVA_OPTS=-Xmx3g" and ab.command_args("native", "-Xmx3g") == ["-Xmx3g"]
    assert ab.identity("server", "native", "-Xmx1g -XX:MaxRAMPercentage=75")["arcadedb_dropped_flags"] == [
        "-XX:MaxRAMPercentage=75"
    ]


def test_the_pins_of_the_two_images_are_digests_and_the_wheels_are_the_two_packages():
    assert all("@sha256:" in i for i in ab.IMAGES.values()) and ab.IMAGES["jvm"] != ab.IMAGES["native"]
    assert (
        ab.wheel_dep("jvm") == "arcadedb-jvm==" + ab.WHEEL_RELEASE
        and ab.wheel_dep("native") == "arcadedb==" + ab.WHEEL_RELEASE
    )


def test_selection_main_is_embedded_native_and_server_jvm_and_four_is_all():
    for lane, table in ab.VERSIONS.items():
        assert len(set(table.values())) == 4, lane
        assert ab.names(lane, "main") == [table[("embedded", "native")], table[("server", "jvm")]]
        assert sorted(ab.names(lane, "four")) == sorted(table.values())
        assert ab.names(lane, "server-native") == [table[("server", "native")]]
    with pytest.raises(ValueError):
        ab.names("table", "embedded-gpu")


def test_every_lane_registry_holds_the_four_names_and_each_class_says_its_version():
    for lane, table in ab.VERSIONS.items():
        if lane == "vector":
            continue  # the arms of the vector lane are checked in test_vector_lane_engines_and_cell.py
        engines = ci.registry(lane)
        for (form, build), name in table.items():
            cls = engines[name]
            assert (cls.FORM if hasattr(cls, "FORM") else form) == form, (lane, name)
            assert getattr(cls, "ARCADEDB_BUILD", build) == build, (lane, name)
            assert cls.name == name
            if form == "embedded":
                assert [d for d in cls.EXTRA_DEPS if d.startswith("arcadedb")] == [ab.wheel_dep(build)], (lane, name)
            else:
                assert cls.IMAGE.endswith(ab.image(build).split("@")[-1]) or os.environ.get("KV_ARCADEDB_IMAGE"), (
                    lane,
                    name,
                )


def test_the_matrix_selects_the_four_versions_on_their_own():
    jobs = [j for j in ci.build_matrix()[0] if j["lane"] in ab.VERSIONS]
    four = {(j["lane"], j["name"]) for j in jobs if j["name"] in ab.names(j["lane"], "four")}
    assert len(four) == 32  # eight lanes (the lifecycle lane too), four versions
    server_native = [j for j in jobs if j["name"] == ab.VERSIONS[j["lane"]][("server", "native")]]
    # the native server job pulls the JVM image too (the volume copy and the size check run in it), except the vector lane, which copies no volume
    both = f"{ab.image('native')} {ab.image('jvm')}"
    assert len(server_native) == 8
    assert all(j["pull_image"] == (ab.image("native") if j["lane"] == "vector" else both) for j in server_native)


def test_a_password_never_reaches_the_dropped_flags_and_only_xx_flags_do():
    opts = "-Xmx1g -Darcadedb.server.rootPassword=pass word -XX:MaxRAMPercentage=75 -Darcadedb.txWalFlush=1 -Dx=1"
    assert ab.dropped_flags("native", opts) == [
        "-XX:MaxRAMPercentage=75"
    ]  # `word` (the rest of a split password) and the -D tokens are not copied
    assert ab.identity("server", "native", opts)["arcadedb_dropped_flags"] == ["-XX:MaxRAMPercentage=75"]
    assert ab.dropped_flags("jvm", opts) == []


def test_a_row_reports_the_digest_of_the_image_that_really_ran():
    other = "arcadedata/arcadedb@sha256:" + "ab" * 32
    assert ab.identity("server", "jvm", "", other)["arcadedb_package"] == "sha256:" + "ab" * 32
    assert ab.identity("server", "jvm")["arcadedb_package"] == ab.image("jvm").split("@")[-1]
    import graph_engine_arcadedb as ga

    cls = ga.GraphArcadeServer
    got = type("G", (cls,), {"IMAGE": other, "read_wal_flush": lambda self: 0, "java_opts": lambda self: ""})
    assert got.identity(got.__new__(got))["arcadedb_package"] == "sha256:" + "ab" * 32


def test_the_availability_check_names_the_jvm_image_the_copy_needs(monkeypatch):
    import subprocess

    present = {ab.image("native")}

    def fake(argv, **kw):
        return subprocess.CompletedProcess(argv, 0 if argv[-1] in present else 1, "", "")

    monkeypatch.setattr(subprocess, "run", fake)
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/docker")
    reason = ab.images_reason(ab.image("native"))
    assert ab.image("jvm") in reason and "volume copy" in reason and "size check" in reason
    present.add(ab.image("jvm"))
    assert ab.images_reason(ab.image("native")) is None
    present.discard(ab.image("native"))
    assert ab.image("native") in ab.images_reason(ab.image("native"))


def test_a_job_whose_image_is_missing_fails_at_the_start_with_the_reason(monkeypatch, tmp_path):
    """The load of a served class skips with exit 0 when its image is absent; the job names the reason before the first step instead of failing three steps later."""
    monkeypatch.setattr(ab, "images_reason", lambda ref: f"the image {ref} is not present")
    monkeypatch.setattr(ci, "uv", lambda *a, **k: pytest.fail("a step ran although the image is missing"))
    assert ci.run_job("key_value", ["arcadedb_server_native"], str(tmp_path), False, "0", 3) != 0


def test_every_lane_class_that_posts_to_the_batch_endpoint_raises_the_body_limit():
    """The load is one streamed request, and the server refuses more than 100 MiB by default (the LDBC SF1 graph is larger, the smoke's data is not, so only a full load shows it).
    The lane files in the folders, which test_overrides.py does not scan: a new one that posts to the endpoint fails here until its class carries the limit."""
    import pathlib
    import re

    import cross_model_engines as cm
    import graph_engine_arcadedb as ga
    import runner
    from vector_lane import engines as ve

    assert ab.HTTP_BODY_MAX_OPT == runner.HTTP_BODY_MAX_OPT
    posting = {
        f.name
        for f in pathlib.Path(HERE).glob("*/*.py")
        if not f.name.startswith("test_") and re.search(r"/api/v1/batch/\{", f.read_text(encoding="utf-8"))
    }
    assert posting == {"graph_engine_arcadedb.py", "engines.py"}, posting  # `engines.py` is the vector lane's
    served = [cls(mem_gb=4) for cls in (ga.GraphArcadeServer, cm.CmArcadeServer)]
    served.append(ve.ArcadeServer(ve.Config(8, "l2", 2, mem_gib=4)))
    for eng in served:
        cls, opts = type(eng), eng.java_opts()
        assert opts.split().count(ab.HTTP_BODY_MAX_OPT) == 1, cls
        for build in ab.BUILDS:
            launched = " ".join(ab.env_args(build, opts) + ab.command_args(build, opts))
            assert launched.count(ab.HTTP_BODY_MAX_OPT) == 1, (cls, build)
