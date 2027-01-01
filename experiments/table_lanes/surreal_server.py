"""The SurrealDB server of the lanes: a child of the driver, inside the test's one container, which is the pinned SurrealDB image (`one_container`,
humemai/mmdbbench#1112). The table, document, graph, key-value, time-series, text-search, cross-model and lifecycle lanes start it here, on the RocksDB path of
`surreal start` in a data directory, with the class's `sync` option.

The server sizes its block cache and value log files from the memory limit of its cgroup, and reads it the same with the host's cgroup namespace as with one of
its own (measured on 4.1.5 at 2 and 8 GiB), so the test's limit gives it what the limit of its own container gave it. `SURREAL_MEMORY_LIMIT` is set as before."""

import multiprocessing
import os
import shutil
import subprocess
import tempfile
import time

import cell_budget
import mongo_server
import one_container
import surreal_common
import table_engines as tl

PORT = 8000  # the image's own `SURREAL_BIND`
START_S = 600


def apparent_bytes(path):
    """What `du -sb` gives: the sizes of the files and folders under `path`, links not followed."""
    total = os.lstat(path).st_size
    for folder, folders, files in os.walk(path):
        for name in (*folders, *files):
            try:
                total += os.lstat(os.path.join(folder, name)).st_size
            except FileNotFoundError:  # a running server removed it (compaction)
                pass
    return total


def unavailable_reason(image):
    """Why a `surreal` of `image` cannot start, or None. In the test's container the image is the container's own, and there is no docker to ask."""
    import importlib.util

    if importlib.util.find_spec("surrealdb") is None:
        return "the surrealdb package is not installed in this environment"
    if one_container.inside():
        return None
    if not shutil.which("docker"):
        return "docker is not available"
    if subprocess.run(["docker", "image", "inspect", image], capture_output=True, text=True).returncode:
        return f"the image {image} is not present (docker pull it)"
    return None


def environment(mem_gb, environ=None):
    """The environment of the server: that of the container (the image's `SURREAL_BIND` among it) and the query memory, and no other `SURREAL_` variable of the
    driver."""
    env = os.environ if environ is None else environ
    own = {k: v for k, v in env.items() if not k.startswith("SURREAL_") or k == "SURREAL_BIND"}
    return {**own, **surreal_common.query_memory_env(mem_gb)}


class SurrealServer(tl.ChildServer):
    """A class gives `IMAGE` and `mem_gb`, and lists this base before its `Engine`. Its data is a directory of the store folder (or of the run folder)."""

    name = "surrealdb"
    DATA_DIR = "surrealdata"
    server_log = None
    _running = None  # the engine of this process whose server holds the port
    _suspended = None  # the engine whose server this one stopped, to start again at its close
    _started = None  # (data, sync, connect) of the last start

    def _launch(self, data, sync):
        """Start `surreal` on the data directory `data` without waiting for it. Its log goes on through a restart, as a container's does."""
        if not one_container.inside():
            raise RuntimeError(
                "a SurrealDB server of this lane starts inside the test's one container (`one_container`)"
            )
        if not self.server_log:
            handle, self.server_log = tempfile.mkstemp(prefix="surreal-", suffix=".log")  # the container's own /tmp
            os.close(handle)
        argv = ["/surreal", "start", "--user", "root", "--pass", "root", "--log", "info", "--no-banner"]
        # a forked child of the driver (a graph query check, ended at its cap) takes its server with it
        forked = multiprocessing.parent_process() is not None
        mongo_server.wait_port_free(PORT)  # a server ended with its child may still hold it
        with open(self.server_log, "ab") as log:
            self.server = subprocess.Popen(
                [*argv, f"rocksdb:{data}/db?sync={sync}"],
                env=environment(self.mem_gb),
                cwd="/",
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                preexec_fn=mongo_server._tie_to_caller() if forked else None,
            )

    def _log(self):
        if not self.server_log:
            return ""
        with open(self.server_log, "rb") as fh:
            return fh.read().decode(errors="replace")

    def start_server(self, data, sync, connect):
        """`_launch`, then wait until `connect(url)` returns a client, which is returned."""
        self._take_port()
        self.server_log = None
        self._started = (data, sync, connect)
        self._launch(data, sync)
        deadline = time.time() + START_S
        while True:
            try:
                client = connect(f"ws://127.0.0.1:{PORT}/rpc")
                break
            except Exception:
                if self.server.poll() is not None or time.time() > deadline:
                    raise RuntimeError("surrealdb did not start: " + self._log()[-400:]) from None
                time.sleep(0.5)
        self.port = PORT
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]
        return client

    def _take_port(self):
        """Every server here listens on the image's port. A query check opens a writable copy while its loaded store is open (each had a container, and its
        memory, of its own before #1112): the earlier server is stopped cleanly, and `_give_back` starts it again with a new client."""
        other = SurrealServer._running
        if other is not None and other is not self and other.server is not None:
            other.cx.close()
            other.stop_server()
            self._suspended = other
        SurrealServer._running = self

    def _give_back(self):
        other, self._suspended = self._suspended, None
        if SurrealServer._running is self:
            SurrealServer._running = None
        if other is not None and other._started:  # not closed in the meantime
            other.cx = other.db = other.start_server(*other._started)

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
