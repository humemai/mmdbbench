"""Built stores: the build phase and the measure phase of a cell apart (humemai/mmdbbench#326, design 5 and 3.0).

A monolithic cell loads the vectors and builds the index inside the claim that times the search. Loading and building need no quiet host, so they hold the
solo lane for nothing: the top-up of #265 ran 2 h 53 min on it. Here the two are apart:

  build    (a `bulk` claim) load the vectors by the engine's bulk path, build the index, close the engine cleanly, and write `store.json` next to the store:
           what was built (arm, dataset, vectors, dimension, metric, engine version, class), the SHA-256 of the logical state, the SHA-256 of the stored bytes,
           and the time of each step.
  measure  (a timed claim of the solo lane) check `store.json` against the data and the arm, copy the store to a fresh path, open the engine on the copy,
           and run calibration, warm-up, the timed pass and recall as a monolithic cell does. The copy is checked against the recorded SHA-256 of the stored
           bytes, and the number of vectors read back from the engine against the build's.

The row of a measure run says `store_phase` = `measure` and both hashes. The times and load memory of the build are under `store_build`, never under the names
of a figure the run measured (`ingest_s`, `index_s`, `build_s`, `load_mem_owned_mib`, `load_stages`). A served engine's store is its server's data directory. An
engine with no copy (`Engine.COPY_KIND` None) names why in `Engine.COPY_NOTE` and stays one claim: `--store-root` refuses to start it as a measure run.

In the study only the tests with a client count search a copy; a test without one builds inside each of its runs (`__main__.store_args`).

The other lane kits copy this pattern (their harness loads once into `store/` already; what they add is the two hashes and the build time on the row).
"""

import hashlib
import json
import os
import shutil
import time

import numpy as np

import time_limits

STORE_FORMAT = 2  # 2: the index settings of #1315; a store built before them is refused, since a search of it would report settings its index does not have
META = "store.json"
DB = "db"  # the engine's file or directory inside a store directory
CHUNK_ROWS = 10_000


def store_dir(root, arm, ds_id):
    return os.path.join(root, arm, ds_id)


def logical_sha256(base, metric):
    """SHA-256 of what a store holds, as the engine was given it: the dimension, the metric, the count, then every vector as little-endian float32 in id order
    (the id of a vector is its row number). Streamed in blocks, so a memory-mapped base of 3 GB is hashed without being copied."""
    h = hashlib.sha256()
    n, d = int(base.shape[0]), int(base.shape[1])
    h.update(f"vector-store/1 dim={d} metric={metric} n={n}\n".encode())
    for s in range(0, n, CHUNK_ROWS):
        h.update(np.ascontiguousarray(base[s : s + CHUNK_ROWS], dtype="<f4").tobytes())
    return h.hexdigest()


def tree_sha256(path):
    """SHA-256 of a stored file or directory: the sorted relative names with their sizes, and the bytes. A copy that differs in one byte or one file name differs here."""
    h = hashlib.sha256()
    if os.path.isfile(path):
        files = [("", path)]
    else:
        files = []
        for root, dirs, names in os.walk(path):
            dirs.sort()
            files += [(os.path.relpath(os.path.join(root, x), path), os.path.join(root, x)) for x in sorted(names)]
    for rel, full in files:
        h.update(f"{rel}\0{os.path.getsize(full)}\n".encode())
        with open(full, "rb") as f:
            while True:
                b = f.read(1 << 20)
                if not b:
                    break
                h.update(b)
    return h.hexdigest()


def copy_store(src, dst):
    """Copy the engine's file or directory to a fresh path; returns the seconds the copy took. A file copy keeps nothing but the bytes."""
    if os.path.exists(dst):
        raise FileExistsError(f"{dst}: a measure run copies to a fresh path")
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    t0 = time.perf_counter()
    if os.path.isdir(src):
        shutil.copytree(src, dst)
    else:
        shutil.copyfile(src, dst)
    return time.perf_counter() - t0


