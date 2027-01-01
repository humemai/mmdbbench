"""The ArangoDB server of the lanes: a child of the driver, inside the test's one container, which is the pinned ArangoDB image with a glibc runtime beside it
(`glibc_image`, `one_container`, humemai/mmdbbench#1112). The table, document, graph, key-value, time-series, text-search, cross-model and lifecycle lanes start
it here, through the image's entry point, each with its own flags. The vector lane has its own harness and is not here.

The server takes its memory and its cores from `arango_common.server_env` and the pool flags, as its own container did. With those set, the options it derives
read the same in the test's container as in one of its own (`/_admin/options` on 3.12.15 at 2 and 8 GiB, 2 cores)."""

import multiprocessing
import os
import shutil
import subprocess
import tempfile
import time

import arango_common
import cell_budget
import mongo_server
import one_container
import surreal_server
import table_engines as tl

PORT = 8529  # the image's own endpoint (`arangod.conf`)
START_S = 600
PASSWORD = "dbbenchpass"  # the root password the lanes set, as the image's `ARANGO_ROOT_PASSWORD` did
apparent_bytes = surreal_server.apparent_bytes


def unavailable_reason(image):
    """Why an `arangod` of `image` cannot start, or None. In the test's container the image is the container's own, and there is no docker to ask."""
    import importlib.util

    import glibc_image

    if importlib.util.find_spec("arango") is None:
        return "the python-arango package is not installed in this environment"
    if one_container.inside():
        return None
    if not shutil.which("docker"):
        return "docker is not available"
    ref = glibc_image.missing(image)
    return f"the image {ref} is not present (docker pull it)" if ref else None


def environment(cores, mem_gb, password=PASSWORD):
    """The environment of the server. With a `password` the data directory is already initialized when the entry point runs (`_launch`), which is also what keeps
    the entry point from starting its own temporary server on the image's fixed data path. Without one, the server takes no authentication."""
    env = {**os.environ, **arango_common.server_env(cores, mem_gb), "SKIP_DATABASE_INIT": "1"}
    if password:
        env["ARANGODB_DEFAULT_ROOT_PASSWORD"] = password
    else:
        env["ARANGO_NO_AUTH"] = "1"
    return env


class ArangoServer(tl.ChildServer):
    """A class gives `IMAGE`, `cpus` and `mem_gb`, and lists this base before its `Engine`. Its data is a directory of the store folder (or of the run folder);
    the server's application folder is one of the container's own `/tmp`, as it was an anonymous volume of the server's own container."""

    name = "arangodb"
    NEEDS_GLIBC = True  # the image is Alpine: its one container has a glibc runtime beside the server (`glibc_image`)
    DATA_DIR = "arangodata"
    SERVER_FLAGS = ()  # further arguments of `arangod` (the text search and cross-model lanes add `--vector-index true`)
    ROOT_PASSWORD = PASSWORD
    server_log = apps = None
    _running = None  # the engine of this process whose server holds the port
    _suspended = None  # the engine whose server this one stopped, to start again at its close
    _started = None  # (data, flags) of the last start

    @property
    def cores(self):
        return tl.cores_of(self.cpus)

    def _launch(self, data, flags=()):
        """Start `arangod` on the data directory `data` without waiting for it. An empty directory gets its root user first, by the image's own initializer,
        as the image's entry point does. The log goes on through a restart, as a container's does."""
        if not one_container.inside():
            raise RuntimeError(
                "an ArangoDB server of this lane starts inside the test's one container (`one_container`)"
            )
        env = environment(self.cores, self.mem_gb, self.ROOT_PASSWORD)
        if not self.server_log:
            handle, self.server_log = tempfile.mkstemp(prefix="arango-", suffix=".log")  # the container's own /tmp
            os.close(handle)
            self.apps = tempfile.mkdtemp(prefix="arango-apps-")
        paths = ["--database.directory", data, "--javascript.app-path", self.apps]
        mongo_server.wait_port_free(PORT)  # a server ended with its child may still hold it
        # a forked child of the driver (a graph query check, ended at its cap) takes its server with it
        forked = multiprocessing.parent_process() is not None
        with open(self.server_log, "ab") as log:
            if self.ROOT_PASSWORD and not os.path.exists(os.path.join(data, "SERVER")):
                try:
                    subprocess.run(
                        [
                            "/usr/sbin/arango-init-database",
                            "-c",
                            "/etc/arangodb3/arangod.conf",
                            *paths,
                            "--server.rest-server",
                            "false",
                            "--log.level",
                            "error",
                            "--database.init-database",
                            "true",
                        ],
                        env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=log,
                        stderr=log,
                        check=True,
                        timeout=START_S,
                    )
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
                    # the log is in the container, which goes with the test: its end has to be in the error
                    why = f"exit {e.returncode}" if isinstance(e, subprocess.CalledProcessError) else "timed out"
                    tail = self._log()[-400:]
                    raise RuntimeError(f"arangodb did not initialize its data directory ({why}): {tail}") from None
            self.server = subprocess.Popen(
                [
                    "/entrypoint.sh",
                    "arangod",
                    *paths,
                    "--server.options-api",
                    "admin",
                    *arango_common.pool_flags(self.cores),
                    *flags,
                ],
                env=env,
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

    def start_server(self, data, flags=()):
        """`_launch`, then wait until the server accepts the root user. Sets `client` and `sysdb`. A database handle of an earlier start goes on working:
        the client speaks HTTP to the same address."""
        self._take_port()
        self._started = (data, flags)
        self._launch(data, flags)
        self.port = PORT
        self.client = arango_common.client(f"http://127.0.0.1:{PORT}")
        deadline = time.time() + START_S
        while True:
            try:
                self.sysdb = self.client.db("_system", username="root", password=self.ROOT_PASSWORD, verify=True)
                break
            except Exception:
                if self.server.poll() is not None or time.time() > deadline:
                    raise RuntimeError("arangodb did not start: " + self._log()[-400:]) from None
                time.sleep(0.5)
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]
        return self.sysdb

    def _start(self, data, flags=()):
        return self.start_server(data, (*self.SERVER_FLAGS, *flags))

    def _take_port(self):
        """Every server here listens on the image's port. A query check opens a writable copy while its loaded store is open (each had a container, and its
        memory, of its own before #1112): the earlier server is stopped cleanly, and `_give_back` starts it again."""
        other = ArangoServer._running
        if other is not None and other is not self and other.server is not None:
            other.stop_server()
            self._suspended = other
        ArangoServer._running = self

    def _give_back(self):
        other, self._suspended = self._suspended, None
        if ArangoServer._running is self:
            ArangoServer._running = None
        if other is not None and other._started:  # not closed in the meantime
            other.start_server(*other._started)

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
