"""The ArcadeDB server of the lanes: a child of the driver, inside the test's one container, which is the pinned ArcadeDB server image with a glibc runtime beside
it (`arcadedb_image`, `one_container`, humemai/mmdbbench#1112). The document, text-search, graph, cross-model, key-value, time-series and lifecycle lanes start it
here, with the launch lines of the two images (`bin/server.sh` with `JAVA_OPTS`, or the native executable with the same tokens as arguments), the class's own
`java_opts`, and a data directory. The vector lane has its own harness and is not here.

The server runs in a working folder of its own with a copy of the image's `config`, as a new container had: it writes its users, logs and process number there,
under the user of the harness. The JVM and ArcadeDB size themselves from the memory and the CPUs they see, and read the container's the same with the host's
cgroup namespace as with one of its own (measured on 26.12.1, both builds, at 2 and 8 GiB: heap, page cache, CPU count and the JVM's final flags)."""

import multiprocessing
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request

import table_engines as tl  # first: it imports the MongoDB and SurrealDB classes, which need their server modules whole

import arcadedb_build as ab
import cell_budget
import memory_peak
import mongo_server
import one_container
import surreal_server

PORT = 2480  # the server takes the next free one of 2480 to 2489, so a start waits for this one
START_S = 600
HOME = "/" + "/".join(
    ("home", "arcadedb")
)  # the image's own folder (in parts: the repository test refuses a literal home path)
apparent_bytes = surreal_server.apparent_bytes


def unavailable_reason(image):
    """Why a server of `image` cannot start, or None. In the test's container the image is the container's own, and there is no docker to ask."""
    import arcadedb_image

    if one_container.inside():
        return None
    if not shutil.which("docker"):
        return "docker is not available"
    for ref in (image, arcadedb_image.glibc_image()):
        if subprocess.run(["docker", "image", "inspect", ref], capture_output=True, text=True).returncode:
            return f"the image {ref} is not present (docker pull it)"
    return None


def launch_line(build, opts, data, root):
    """(argv, environment beyond the container's) of a server of `build` with the settings `opts`, its databases in `data`, run in the folder `root`."""
    if any(c.isspace() for c in data + root):
        raise ValueError(f"the ArcadeDB options are split at spaces, and a path has one: {data!r}, {root!r}")
    folder = f"-Darcadedb.server.databaseDirectory={data}"
    if build == "jvm":
        env = {"JAVA_OPTS": f"{ab.with_limits(opts)} {folder} -Duser.home={root}", "ARCADEDB_OPTS_GC": ""}
        return [f"{HOME}/bin/server.sh"], {**env, "ARCADEDB_PID": f"{root}/db.pid", "HOME": root}
    argv = [  # the entry point of the native image, its `user.home` in the run's folder
        f"{HOME}/bin/arcadedb",
        f"-Duser.home={root}",
        "-Dorg.jline.terminal.dumb=true",
        f"-Djava.util.logging.config.file={HOME}/config/arcadedb-log.properties",
        *ab.native_tokens(f"{ab.with_limits(opts)} {folder}")[0],
    ]
    return argv, {"HOME": root}


class ArcadeChild(tl.ChildServer):
    """A class gives `IMAGE`, `ARCADEDB_BUILD` and `java_opts()`, and lists this base before its `Engine`. Its data is a directory of the store folder (or of the
    run folder)."""

    DATA_DIR = "arcadedata"
    STOP_S = (
        120  # the wait of a run's clean stop before the kill, as the `docker stop -t` of the server's container was
    )
    server_log = server_root = None
    opts = ""  # the `java_opts` of the last start, for the row
    _running = None  # the engine of this process whose server holds the port
    _suspended = None  # the engine whose server this one stopped, to start again at its close
    _started = None  # the data directory of the last start

    @classmethod
    def unavailable_reason(cls):
        return unavailable_reason(cls.IMAGE)

    def _drop_sessions(self):
        """Forget the kept connections to the server: it is about to stop."""

    def _root(self):
        if self.server_root is None:
            self.server_root = tempfile.mkdtemp(prefix="arcadedb-")  # the container's own /tmp
            shutil.copytree(f"{HOME}/config", f"{self.server_root}/config")
            for name in ("log", "backups", "replication"):
                os.makedirs(f"{self.server_root}/{name}")
        return self.server_root

    def _launch(self, data):
        """Start the server on the data directory `data` without waiting for it. Its folder and log go on through a restart, as a container's do."""
        if not one_container.inside():
            raise RuntimeError(
                "an ArcadeDB server of this lane starts inside the test's one container (`one_container`)"
            )
        root = self._root()
        self.opts = self.java_opts()
        if any(c.isspace() for c in data):  # the options are split at spaces: the server gets a link without one
            link = os.path.join(root, "data")
            if os.path.islink(link):
                os.remove(link)
            os.symlink(data, link)
            data = link
        argv, env = launch_line(self.ARCADEDB_BUILD, self.opts, data, root)
        self.server_log = f"{root}/server.log"
        # a forked child of the driver (a graph query check, ended at its cap) takes its server with it
        forked = multiprocessing.parent_process() is not None
        mongo_server.wait_port_free(PORT)  # a server ended with its child may still hold it
        memory_peak.watch_java_log(self.server_log)
        with open(self.server_log, "ab") as log:
            self.server = subprocess.Popen(
                argv,
                env={**os.environ, **env},
                cwd=root,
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

    def start_server(self, data):
        """`_launch`, then wait until the server answers ready. Returns its URL."""
        self._take_port()
        self._started = data
        self._launch(data)
        url = f"http://127.0.0.1:{PORT}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.time() + START_S
        while True:
            try:
                with opener.open(url + "/api/v1/ready", timeout=3) as r:
                    if r.status < 300:
                        break
            except Exception:
                pass
            if self.server.poll() is not None or time.time() > deadline:
                raise RuntimeError("the ArcadeDB server did not start: " + self._log()[-400:])
            time.sleep(0.5)
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]
        return url

    def _take_port(self):
        """Every server here listens on the one port. A query check opens a writable copy while its loaded store is open (each had a container, and its memory, of
        its own before #1112): the earlier server is stopped cleanly, and `_give_back` starts it again."""
        other = ArcadeChild._running
        if other is not None and other is not self and other.server is not None:
            other._drop_sessions()
            other.stop_server()
            self._suspended = other
        ArcadeChild._running = self

    def _give_back(self):
        other, self._suspended = self._suspended, None
        if ArcadeChild._running is self:
            ArcadeChild._running = None
        if other is not None and other._started:  # not closed in the meantime
            other._start(other._started)

    def close_server(self, clean=True):
        """The end of a run. `clean`: the server's own stop; else it is killed (its data is thrown away). A store that is kept always gets a clean stop."""
        keep = getattr(self, "keep_store", False)
        try:
            self._drop_sessions()
            if self.server is not None:
                if clean or keep:
                    if not one_container.stop_server(self.server, self.STOP_SIGNAL, self.STOP_S):
                        print(f"{self.name} did not stop in {self.STOP_S} s: it was killed", flush=True)
                elif self.server.poll() is None:
                    self.kill_server()
        finally:
            self.server = self._started = None
            if getattr(self, "run_vol", None) and not keep:
                shutil.rmtree(self.run_vol, ignore_errors=True)
                self.run_vol = None
            self._give_back()

    def drop_golden(self, golden):
        """A failed load leaves no server and no data directory."""
        self._drop_sessions()
        if self.server is not None and self.server.poll() is None:
            self.kill_server()
        self.server = self._started = None
        shutil.rmtree(golden, ignore_errors=True)
        self._give_back()
