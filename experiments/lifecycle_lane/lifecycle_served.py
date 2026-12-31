"""The container of a served engine of the lifecycle lane, and the kill the harness sends it (design 3.11, "Kill and continue").

A served engine is one container that holds the engine, with one bind-mounted data directory on the same disk as every other engine of the lane (never a volume of
the Docker daemon, which the harness could not size). The client is the worker process (`lifecycle_worker.py`): it holds the connection and nothing else. The fault is
`docker kill --signal KILL <name>` of the container, sent by the harness from outside; the harness then starts the same container again with `docker start`, so the
restart keeps the data directory, the flags, the cpuset, the memory cap and the published port, and the client reconnects (the worker's `open` waits for the server).

The harness kills only the container it started, by its own name, and never uses `docker restart` or `docker stop` for a fault.

An engine class with `child` has no container of its own (#1112): the whole cell runs in the database's image, the server is a child of the harness (`ChildBox`),
the fault is SIGKILL of the server's processes (`ChildServer.kill_server`) and the restart starts it again on the same data directory. The rows keep their fields:
`docker_kill_s` and `docker_start_s` are then the seconds of the kill and of starting the process.
"""

import os
import socket
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)
import table_core  # noqa: E402
import table_engines as tl  # noqa: E402
import hostjob  # noqa: E402  (after `table_engines`, which puts experiments/ on the path)
import one_container  # noqa: E402
import cell_budget  # noqa: E402
import vendor_memory  # noqa: E402

LABEL = tl.LABEL  # the label the driver recognizes as the study's own (`table_driver.foreign_containers`); another one makes the container foreign to a mixed pass
RUN_LABEL_KEY = "mmdb.lifecycle.run"
KILL_ARGS = ("kill", "--signal", "KILL")  # the whole of the fault (design 3.11)
ENDPOINT_ENV = "LIFELANE_ENDPOINT"  # `host:port` of the server, given to the worker that holds the client
SERVER_ENV = "LIFELANE_SERVER_FILE"  # of a `ChildBox`: the file with the running server's pid and log, so that the worker can see that it has ended
EXIT_WAIT_S = 60


def run_label():
    return f"{RUN_LABEL_KEY}={os.environ.get('LIFELANE_RUN_ID', 'manual')}"


def parse_docker_time(text):
    """The seconds since the epoch of a Docker timestamp (`2026-12-22T10:11:12.123456789Z`, the form of `State.FinishedAt`), or None for the zero time of a container that has not ended."""
    import datetime
    import re

    m = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z", (text or "").strip())
    if not m or m.group(1).startswith("0001-"):
        return None
    base = datetime.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    return base.timestamp() + (float("0." + m.group(2)) if m.group(2) else 0.0)


def at_perf(epoch_s):
    """A `time.time()` reading as a `time.perf_counter()` reading, so that a container's own times and the answer times of a worker can be set against the harness's clock."""
    return time.perf_counter() - (time.time() - epoch_s)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class DockerError(RuntimeError):
    pass


