"""The Redis server of the lanes: a child of the driver, inside the test's one container, which is the pinned Redis image (`one_container`, humemai/mmdbbench#1112).
The key-value, time-series and lifecycle lanes start it here; each gives its own settings as flags."""

import os
import shutil
import subprocess
import tempfile
import time

import cell_budget
import one_container
import table_engines as tl

PORT = 6379
START_S = 600


class RedisServer(tl.ChildServer):
    """A class gives `IMAGE` and lists this base before its `Engine`."""

    name = "redis"
    DATA_DIR = "redisdata"
    server_log = None

    def _launch(self, data, flags=()):
        """Start `redis-server` on the data directory `data` without waiting for it. The image's entry point adds its modules."""
        if not one_container.inside():
            raise RuntimeError("a Redis server of this lane starts inside the test's one container (`one_container`)")
        argv = ["docker-entrypoint.sh", "redis-server", "--dir", data, "--bind", "127.0.0.1", "--port", str(PORT)]
        self.server_log = os.path.join(tempfile.gettempdir(), "redis.log")  # the container's own /tmp
        with open(self.server_log, "ab") as log:
            self.server = subprocess.Popen([*argv, *flags], stdin=subprocess.DEVNULL, stdout=log, stderr=log)

    def _start(self, data, flags, connect):
        """`_launch`, then wait until `connect()` returns a client that answers `PING` (a server that loads its files answers LOADING until it has), and return it."""
        import redis

        self._launch(data, flags)
        deadline = time.time() + START_S
        while True:
            try:
                cx = connect()
                cx.ping()
                break
            except redis.exceptions.RedisError:
                if self.server.poll() is not None or time.time() > deadline:
                    with open(self.server_log, "rb") as fh:
                        tail = fh.read()[-500:].decode(errors="replace")
                    raise RuntimeError("redis did not start: " + tail) from None
                time.sleep(0.2)
        self.port = PORT
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]
        return cx

    def close_server(self):
        """The end of a run: its data is thrown away, so the server is killed, not saved."""
        try:
            if self.server is not None and self.server.poll() is None:
                self.kill_server()
        finally:
            self.server = None
            if getattr(self, "run_vol", None) and not getattr(self, "keep_store", False):
                shutil.rmtree(self.run_vol, ignore_errors=True)
                self.run_vol = None
