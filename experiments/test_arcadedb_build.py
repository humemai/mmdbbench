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
    assert ab.wheel_dep("jvm") == "arcadedb-jvm==" + ab.RELEASE and ab.wheel_dep("native") == "arcadedb==" + ab.RELEASE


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
    assert len(four) == 28  # seven lanes, four versions
    server_native = [j for j in jobs if j["name"] == ab.VERSIONS[j["lane"]][("server", "native")]]
    assert len(server_native) == 7 and all(j["pull_image"] == ab.image("native") for j in server_native)