class ServedContainer:
    """One served engine's container. `spec` is what the engine class declares (`ServedLife.container`): `image`, `port` (inside the container), `mount` (where the data
    directory goes), `env`, `args` (after the image) and `host_user` (run as the user of the harness, so that the data directory stays ours to read and remove)."""

    def __init__(self, key, spec, data_dir, cpus=None, mem_gb=None, docker=("docker",)):
        self.key, self.spec, self.data_dir, self.cpus, self.mem_gb = key, spec, data_dir, cpus, mem_gb
        self.docker = list(docker)
        self.name = f"mmdb-life-{key}-{uuid.uuid4().hex[:8]}"
        self.port = free_port()
        self.created = False
        self.kills = []  # (name, seconds from the kill to the container being gone), one per kill
        self.last_kill = {}  # of the last kill: `docker_s` (the kill command and the wait for the exit), `finished_at` (the container's own end time, epoch seconds)
        self.last_start_s = None  # the seconds the last `docker start` (or `docker run`) command took
        self.started_at = None  # perf_counter of the container's own start (`State.StartedAt`): from here the server's own work (log replay, recovery) is what a recovery time measures
        self.start_lead_s = None  # how far `State.StartedAt` lies before the return of the last start command (the server already ran when the command returned)

    @property
    def endpoint(self):
        return f"127.0.0.1:{self.port}"

    def sh(self, *args, check=True):
        r = subprocess.run([*self.docker, *args], capture_output=True, text=True)
        if check and r.returncode:
            raise DockerError(f"docker {' '.join(args[:2])} failed: {(r.stderr or r.stdout).strip()[:300]}")
        return r

    def memory_floor_mb(self):
        return self.spec.get("memory_floor_mb")

    def run_args(self):
        sp = self.spec
        args = [
            "run",
            "-d",
            "--name",
            self.name,
            *tl.JOB_LABEL,
            "--label",
            LABEL,
            "--label",
            tl.RUN_LABEL,  # the run-owner label of the driver: `cleanup_run` and `sweep_ended` find the container of a killed run by it
            "--label",
            run_label(),
            "-p",
            f"127.0.0.1:{self.port}:{sp['port']}",
            "-v",
            f"{self.data_dir}:{sp['mount']}",
        ]
        if self.cpus:
            args += hostjob.container_cpu_flags(self.cpus)
        if self.mem_gb:
            limit = vendor_memory.container_memory(self, tl.docker_memory(self.mem_gb), int(self.mem_gb * 1024))
            args += tl.memory_flags(limit)
        if sp.get("host_user"):
            args += ["--user", f"{os.getuid()}:{os.getgid()}", "-v", "/etc/passwd:/etc/passwd:ro"]
        args += list(sp.get("extra", ()))
        env, server_args = dict(sp.get("env", {})), list(sp.get("args", ()))
        if (
            sp.get("of_cpus") and self.cpus
        ):  # what follows the cores of the placement: more environment and server flags
            more_env, more_args = sp["of_cpus"](self.cpus)
            env.update(more_env)
            server_args += more_args
        for k, v in env.items():
            args += ["-e", f"{k}={v}"]
        return args + [sp["image"], *server_args]

    def start(self):
        """Create the container and start it (the first start of a life)."""
        os.makedirs(self.data_dir, exist_ok=True)
        if self.spec.get("world_writable"):
            os.chmod(
                self.data_dir, 0o777
            )  # an image that runs as its own user (not `host_user`) must be able to write the bind-mounted directory
        self.created = True  # recorded before the call, so that `remove` cleans up however `docker run` ends
        t = time.perf_counter()
        self.sh(*self.run_args())
        self._started(t)

    def _started(self, t_cmd):
        """Record a start: the command's seconds (`last_start_s`) and the container's own start time (`started_at`, from `State.StartedAt`; the return of the command if Docker gives none)."""
        returned = time.perf_counter()
        self.last_start_s = returned - t_cmd
        r = self.sh("inspect", "-f", "{{.State.StartedAt}}", self.name, check=False)
        epoch = parse_docker_time(r.stdout) if r.returncode == 0 else None
        self.started_at = min(at_perf(epoch), returned) if epoch is not None else returned
        self.start_lead_s = returned - self.started_at

    def running(self):
        r = self.sh("inspect", "-f", "{{.State.Running}}", self.name, check=False)
        return r.returncode == 0 and r.stdout.strip() == "true"

    def finished_at(self):
        """The container's own end time (`State.FinishedAt`, epoch seconds): when the server really stopped, not when the harness found out."""
        r = self.sh("inspect", "-f", "{{.State.FinishedAt}}", self.name, check=False)
        return parse_docker_time(r.stdout) if r.returncode == 0 else None

    def kill(self):
        """SIGKILL of this container, then wait until it has exited. Returns the seconds from the kill to the exit; `last_kill` keeps them and the container's real end time
        (`finished_at`), which is the moment of the fault: the Docker commands before it are the harness's, and they are reported on their own (#879)."""
        t = time.perf_counter()
        self.sh(*KILL_ARGS, self.name)
        deadline = time.monotonic() + EXIT_WAIT_S
        while self.running():
            if time.monotonic() > deadline:
                raise DockerError(f"container {self.name} still running {EXIT_WAIT_S} s after the kill")
            time.sleep(0.05)
        self.kills.append((self.name, time.perf_counter() - t))
        self.last_kill = {"docker_s": self.kills[-1][1], "finished_at": self.finished_at()}
        return self.kills[-1][1]

    def restart(self):
        """Start the same container again after a kill or a clean stop: same data directory, flags, cpuset, memory cap and port. The seconds of the command are `last_start_s`."""
        t = time.perf_counter()
        self.sh("start", self.name)
        self._started(t)

    def stop(self, grace_s=120):
        """A clean stop (the image's stop signal, then SIGKILL after `grace_s`). Returns the seconds it took."""
        t = time.perf_counter()
        self.sh("stop", "-t", str(grace_s), self.name)
        return time.perf_counter() - t

    def remove(self):
        if self.created:
            # the kill life removes its container before a row is written: an out-of-memory kill is left for the driver to read (#952)
            if self.server_stats().get("server_oom_killed"):
                table_core.publish_cap_row({"server_oom_killed": True}, ".oom")
            self.sh("rm", "-f", "-v", self.name, check=False)
            self.created = False

    def server_stats(self):
        """The container's out-of-memory flag and cgroup peak, read while it still exists (before `remove`): a server killed at a calibration's first cap is a breach (#676)."""
        if not self.created:
            return {}
        r = self.sh("inspect", "-f", "{{.Id}} {{.State.OOMKilled}}", self.name, check=False)
        if r.returncode or len(r.stdout.split()) != 2:
            return {"server_stats_error": (r.stderr or r.stdout).strip()[:120]}
        cid, oom = r.stdout.split()
        swap = tl.memory_peak.container_swap_max(cid)
        return {
            "server_oom_killed": oom == "true",
            "server_mem_peak_mib": tl.memory_peak.container_peak_mib(cid),
            **({} if swap is None else {"server_swap_max_bytes": swap}),
            **tl.memory_peak.split_fields("server_end", tl.memory_peak.container_split_mib(cid)),
        }

    def logs_tail(self, n=5):
        return self.sh("logs", "--tail", str(n), self.name, check=False).stderr[-300:]


