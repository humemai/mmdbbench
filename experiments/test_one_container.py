"""One container for one test (humemai/mmdbbench#1112): the flags of its `docker run`, and which databases have moved into it."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "table_lanes")]

import hostjob  # noqa: E402
import one_container  # noqa: E402
import table_engines  # noqa: E402

CID = "a" * 64


def make(tmp_path, **env):
    work = tmp_path / "work"
    work.mkdir()
    return one_container.command(
        ["nice", "-n", "5", sys.executable, "cli.py"],
        image="image@sha256:" + "0" * 64,
        cidfile=str(work / "run.cid"),
        cpus="0-3",
        memory_mib=2048,
        cores=2,
        python=sys.executable,
        env=env,
        rw=[str(work)],
        labels=("mmdb.table_lanes=1",),
    )


def test_one_quota_one_memory_ceiling_and_no_swap(tmp_path):
    cmd = make(tmp_path)
    after = {a: b for a, b in zip(cmd, cmd[1:])}
    assert after["--memory"] == after["--memory-swap"] == "2048m"
    assert after["--cpuset-cpus"] == "0-3" and after["--cpu-quota"] == str(2 * hostjob.CPU_PERIOD_US)
    assert after["--entrypoint"] == "nice" and cmd[-5:] == [
        "image@sha256:" + "0" * 64,
        "-n",
        "5",
        sys.executable,
        "cli.py",
    ]
    assert {"--network=none", "--pid=host", "--cgroupns=host", "--cap-drop=ALL"} <= set(cmd)


def test_only_the_harness_variables_go_in_and_no_scope_of_the_host(tmp_path):
    cmd = make(tmp_path, TABLELANES_RUN_ID="r", SECRET_TOKEN="x", PATH="/bin", MMDB_DRIVER_SCOPE="mmdb-r.scope")
    env = dict(b.split("=", 1) for a, b in zip(cmd, cmd[1:]) if a == "--env")
    assert env["TABLELANES_RUN_ID"] == "r" and env["MMDB_HELPER_CPUS"] == "0-3"
    assert not {"SECRET_TOKEN", "PATH", "MMDB_DRIVER_SCOPE"} & env.keys()


def test_the_container_names_its_own_scope(tmp_path):
    (tmp_path / "id").write_text(CID)
    env = {one_container.ID_FILE_ENV: str(tmp_path / "id")}
    one_container.adopt(env)
    assert env[hostjob.DRIVER_SCOPE_ENV] == f"docker-{CID}.scope"
    (tmp_path / "id").write_text("short")
    with pytest.raises(ValueError):
        one_container.adopt(env)


@pytest.mark.parametrize("cli", one_container.POSTGRES_CLIS)
def test_postgresql_has_moved_in_the_lanes_that_share_its_class(cli):
    assert one_container.image_for("/x/" + cli, "postgresql") == table_engines.PG_IMAGE
    assert one_container.image_for("/x/" + cli, "mongodb") is None


def test_another_lane_keeps_its_own_launch():
    assert one_container.image_for("/x/cross_model_cli.py", "postgresql") is None


def test_the_server_never_starts_on_the_host(monkeypatch, tmp_path):
    monkeypatch.delenv(one_container.ID_FILE_ENV, raising=False)
    with pytest.raises(RuntimeError, match="one container"):
        table_engines.PostgresEngine()._start(str(tmp_path))


def test_a_volume_of_an_earlier_harness_is_refused(tmp_path):
    (tmp_path / "store.json").write_text('{"volume": "v", "image": "%s"}' % table_engines.PG_IMAGE)
    with pytest.raises(RuntimeError, match="reload"):
        table_engines.PostgresEngine().clone_store(str(tmp_path), str(tmp_path / "run"))


def test_a_test_in_one_container_is_charged_once():
    import table_driver

    ctx = {"served_backends": ["postgresql", "mongodb"]}
    cells = {"a": {"backend": "postgresql"}, "b": {"backend": "mongodb"}}
    assert table_driver.queue_weights(ctx, cells) == {"b": 2}
