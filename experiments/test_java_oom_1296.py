"""humemai/mmdbbench#1296: a Java server whose heap ran out is not killed by the kernel; its log says it, and that is `out of memory` all the same."""

import os
from types import SimpleNamespace

import memory_peak
from table_lanes import table_core as core
from vector_lane import containers

JVM = "java.lang.OutOfMemoryError: Java heap space\nTerminating due to java.lang.OutOfMemoryError: Java heap space\n"
NATIVE = "java.lang.OutOfMemoryError: Garbage-collected heap size exceeded.\n"
FLAGS = '{"message":"JVM arguments [-XX:+HeapDumpOnOutOfMemoryError, -XX:+ExitOnOutOfMemoryError]"}\n'


def cgroup(tmp_path, monkeypatch):
    """A readable cgroup with no kernel kill, and an empty list of server logs."""
    monkeypatch.setenv(memory_peak.JAVA_LOGS_ENV, str(tmp_path / "logs"))
    monkeypatch.setattr(memory_peak, "_cgroup_of", lambda *a: "/x")
    monkeypatch.setattr(memory_peak, "_oom_kills", lambda d: 0)
    log = tmp_path / "server.log"
    log.write_text(FLAGS)
    memory_peak.watch_java_log(str(log))
    return log


def test_a_child_servers_heap_running_out_is_out_of_memory(tmp_path, monkeypatch):
    log = cgroup(tmp_path, monkeypatch)
    assert memory_peak.oom_kill_count() == 0  # the flags of a JVM are no error
    before = core.kill_baseline()
    assert core.stopped_outcome(fallback="error", before=before) == "error"
    with open(log, "a") as f:
        f.write(NATIVE)
    assert core.stopped_outcome(fallback="error", before=before) == "out of memory"
    # a query that starts after it is not named for it
    assert core.stopped_outcome(fallback="error", before=core.kill_baseline()) == "error"


def test_the_log_of_a_server_container_says_it_ran_out(monkeypatch):
    def run(log):
        def fake(cmd, **kw):
            if cmd[1] == "inspect":
                return SimpleNamespace(returncode=0, stdout="false\n", stderr="")
            assert cmd[1:2] == ["exec", cmd[2]] and "java-server-logs" in cmd[-1]  # the child server's log, read inside
            return SimpleNamespace(returncode=0 if "java.lang.OutOfMemoryError" in log else 1, stdout="", stderr="")

        return fake

    assert containers.oomed("s", run(JVM))
    assert containers.oomed("s", run(NATIVE))
    assert not containers.oomed("s", run(FLAGS))
    monkeypatch.setattr(containers, "labelled", lambda r: [("cid", str(os.getpid()), "0")])
    assert containers.oom_under(os.getpid(), run(JVM))
