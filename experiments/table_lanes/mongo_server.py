"""The MongoDB server of the lanes: a child of the driver, inside the test's one container, which is the pinned MongoDB image (`one_container`, humemai/mmdbbench#1112).
Every lane that runs `mongod` starts it here; each gives its own settings as flags.

The container has the host's cgroup namespace, where `mongod` finds no memory limit and takes its memory-derived defaults from the whole host. `memory_args` sets
those defaults to what `mongod` 9.0.9 computes under a limit of the test's memory, as its own container gave it until #1112 (measured with `getParameter`)."""

import ctypes
import multiprocessing
import os
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time

import cell_budget
import one_container
import table_engines as tl

PORT = 27017
START_S = 600
PORT_FREE_S = 120
REPLSET = "rs0"


def host_mib(meminfo="/proc/meminfo"):
    """The memory `mongod` sees without a limit: the host's `MemTotal`."""
    with open(meminfo) as fh:
        return next(int(line.split()[1]) for line in fh if line.startswith("MemTotal:")) / 1024


def memory_params(limit_mib, total_mib):
    """{parameter: value}: the defaults of `mongod` 9.0.9 under a memory limit of `limit_mib` on a host of `total_mib`."""
    limit = int(limit_mib * 2**20)
    share = limit_mib / total_mib  # a percentage is of the host's memory here: scaled, it names the same bytes
    return {
        "internalQueryMaxMemoryUsageBytesPerOperation": max(2**30, limit // 5),
        "tcmallocMaxPerCPUCacheSize": min(64 * 2**20, limit // 64),
        "planCacheSize": f"{limit_mib * 0.05:.1f}MB",  # 5%
        "spillWiredTigerCacheSizeMaxMB": min(1000, max(100, int(limit_mib * 0.025))),  # 2.5%, at least 100 MB
        "queryMemoryLoadSheddingHighMarkPercent": max(
            1, round(85 * share)
        ),  # an integer: to half a percent of the host
        "maxIteratorsMemoryUsagePercentage": round(0.1 * share, 6),
    }


def limit_mib(mem_gb):
    """The limit the server's own container had (`table_engines.docker_memory`), in MiB."""
    limit = tl.docker_memory(mem_gb)
    return float(limit[:-1]) * (1024 if limit[-1] == "g" else 1)


def memory_args(mem_gb, total_mib=None):
    params = memory_params(limit_mib(mem_gb), total_mib or host_mib())
    return [x for k, v in params.items() for x in ("--setParameter", f"{k}={v}")]


def wait_port_free(port=PORT, seconds=PORT_FREE_S):
    """Wait until nothing listens on `port`. A server that was killed with the child that started it (`_tie_to_caller`) ends a moment later, and the next
    one would fail to start, or its readiness check would reach the old one."""
    deadline = time.time() + seconds
    while True:
        with socket.socket() as s:
            s.settimeout(1)
            if s.connect_ex(("127.0.0.1", port)):
                return
        if time.time() > deadline:
            raise RuntimeError(f"port {port} is still taken after {seconds} s: an earlier server has not ended")
        time.sleep(0.1)


def unavailable_reason(image):
    """Why a `mongod` of `image` cannot start, or None. In the test's container the image is the container's own, and there is no docker to ask."""
    import importlib.util

    if importlib.util.find_spec("pymongo") is None:
        return "the pymongo package is not installed in this environment"
    if one_container.inside():
        return None
    if not shutil.which("docker"):
        return "docker is not available"
    if subprocess.run(["docker", "image", "inspect", image], capture_output=True, text=True).returncode:
        return f"the image {image} is not present (docker pull it)"
    return None


_LIBC = ctypes.CDLL(None, use_errno=True)


def _end_with_caller():
    """In the new process, before `exec`: SIGKILL it when the process that started it ends (`prctl(PR_SET_PDEATHSIG)`)."""
    _LIBC.prctl(1, signal.SIGKILL)


def _tie_to_caller():
    """`_end_with_caller` for a server that a forked child of the driver starts (a graph query check, which is ended at its cap: before #1112 its server went
    with its container), and None elsewhere. The signal follows the starting thread, so only a main thread ties."""
    forked = multiprocessing.parent_process() is not None and threading.current_thread() is threading.main_thread()
    return _end_with_caller if forked else None


class MongoServer(tl.ChildServer):
    """A class gives `IMAGE` and `mem_gb`, and lists this base before its `Engine`. Its data is a directory of the store folder (or of the run folder)."""

    name = "mongodb"
    DATA_DIR = "mongodata"
    server_log = None
    _running = None  # the engine of this process whose server holds the port
    _suspended = None  # the engine whose server this one stopped, to start again at its close
    _started = None  # (data, args) of the last start

    def _take_port(self):
        """Every server here listens on the one port, which a replica set's stored configuration names. A query check opens a writable copy while its loaded
        store is open (each had a container of its own before #1112): the earlier server is stopped cleanly, and `_give_back` starts it again."""
        other = MongoServer._running
        if other is not None and other is not self and other.server is not None:
            other.stop_server()
            self._suspended = other
        MongoServer._running = self

    def _give_back(self):
        other, self._suspended = self._suspended, None
        if MongoServer._running is self:
            MongoServer._running = None
        if other is not None and other._started:  # not closed in the meantime
            MongoServer._running = other
            other._resume()

    def _resume(self):
        self.start_server(*self._started)

    def command(self, data, args):
        """(the command line, the environment) of the server on the data directory `data`."""
        argv = ["docker-entrypoint.sh", "mongod", "--dbpath", data, "--port", str(PORT), *args]
        return argv, None

    def _launch(self, data, args):
        """Start the server on the data directory `data` without waiting for it, with the image's entry point, as `docker run` did."""
        if not one_container.inside():
            raise RuntimeError("a MongoDB server of this lane starts inside the test's one container (`one_container`)")
        argv, env = self.command(data, [*args, *memory_args(self.mem_gb)])
        wait_port_free()
        self.server_log = os.path.join(tempfile.gettempdir(), "mongod.log")  # the container's own /tmp
        with open(self.server_log, "ab") as log:
            self.server = subprocess.Popen(
                argv, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, preexec_fn=_tie_to_caller()
            )

    def log_tail(self, n=500):
        if not self.server_log:
            return ""  # the caller started the server, and holds its log
        with open(self.server_log, "rb") as fh:
            fh.seek(max(0, os.fstat(fh.fileno()).st_size - n))
            return fh.read().decode(errors="replace")

    def start_server(self, data, args):
        """`_launch`, then wait until the server answers a ping."""
        import pymongo

        self._take_port()
        self._started = (data, args)
        self._launch(data, args)
        self.port = PORT
        cl = pymongo.MongoClient(
            f"mongodb://127.0.0.1:{PORT}/?directConnection=true",
            serverSelectionTimeoutMS=3000,
            retryReads=False,
            retryWrites=False,
        )
        deadline = time.time() + START_S
        try:
            while True:
                try:
                    cl.admin.command("ping")
                    break
                except pymongo.errors.OperationFailure:
                    break  # it answered: a server with access control refuses a command of no user
                except pymongo.errors.PyMongoError:
                    if self.server.poll() is not None or time.time() > deadline:
                        raise RuntimeError("mongod did not start: " + self.log_tail()) from None
                    time.sleep(0.5)
        finally:
            cl.close()
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]

    def close_server(self):
        """The end of a run: its data is thrown away, so the server is killed. A store that is kept gets a clean stop."""
        keep = getattr(self, "keep_store", False)
        try:
            if self.server is not None and self.server.poll() is None:
                if keep:
                    self.stop_server()
                else:
                    self.kill_server()
        finally:
            self.server = self._started = None
            if getattr(self, "run_vol", None) and not keep:
                shutil.rmtree(self.run_vol, ignore_errors=True)
                self.run_vol = None
            self._give_back()

    def drop_golden(self, golden):
        """A failed load leaves no server and no data directory."""
        if self.server is not None and self.server.poll() is None:
            self.kill_server()
        self.server = self._started = None
        shutil.rmtree(golden, ignore_errors=True)
        self._give_back()