def write_meta(sdir, meta):
    os.makedirs(sdir, exist_ok=True)
    tmp = os.path.join(sdir, META + ".new")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, os.path.join(sdir, META))


def read_meta(sdir, *, arm=None):
    """Reject stores that lack required build evidence before planning or reuse."""
    p = os.path.join(sdir, META)
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            meta = json.load(f)
    except ValueError as exc:
        raise StoreError(f"{p}: invalid metadata, use a fresh --store-root and --workdir") from exc
    if not isinstance(meta, dict):
        raise StoreError(f"{p}: expected a metadata object, use a fresh --store-root and --workdir")
    if (arm or meta.get("arm")) == "surrealdb":
        checks = meta.get("surrealdb_settle_index_checks")
        if type(checks) is not int or checks < 1:
            raise StoreError(f"{sdir}: missing SurrealDB readiness check, use a fresh --store-root and --workdir")
    if (arm or meta.get("arm")) in ("humemdb", "humemdb_server"):
        import humemdb_pin

        # HumemDB.open records "humemdb <version> (bundled SQLite, its own vector index)".
        recorded = meta.get("engine_version")
        if not isinstance(recorded, str) or recorded.split()[:2] != ["humemdb", humemdb_pin.VERSION]:
            raise StoreError(
                f"{sdir}: HumemDB store engine_version {recorded or 'missing'!r}, expected {humemdb_pin.REQUIREMENT}. "
                "Run build with a fresh --store-root and --workdir."
            )
    took, limit = (meta.get("ingest_s") or 0) + (meta.get("index_s") or 0), _load_limit(meta.get("dataset"))
    if limit and took > limit:  # built under an earlier, longer limit
        raise StoreError(
            f"{sdir}: the load with its index took {took:.0f} s, over the limit of {limit} s, so this store is not measured. "
            "Run build with a fresh --store-root and --workdir."
        )
    return meta


def _load_limit(ds_id):
    from .datasets import SPECS

    return time_limits.LOAD_CAP_S_BY_SIZE.get(SPECS[ds_id].size) if ds_id in SPECS else None


class StoreError(Exception):
    """The store cannot be measured: missing, built for something else, or changed since the build. The cell is an error row with this text, never a silent rebuild."""


def check_store(sdir, arm, ds_id, base, metric, engine_cls):
    """The record of the store at `sdir`, if it is the one this cell needs: same arm, dataset, vectors and logical SHA-256 as the data in hand, and its stored bytes still
    have the recorded SHA-256. Raises StoreError with the reason otherwise."""
    meta = read_meta(sdir, arm=arm)
    if meta is None:
        raise StoreError(f"no built store at {sdir} ({META} is missing): run the build phase for {arm}/{ds_id} first")
    if meta.get("format") != STORE_FORMAT:
        raise StoreError(f"{sdir}: store format {meta.get('format')}, this harness reads {STORE_FORMAT}")
    if (meta["arm"], meta["dataset"]) != (arm, ds_id):
        raise StoreError(f"{sdir} was built for {meta['arm']}/{meta['dataset']}, not {arm}/{ds_id}")
    want = logical_sha256(base, metric)
    if meta["logical_sha256"] != want or meta["n"] != int(base.shape[0]):
        raise StoreError(
            f"{sdir}: the logical state differs from the data in hand (built {meta['logical_sha256'][:16]}, data {want[:16]})"
        )
    got = tree_sha256(os.path.join(sdir, DB))
    if got != meta["store_sha256"]:
        raise StoreError(
            f"{sdir}: the stored bytes changed since the build (recorded {meta['store_sha256'][:16]}, now {got[:16]})"
        )
    if meta["copy_kind"] != engine_cls.COPY_KIND:
        raise StoreError(f"{sdir}: built as a {meta['copy_kind']} copy, the engine now declares {engine_cls.COPY_KIND}")
    return meta
