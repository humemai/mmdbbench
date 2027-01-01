"""The HumemDB server of the lanes (humemai/mmdbbench#1102): `humemdb serve` as a child of the driver, over loopback HTTP, inside the test's one container
(`one_container`), so that client and server share one budget. The client is `humemdb.connect(url, token=...)` of the same release, and each client keeps its
connection open. The workload, the statements and the expected answers are those of the embedded class a server class builds on.

The server runs with its defaults, except the class's `--durability` and the limits of one request or transaction, which are raised so that none of them stops what
the embedded class does: time limits and lock waits are the lanes' one limit (`time_limits.QUERY_LIMIT_S`), and the sizes of a request and of an answer are not a
limit of these lanes. HumemDB has no server image that holds Python, so the container is the Python base image and the server is the command of the same wheel."""

import importlib.util
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time

import cell_budget
import one_container
import table_engines as tl
import table_engine_humemdb as th
import time_limits

# The Python base image of the shared pilots (`shared_pilot.BASE`).
IMAGE = "python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
START_S = 600
SIZE_LIMITS = (("--row-limit", 10_000_000), ("--request-limit", 1 << 30), ("--answer-limit", 1 << 30))
TIME_OPTIONS = ("--time-limit", "--write-wait", "--transaction-idle-limit", "--transaction-time-limit")


def limits(loading):
    """The options of one server. A run's server has the lanes' one limit of a request (`QUERY_LIMIT_S`); the server of a load waits longer than any load may
    take, so that the load's supervisor ends a slow one (`time_limits.INDEX_WAIT_S`, #1267)."""
    seconds = time_limits.INDEX_WAIT_S if loading else time_limits.QUERY_LIMIT_S
    return (*((option, seconds) for option in TIME_OPTIONS), *SIZE_LIMITS)


FORM = "server: `humemdb serve` over loopback HTTP, one container with the client"


def connect(url, token, timeout=time_limits.CLIENT_WAIT_S):
    """One client, which its user keeps open. It waits longer than the server's limit, so that the server's answer to a request it ended arrives."""
    import humemdb

    return humemdb.connect(url, token=token, timeout=timeout)


class HumemDBServed(tl.ChildServer):
    """A class lists this base before its embedded HumemDB class. The server starts at the first connection to a file and stops, cleanly, when the engine that
    started it closes; a client process gets `url` and `token` with the engine's state and starts nothing."""

    name = "humemdb_server"
    klass = "served"
    OWN_JOB = True
    IMAGE = IMAGE
    DURABILITY = {tl.CLASS_BOUNDED: "relaxed", tl.CLASS_STRICT: "strict"}
    url = token = server_log = _owner = None
    loading = False
    PAGE = 100_000  # rows of one answer where a check reads a whole table: one answer has a limit (`--answer-limit`)

    @property
    def long_limits(self):
        """A load, or a cell that fills an empty store (`fresh`): the harness's cap on it ends a slow one, not a limit of the server."""
        return self.loading or getattr(self, "fresh", False)

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("humemdb") is None:
            return "the humemdb package is not installed in this environment"
        if one_container.inside():
            return None
        if not shutil.which("docker"):
            return "docker is not available"
        if subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True).returncode:
            return f"the image {cls.IMAGE} is not present (docker pull it)"
        return None

    def start_server(self, path):
        """Start `humemdb serve` on the file `path`, on a free port, and wait until it says where it listens."""
        if not one_container.inside():
            raise RuntimeError("a HumemDB server of this lane starts inside the test's one container (`one_container`)")
        self.token = secrets.token_hex(16)
        self.launch_server(path)
        self.wait_server()

    def launch_server(self, path, listen="127.0.0.1:0"):
        """Start the server process of the file `path` and return at once."""
        import mongo_server  # not at the top: it imports `table_engines`, which imports it back

        handle, self.server_log = tempfile.mkstemp(prefix="humemdb-serve-", suffix=".log")  # the container's own /tmp
        os.close(handle)
        argv = [sys.executable, "-m", "humemdb", "serve", os.path.abspath(path), "--listen", listen]
        argv += ["--durability", self.DURABILITY[self.durability]]
        argv += [str(x) for limit in limits(self.long_limits) for x in limit]
        if getattr(self, "search_list_size", None):
            argv += ["--search-list-size", str(self.search_list_size)]
        with open(self.server_log, "ab") as log:
            self.server = subprocess.Popen(
                argv,
                env=dict(os.environ, HUMEMDB_TOKEN=self.token),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                # a worker that the lane kills at a cap runs no `close`, and its server would share the next one's budget
                preexec_fn=mongo_server._tie_to_caller(),
            )
        self._owner = os.getpid()

    def wait_server(self):
        """Wait until the server says where it listens."""
        deadline = time.time() + START_S
        while True:
            with open(self.server_log, "rb") as fh:
                said = fh.read().decode(errors="replace")
            listening = re.search(r" on (http://\S+)\n", said)
            if listening:
                break
            if self.server.poll() is not None or time.time() > deadline:
                raise RuntimeError("humemdb serve did not start: " + said[-500:])
            time.sleep(0.05)
        self.url = listening[1]
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]

    def stop_server(self):
        self.url = None
        super().stop_server()

    def server_path(self, path):
        """Start the server of `path` unless this engine, or the one whose state a client process took over, has one."""
        if self.url is None:
            self.start_server(path)

    def _before_new_search_list(self):
        if self._owner != os.getpid():
            raise RuntimeError("the search list of a server is set by the process that started it")
        self.stop_server()

    def server_connect(self):
        return connect(
            self.url, self.token, time_limits.INDEX_WAIT_S if self.long_limits else time_limits.CLIENT_WAIT_S
        )

    def load(self, data_dir, store, **kwargs):
        """The embedded class's load, through a server that ends with it: a run serves its own copy."""
        self.loading = True
        try:
            return super().load(data_dir, store, **kwargs)  # the text lane's load takes its vectors too
        finally:
            self.close_server()
            self.loading = False

    def close_server(self):
        """A clean stop by the process that started the server, and only by it: a forked client holds the same `Popen`."""
        if self.server is not None and self._owner == os.getpid():
            self.stop_server()


class HumemDBServedSQL(HumemDBServed):
    """For the classes on `table_engine_humemdb.HumemDBEngine`, whose connections all go through `_connect`."""

    def _connect(self, path):
        import humemdb

        self.humemdb = humemdb
        self.server_path(path)
        self.cx = self.server_connect()

    def close(self):
        try:
            if self.cx is not None:
                self.cx.close()
                self.cx = None
        finally:
            self.close_server()

    def version(self):
        return f"{super().version()}, {FORM}"

    def durability_fields(self):
        """As the embedded class's row of design 6.6, with the setting as a server takes it."""
        setting = f"`humemdb serve --durability {self.DURABILITY[self.durability]}`; read back PRAGMA journal_mode and synchronous over HTTP"
        return {**super().durability_fields(), "durability_setting": setting}


class HumemDBTableServer(HumemDBServedSQL, th.HumemDBEngine):
    """The table lane's class against `humemdb serve`: the load, the queries and the transactions go over HTTP."""


tl.ENGINES[HumemDBTableServer.name] = HumemDBTableServer
