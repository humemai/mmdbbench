"""MongoDB with MongoDB Search (`mongot`) in one container, shared by the lane classes that use it: the text search lane's `mongodb_search` and the cross-model lane's `mongodb`
(humemai/mmdbbench#332, #335). The image is `dbbench:mongo-search`, built from `Dockerfile.mongosearch` (mongod 9.0.9 and mongot 1.80.0, both by digest; the CI job builds it before the
adapter starts). One container is one replica set of one member with access control on, which `mongot` needs; the client is `pymongo` with the root user the entrypoint creates.

A loaded store is TWO volumes, because the two processes keep their state apart: `/data/db` (the collections) and `/mongot-state` (the search indexes and the keyfile). The adapters
clone both for every run (`clone_volumes`) and start the container on the clones, so that a run never touches the loaded store. A store is stopped with `docker stop`, which the entrypoint
turns into a clean stop of `mongot` first and `mongod` after.
"""

import json
import os

import shutil
import subprocess
import time
import uuid

import table_engines as tl

IMAGE = os.environ.get("MMDB_MONGO_SEARCH_IMAGE", "dbbench:mongo-search")
USER, PASSWORD = (
    "root",
    "dbbenchpass",
)  # the entrypoint of the image creates this user (the vector lane's MongoDB arm uses the same)
READY = "DBBENCH mongod+mongot ready"
JOURNAL_INTERVAL_MS = 100
BUILD = (
    "dbbench:mongo-search",
    "experiments/Dockerfile.mongosearch",
)  # what the adapter smoke builds before the job (adapter_ci.py)
DOC_SEARCH = "https://www.mongodb.com/docs/atlas/atlas-search/"


def cache_gb(mem_gb):
    """The WiredTiger cache of a cell: the table lanes' rule (50 percent of the memory minus 1 GB, at least 0.25 GB)."""
    return max(0.25, round(0.5 * (mem_gb - 1), 3))


def unavailable_reason(client_module="pymongo"):
    import importlib.util

    if importlib.util.find_spec(client_module) is None:
        return f"the {client_module} package is not installed in this environment"
    if not shutil.which("docker"):
        return "docker is not available"
    if subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True, text=True).returncode:
        return f"the image {IMAGE} is not present (build it: docker build -t {IMAGE} -f experiments/Dockerfile.mongosearch experiments)"
    return None


def new_volumes(prefix):
    """Two labelled volumes (data, search state) of one store."""
    tag = uuid.uuid4().hex[:8]
    out = {"volume": f"{prefix}_data_{tag}", "state_volume": f"{prefix}_state_{tag}"}
    for v in out.values():
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, v)
    return out


def clone_volumes(store_json, prefix):
    """Copy both volumes of a loaded store into two new ones (the store itself is read only) and return their names."""
    src = json.load(open(store_json))
    dst = new_volumes(prefix)
    for key in ("volume", "state_volume"):
        r = subprocess.run(
            [
                "docker",
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--label",
                tl.LABEL,
                "--label",
                tl.RUN_LABEL,
                "--entrypoint",
                "cp",
                "-v",
                f"{src[key]}:/from:ro",
                "-v",
                f"{dst[key]}:/to",
                IMAGE,
                "-a",
                "/from/.",
                "/to/",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            remove_volumes(dst)
            raise RuntimeError(f"clone of {key} failed: " + r.stderr.strip()[:300])
        tl.pagecache.DROPS.evict_volume(
            f"run volume {key}", dst[key]
        )  # T6: the copy leaves the cache before the server starts on it
    return dst


def remove_volumes(vols):
    for v in vols.values():
        tl._sh("docker", "volume", "rm", "-f", v, check=False)


def start(eng, vols, prefix):
    """Start the container on the two volumes, wait for the entrypoint's ready line and a writable primary, and connect `eng.cl` (a `pymongo.MongoClient` as root). Sets `eng.cname` and `eng.port`."""
    import pymongo

    cname = f"{prefix}-{uuid.uuid4().hex[:10]}"
    args = [
        "docker",
        "run",
        *tl.JOB_LABEL,
        "-d",
        "--name",
        cname,
        "--label",
        tl.LABEL,
        "--label",
        tl.RUN_LABEL,
        "--cpuset-cpus",
        eng.cpus,
        "--cpus",
        str(tl.cores_of(eng.cpus)),
        "--memory",
        tl.docker_memory(eng.mem_gb),
        "-v",
        f"{vols['volume']}:/data/db",
        "-v",
        f"{vols['state_volume']}:/mongot-state",
        "--tmpfs",
        "/data/configdb",
        "-p",
        "127.0.0.1::27017",
        IMAGE,
        "--wiredTigerCacheSizeGB",
        str(cache_gb(eng.mem_gb)),
        "--journalCommitInterval",
        str(JOURNAL_INTERVAL_MS),
    ]
    eng.cname = cname  # recorded before the container exists, so close() removes it however `docker run -d` ends
    with tl.term_deferred():
        r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
    eng.port = int(tl._sh("docker", "port", cname, "27017/tcp").stdout.split()[0].split(":")[-1])
    deadline = time.time() + 300
    while True:
        out = subprocess.run(["docker", "logs", cname], capture_output=True, text=True)
        if READY in out.stdout + out.stderr:
            break
        if (
            time.time() > deadline
            or tl._sh("docker", "inspect", "-f", "{{.State.Running}}", cname, check=False).stdout.strip() != "true"
        ):
            raise RuntimeError("mongod and mongot did not report ready: " + (out.stdout + out.stderr)[-400:])
        time.sleep(0.5)
    eng.cl = pymongo.MongoClient(
        f"mongodb://{USER}:{PASSWORD}@127.0.0.1:{eng.port}/?directConnection=true&authSource=admin",
        serverSelectionTimeoutMS=60000,
    )
    wait(lambda: bool(eng.cl.admin.command("hello").get("isWritablePrimary")), "a writable primary", 120)


def stop(eng):
    """A clean stop (the entrypoint stops `mongot`, then `mongod`), then remove the container."""
    if getattr(eng, "cname", None):
        tl._sh("docker", "stop", "-t", "300", eng.cname, check=False)
        tl.remove_container(eng.cname, check=False)


def wait(fn, what, seconds):
    deadline = time.time() + seconds
    while True:
        try:
            got = fn()
            if got:
                return got
            err = "not yet"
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


def wait_queryable(coll, name, seconds=900):
    """Wait until `mongot` reports the search index READY and queryable (its initial sync of the collection is done). A FAILED index raises at once with the server's message."""

    def ready():
        i = search_index(coll, name)
        if i and i.get("status") == "FAILED":
            raise RuntimeError(f"search index {name} FAILED: {i.get('statusDetail') or i}")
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
    """The size of what `mongot` keeps for the indexes (`/mongot-state/data`), by `du` inside the container."""
    r = subprocess.run(["docker", "exec", eng.cname, "du", "-sb", "/mongot-state/data"], capture_output=True, text=True)
    return int(r.stdout.split()[0]) if r.returncode == 0 and r.stdout.split() else 0
