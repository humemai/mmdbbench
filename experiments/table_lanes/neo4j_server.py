"""The Neo4j server of the lanes: a child of the driver, inside the test's one container, which is the pinned Neo4j image (`one_container`, humemai/mmdbbench#1112).
The graph, text-search, cross-model and lifecycle lanes start it here, with the image's own entry point and the `NEO4J_*` variables that its container got.

The entry point writes those variables into the image's configuration folder, and a second start in the same container would keep what an earlier one wrote (the
offline import turns authentication off). So every start and every `neo4j-admin` run begins from the image's own configuration and plugin folders, as a new
container did. The JVM finds the limit of the test's container with the host's cgroup namespace, as it found the limit of its own (same `MaxHeapSize`,
`InitialHeapSize` and processor count at the same limit)."""

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import cell_budget
import memory_peak
import mongo_server
import one_container

PORT = 7687  # Bolt; `PORT` and the HTTP port are the image's defaults
START_S = 600
ENTRYPOINT = "/startup/docker-entrypoint.sh"
PRISTINE = ("conf", "plugins")  # the folders of the image that a start writes into


def unavailable_reason(image):
    """Why a Neo4j server of `image` cannot start, or None. In the test's container the image is the container's own, and there is no docker to ask."""
    import importlib.util

    if importlib.util.find_spec("neo4j") is None:
        return "the `neo4j` driver is not installed"
    if one_container.inside():
        return None
    if not shutil.which("docker"):
        return "docker is not available"
    if subprocess.run(["docker", "image", "inspect", image], capture_output=True, text=True).returncode:
        return f"the image {image} is not present (docker pull it)"
    return None


def restore_image_folders(home, saved):
    """Give the folders of `PRISTINE` under `home` the files they had the first time this ran (the copy is in `saved`). Only files are replaced: the folders belong
    to the image's user, and the server here runs as the caller's."""
    saved = Path(saved)
    if not saved.is_dir():
        part = Path(tempfile.mkdtemp(dir=saved.parent))
        for name in PRISTINE:
            (part / name).mkdir()
            for f in Path(home, name).iterdir():
                shutil.copyfile(f, part / name / f.name)
        os.replace(part, saved)
    for name in PRISTINE:
        for f in Path(home, name).iterdir():
            f.unlink()
        for f in (saved / name).iterdir():
            shutil.copyfile(f, Path(home, name, f.name))


def _environment(env, data):
    """The environment of the entry point: the image's, the `NEO4J_*` settings of the run, and the data directory."""
    if not one_container.inside():
        raise RuntimeError("a Neo4j server of this lane starts inside the test's one container (`one_container`)")
    restore_image_folders(os.environ["NEO4J_HOME"], os.path.join(tempfile.gettempdir(), "neo4j-image-folders"))
    return {**os.environ, **env, "NEO4J_server_directories_data": data}


def run_admin(data, env, *args, cwd=None):
    """`neo4j-admin` with the image's entry point on the data directory `data`, while no server runs on it. A relative path of `args` is taken from `cwd`."""
    r = subprocess.run(
        [ENTRYPOINT, "neo4j-admin", *args],
        env=_environment(env, data),
        cwd=cwd or os.environ["NEO4J_HOME"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        preexec_fn=mongo_server._tie_to_caller(),
    )
    if r.returncode:
        memory_peak.note_java_oom(r.stdout + r.stderr)
        raise RuntimeError(f"neo4j-admin {' '.join(args[:3])} failed: " + (r.stdout + r.stderr).strip()[-600:])


class Neo4jServer(mongo_server.MongoServer):
    """A class gives `IMAGE`, `AUTH`, `server_env()` and `mem_gb`, and lists this base before its `Engine`. Its data is a directory of the store folder (or of the
    run folder). What one port and one server at a time need (a check opens a writable copy while its loaded store is open) is `MongoServer`'s."""

    name = "neo4j"
    DATA_DIR = "neo4jdata"
    driver = None

    def _launch(self, data, env):
        """Start the server on the data directory `data` without waiting for it. Its log goes on through a restart, as a container's does."""
        environment = _environment(env, data)
        if not self.server_log:
            handle, self.server_log = tempfile.mkstemp(prefix="neo4j-", suffix=".log")  # the container's own /tmp
            os.close(handle)
            memory_peak.watch_java_log(self.server_log)
            # a request that failed may be logged here only
            memory_peak.watch_java_log(os.path.join(environment["NEO4J_HOME"], "logs", "debug.log"))
        mongo_server.wait_port_free(PORT)  # a server ended with its forked child may still hold it
        with open(self.server_log, "ab") as log:
            self.server = subprocess.Popen(
                [ENTRYPOINT, "neo4j"],  # it ends in `exec java`: one process, which is the server
                env=environment,
                cwd=environment["NEO4J_HOME"],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                preexec_fn=mongo_server._tie_to_caller(),
            )

    def start_server(self, data, env):
        """`_launch`, then wait until the driver `self.driver` is connected."""
        import neo4j

        self.neo4j = neo4j
        self._take_port()
        self.server_log = None
        self._started = (data, env)
        self._launch(data, env)
        deadline = time.time() + START_S
        while True:
            driver = None
            try:
                driver = neo4j.GraphDatabase.driver(f"bolt://127.0.0.1:{PORT}", auth=self.AUTH)
                driver.verify_connectivity()
                break
            except Exception:
                if driver:
                    driver.close()
                if self.server.poll() is not None or time.time() > deadline:
                    raise RuntimeError(f"{self.name} did not start: " + self.log_tail()) from None
                time.sleep(1)
        self.driver, self.port = driver, PORT
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]

    def close_driver(self):
        driver, self.driver = self.driver, None
        if driver:
            driver.close()

    def stop_server(self):
        self.close_driver()
        super().stop_server()
