"""The Elasticsearch server of the lanes: a child of the driver, inside the test's one container, which is the pinned Elasticsearch image (`one_container`,
humemai/mmdbbench#1112). The document lanes and the text search lane start it here."""

import os
import shutil
import signal
import subprocess
import tempfile
import time

import cell_budget
import memory_peak
import one_container
import table_engines as tl
import time_limits
import vendor_memory

HOME = "/usr/share/elasticsearch"  # in the image
PORT = 9200
START_S = 600


def command(data, heap, logs):
    """The server's command line: the settings the image's users pass as environment variables, as `-E` options."""
    options = {
        "discovery.type": "single-node",
        "xpack.security.enabled": "false",
        "ingest.geoip.downloader.enabled": "false",
        "network.host": "127.0.0.1",
        "http.port": PORT,
        "path.data": data,
        "path.logs": logs,
        **time_limits.ELASTIC_SERVER_ENV,
    }
    return [f"{HOME}/bin/elasticsearch", *(f"-E{k}={v}" for k, v in options.items())]


class ElasticServer(tl.ChildServer):
    """A class gives `heap()`, the client it talks through (`_client`) and lists this base before its `Engine`."""

    DATA_DIR = "esdata"
    server_log = None

    def heap(self):
        return vendor_memory.jvm_heap(self.mem_gb)

    def _start(self, data):
        """Start Elasticsearch on the data directory `data` and return a client that got an answer."""
        if not one_container.inside():
            raise RuntimeError(
                "an Elasticsearch server of this lane starts inside the test's one container (`one_container`)"
            )
        heap = self.heap()
        own = tempfile.mkdtemp(prefix="elasticsearch-")  # the container's own /tmp
        # The server writes its keystore into its configuration directory, which the image gives to its own user only.
        shutil.copytree(f"{HOME}/config", f"{own}/config", copy_function=shutil.copyfile)
        self.server_log = f"{own}/server.log"
        memory_peak.watch_java_log(self.server_log)
        os.mkdir(
            f"{own}/tmp"
        )  # beside the configuration, never around it: the server refuses to start with its configuration below its temporary folder
        env = dict(os.environ, ES_PATH_CONF=f"{own}/config", ES_JAVA_OPTS=f"-Xmx{heap}", ES_TMPDIR=f"{own}/tmp")
        with open(self.server_log, "ab") as log:
            self.server = subprocess.Popen(
                command(data, heap, f"{own}/logs"), env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log
            )
        es = self._client(PORT)
        deadline = time.time() + START_S
        while True:
            try:
                es.cluster.health(wait_for_status="yellow", timeout="5s")
                break
            except Exception:
                if self.server.poll() is not None or time.time() > deadline:
                    with open(self.server_log, "rb") as fh:
                        tail = fh.read()[-2000:].decode(errors="replace")
                    raise RuntimeError("elasticsearch did not start: " + tail)
                time.sleep(1)
        self.port, self.es, self.cx = PORT, es, es
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]
        self.jvm_settings = vendor_memory.elasticsearch_heap(es, self.server_log, heap)
        return es

    def stop_server(self):
        """A clean stop (SIGTERM, the server flushes). 143 is the launcher's exit for it."""
        server, self.server = self.server, None
        if server and not one_container.stop_server(server, signal.SIGTERM):
            raise RuntimeError("elasticsearch did not stop: it was killed")

    def run_stats(self):
        # the adapter's own fields first (the text lane: analyzer, BM25, the vector breadth), then the server's
        return {**super().run_stats(), **tl.PostgresEngine.run_stats(self)}
