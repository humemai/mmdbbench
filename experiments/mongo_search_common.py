"""MongoDB with MongoDB Search (`mongot`), shared by the lane classes that use it: the text search lane's `mongodb_search` and the cross-model lane's `mongodb`
(humemai/mmdbbench#332, #335). The image is `dbbench:mongo-search`, built from `Dockerfile.mongosearch` (mongod 9.0.9 and mongot 1.80.0, both by digest; the CI job builds it before the
adapter starts). It is the image of the test's one container (`one_container`, #1112): the image's entry point starts both processes as children of the driver, as one replica set of one
member with access control on, which `mongot` needs; the client is `pymongo` with the root user the entry point creates.

A loaded store is one directory with two folders, because the two processes keep their state apart: `db` (the collections) and `state` (the search indexes and the keyfile). The adapters
copy it for every run, so that a run never touches the loaded store. A store is stopped with SIGTERM, which the entry point turns into a clean stop of `mongot` first and `mongod` after.
"""

import os
import subprocess
import tempfile
import time

import cell_budget  # noqa: E402  (after `table_engines`, which puts experiments/ on the path)
import mongo_server  # noqa: E402
import time_limits  # noqa: E402

IMAGE = os.environ.get("MMDB_MONGO_SEARCH_IMAGE", "dbbench:mongo-search")
USER, PASSWORD = (
    "root",
    "dbbenchpass",
)  # the entrypoint of the image creates this user (the vector lane's MongoDB arm uses the same)
READY = "DBBENCH mongod+mongot ready"
ENTRYPOINT = "/usr/local/bin/mongo-search-entrypoint.sh"  # in the image
JOURNAL_INTERVAL_MS = 100
BUILD = (
    "dbbench:mongo-search",
    "experiments/Dockerfile.mongosearch",
)  # what the adapter smoke builds before the job (adapter_ci.py)
DOC_SEARCH = "https://www.mongodb.com/docs/atlas/atlas-search/"


def cache_gb(mem_gb):
    """The WiredTiger cache of a cell: the table lanes' rule (50 percent of the memory minus 1 GB, at least 0.25 GB)."""
    return max(0.25, round(0.5 * (mem_gb - 1), 3))


def unavailable_reason():
    reason = mongo_server.unavailable_reason(IMAGE)
    if reason and "is not present" in reason:
        return f"the image {IMAGE} is not present (build it: docker build -t {IMAGE} -f experiments/Dockerfile.mongosearch experiments)"
    return reason


class MongoSearchServer(mongo_server.MongoServer):
    """`mongod` and `mongot`, started by the image's entry point. A class gives `mem_gb` and lists this base before its `Engine`."""

    IMAGE = IMAGE
    DATA_DIR = "mongosearchdata"
    search_data = None

    def command(self, data, args):
        db, state = os.path.join(data, "db"), os.path.join(data, "state")
        os.makedirs(db, exist_ok=True)
        os.makedirs(state, exist_ok=True)
        return [ENTRYPOINT, "--dbpath", db, "--port", str(mongo_server.PORT), *args], dict(
            os.environ, MONGOT_STATE=state
        )

    def start_search(self, data):
        """Start both processes on the data directory `data`, wait for the entry point's ready line and a writable primary, and connect `self.cl` as root."""
        import pymongo

        self._start_processes(data)
        self.cl = pymongo.MongoClient(
            f"mongodb://{USER}:{PASSWORD}@127.0.0.1:{self.port}/?directConnection=true&authSource=admin",
            serverSelectionTimeoutMS=60000,
            retryReads=False,
            retryWrites=False,
        )
        wait(lambda: bool(self.cl.admin.command("hello").get("isWritablePrimary")), "a writable primary", 600)

    def _resume(self):
        self._start_processes(self._started[0])  # the client of the first start reconnects by itself

    def _start_processes(self, data):
        self._take_port()
        self._started = (data, None)
        self.search_data = data
        if os.path.exists(os.path.join(tempfile.gettempdir(), "mongod.log")):
            os.remove(os.path.join(tempfile.gettempdir(), "mongod.log"))  # an earlier start's ready line
        self._launch(
            data,
            [
                "--wiredTigerCacheSizeGB",
                str(cache_gb(self.mem_gb)),
                "--journalCommitInterval",
                str(JOURNAL_INTERVAL_MS),
                *time_limits.MONGO_SERVER_ARGS,  # the entry point passes these to mongod
            ],
        )
        self.port = mongo_server.PORT
        deadline = time.time() + mongo_server.START_S
        while True:
            with open(self.server_log, "rb") as fh:
                if READY.encode() in fh.read():
                    break
            if time.time() > deadline or self.server.poll() is not None:
                raise RuntimeError("mongod and mongot did not report ready: " + self.log_tail(1500))
            time.sleep(0.5)
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]


class IndexFailed(RuntimeError):
    """`mongot` says that the index failed. It stays failed, so nothing waits for it."""


def wait(fn, what, seconds):
    deadline = time.time() + seconds
    while True:
        try:
            got = fn()
            if got:
                return got
            err = "not yet"
        except IndexFailed:
            raise
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"
        if time.time() > deadline:
            raise RuntimeError(f"{what}: not ready after {seconds} s ({err[:300]})")
        time.sleep(0.5)


def search_index(coll, name):
    for i in coll.list_search_indexes():
        if i.get("name") == name:
            return i
    return None


def wait_queryable(coll, name, seconds=time_limits.INDEX_WAIT_S):
    """Wait until `mongot` reports the search index READY and queryable (its initial sync of the collection is done). A FAILED index raises at once with the server's message."""

    def ready():
        i = search_index(coll, name)
        if i and i.get("status") == "FAILED":
            raise IndexFailed(f"search index {name} FAILED: {i.get('statusDetail') or i}")
        return bool(i and i.get("status") == "READY" and i.get("queryable"))

    return wait(ready, f"search index {name}", seconds)


def create_search_index(coll, name, definition, kind="search"):
    from pymongo.operations import SearchIndexModel

    coll.create_search_index(SearchIndexModel(definition=definition, name=name, type=kind))
    wait_queryable(coll, name)


def mongot_version(cl):
    build = cl["dbbench"]["build"].find_one({"_id": "mongot"}) or {}
    return build.get("version", "not recorded by the image")


def state_bytes(eng):
    """The size of what `mongot` keeps for the indexes (`state/data` of the store), by `du`."""
    r = subprocess.run(["du", "-sb", os.path.join(eng.search_data, "state", "data")], capture_output=True, text=True)
    return int(r.stdout.split()[0]) if r.returncode == 0 and r.stdout.split() else 0