class ChildBox:
    """A served engine's server as a child of the harness in the test's one container, with the interface of `ServedContainer`. The class gives
    `child(durability, mem_gb)`: (a `table_engines.ChildServer`, a function that starts it on a data directory without waiting, the port it listens on)."""

    def __init__(self, cls, durability, data_dir, mem_gb=None):
        self.data_dir = data_dir
        self.server, self.launch, self.port = cls.child(durability, mem_gb)
        self.state_file = os.path.abspath(data_dir) + ".server"
        self.created = False
        self.kills, self.last_kill = [], {}
        self.last_start_s = self.started_at = self.start_lead_s = None
        self.member = None

    @property
    def endpoint(self):
        return f"127.0.0.1:{self.port}"

    @property
    def pid(self):
        return self.server.server.pid

    def env(self):
        """What the worker that holds the client is given."""
        return {ENDPOINT_ENV: self.endpoint, SERVER_ENV: self.state_file}

    def start(self):
        os.makedirs(self.data_dir, exist_ok=True)
        self.created = True
        self.restart()

    def restart(self):
        """Start the server on the data directory: the first time, after a kill, or after a clean stop."""
        t = time.perf_counter()
        self.launch(os.path.abspath(self.data_dir))
        returned = time.perf_counter()
        self.last_start_s, self.started_at, self.start_lead_s = returned - t, t, returned - t
        if hostjob.DRIVER_SCOPE_ENV in os.environ:
            # every start, not the first alone: the server that runs the work is often a restarted one. About 1 ms of the server's own start-up
            self.member = cell_budget.scoped_pair(self.pid)["server"]
        with open(self.state_file + ".tmp", "w") as fh:
            fh.write(f"{self.server.server.pid}\n{self.server.server_log}\n")
        os.replace(self.state_file + ".tmp", self.state_file)

    def running(self):
        return self.server.server is not None and self.server.server.poll() is None

    def kill(self):
        """The fault. Returns the seconds from the kill until every process of the server was gone."""
        t = time.perf_counter()
        killed_at = self.server.kill_server()
        self.kills.append((self.server.name, time.perf_counter() - t))
        self.last_kill = {"docker_s": self.kills[-1][1], "finished_at": killed_at}
        return self.kills[-1][1]

    def stop(self, grace_s=None):
        """A clean stop (the server's own stop signal); one that had to be killed raises. Returns the seconds it took."""
        t = time.perf_counter()
        self.server.stop_server()
        return time.perf_counter() - t

    def remove(self):
        if self.created:
            if self.running():
                self.server.kill_server()
            self.created = False

    def server_stats(self):
        """No memory figure of its own: the server is in the container whose peak is the test's. Only a kernel out-of-memory kill there is reported."""
        kills = tl.memory_peak.oom_kill_count() if one_container.inside() else None
        return {} if kills is None else {"server_oom_killed": kills > 0}


def box(engine, cls, durability, data_dir, cpus=None, mem_gb=None):
    """The server of one life of `engine`: a child process in the test's container, or a container of its own."""
    if hasattr(cls, "child"):
        return ChildBox(cls, durability, data_dir, mem_gb)
    return ServedContainer(engine, cls.container(durability, mem_gb), data_dir, cpus, mem_gb)


def box_env(box_):
    return box_.env() if isinstance(box_, ChildBox) else {ENDPOINT_ENV: box_.endpoint}
