"""The Qdrant server of the lanes: a child of the driver, inside the test's one container, which is the pinned Qdrant image (`one_container`, humemai/mmdbbench#1112).
It starts the binary of the image, as the image's entry point does with recovery mode off (the default)."""

import http.client
import os
import subprocess
import tempfile
import time

import cell_budget
import one_container
import table_engines as tl

PORT = 6333
GRPC_PORT = 6334
START_S = 600


class QdrantServer(tl.ChildServer):
    name = "qdrant"
    DATA_DIR = "qdrantdata"
    server_log = None

    def _launch(self, data, env=None):
        """Start `qdrant` on the storage directory `data` without waiting for it. `env`: its settings beyond the image's own environment."""
        if not one_container.inside():
            raise RuntimeError("a Qdrant server of this lane starts inside the test's one container (`one_container`)")
        self.server_log = os.path.join(tempfile.gettempdir(), "qdrant.log")  # the container's own /tmp
        env = dict(
            os.environ,
            QDRANT__STORAGE__STORAGE_PATH=data,
            QDRANT__STORAGE__SNAPSHOTS_PATH=os.path.join(data, "snapshots"),
            QDRANT__STORAGE__TEMP_PATH=os.path.join(data, "tmp"),
            **(env or {}),
        )
        with open(self.server_log, "ab") as log:
            self.server = subprocess.Popen(
                ["/qdrant/qdrant"], cwd="/qdrant", env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log
            )

    def _start(self, data, env=None):
        """`_launch`, then wait until the server says it is ready."""
        self._launch(data, env)
        deadline = time.time() + START_S
        while not ready():
            if self.server.poll() is not None or time.time() > deadline:
                with open(self.server_log, "rb") as fh:
                    tail = fh.read()[-500:].decode(errors="replace")
                raise RuntimeError("qdrant did not start: " + tail)
            time.sleep(0.2)
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]


def ready():
    cx = http.client.HTTPConnection("127.0.0.1", PORT, timeout=3)
    try:
        cx.request("GET", "/readyz")
        return cx.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        cx.close()
