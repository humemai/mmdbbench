"""The memory settings of the two comparators whose vendors give a rule for them (DECISIONS #202).

Every engine runs as its vendor recommends. For three JVM comparators the vendor's rule differs from the half-cap heap the
rest of the harness uses (`runner.HEAP_BY_SCALE`), so their arms take their heap, and Neo4j its page cache, from here:

  * Neo4j: the numbers `neo4j-admin server memory-recommendation` prints for the cell's cap, run from the pinned image
    (`neo4j_memory_recommendation.json`, written by `python3 vendor_memory.py --regenerate`; the test compares the table
    below with that file). The tool sets the initial heap equal to the maximum heap, as the Neo4j manual recommends.
  * Elasticsearch: the heap is no more than 50% of the cell's cap and below the compressed-oops threshold ("26GB is safe
    on most systems"), `-Xms` = `-Xmx`.
  * CrateDB: "a good starting point for the heap space is 25% of the system memory ... the heap shouldn't be set below 1GB and
    not above 30.5GB" (https://cratedb.com/docs/guide/admin/memory.html), set with `CRATE_HEAP_SIZE`. The rest of the cap is
    left to Lucene's memory-mapped files and the file system cache, as the page says.

The lanes and the tests read this one table.
"""

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NEO4J_RECOMMENDATION_FILE = os.path.join(HERE, "neo4j_memory_recommendation.json")

# The image the tool ran from: the digest every Neo4j arm in runner.BACKENDS pins (2026.11.0-community; 2026.10.0, sha256:c3903fa9..., until 2026-11-25).
NEO4J_IMAGE_DIGEST = "sha256:1d3f7f7ac5e7786b674675fbc2868fab48c0468aa6a09c7f2948c99ea9c36699"
# The command that produced the table, per cap (`{cap}` is the cell's memory cap). It runs against an empty data directory, so
# the page cache it recommends is the one for a server whose memory is the only input, as for the cells that build their store.
NEO4J_RECOMMENDATION_COMMAND = (
    "docker run --rm -m 2g --entrypoint neo4j-admin neo4j@"
    + NEO4J_IMAGE_DIGEST
    + " server memory-recommendation --memory={cap} --docker"
)

# cap -> (heap, page cache), both as the tool prints them. Initial heap = maximum heap. Generated from the file above.
NEO4J_MEMORY = {
    "8g": ("3600m", "2g"),
    "12g": ("4600m", "4g"),
    "16g": ("5g", "7g"),
    "24g": ("8g", "10g"),
    "28g": ("10g", "11g"),
    "32g": ("12g", "12g"),
    "36g": ("13800m", "14g"),
    "48g": ("18g", "20g"),
}

# Elasticsearch: "Set Xms and Xmx to no more than 50% of the total memory available to each Elasticsearch node" and "to no more
# than the threshold for compressed ordinary object pointers ... 26GB is safe on most systems".
ES_HEAP_CAP_FRACTION = 0.5
ES_HEAP_OOPS_CEILING_GIB = 26


# CrateDB: the heap is 25% of the memory the node may use, between 1 GB and 30.5 GB.
CRATEDB_HEAP_FRACTION = 0.25
CRATEDB_HEAP_MIN_GIB = 1
CRATEDB_HEAP_MAX_GIB = 30.5


def is_cratedb(backend):
    return str(backend).startswith("cratedb")


def is_neo4j(backend):
    return "neo4j" in str(backend)


def is_elasticsearch(backend):
    return str(backend).startswith("elasticsearch")


def _gib(spec):
    m = re.fullmatch(r"(\d+)([gm])", str(spec))
    n = int(m.group(1))
    return n if m.group(2) == "g" else n / 1024.0


def parse_recommendation(output):
    """(heap_initial, heap_max, pagecache) as printed, from the tool's `--docker` output."""

    def get(name):
        m = re.search(r"^NEO4J_server_memory_" + name + r"='([^']+)'", output, re.M)
        return m.group(1) if m else None

    return get("heap_initial__size"), get("heap_max__size"), get("pagecache_size")


def elasticsearch_heap(tier_heap, cap):
    """The tier's heap, brought under Elastic's two ceilings (half the cap, the compressed-oops threshold), as `<n>g`."""
    gib = min(_gib(tier_heap), _gib(cap) * ES_HEAP_CAP_FRACTION, ES_HEAP_OOPS_CEILING_GIB)
    return f"{int(gib)}g" if gib == int(gib) else f"{int(gib * 1024)}m"


def cratedb_heap(cap):
    """CrateDB's documented heap for a cell whose cap is `cap`: a quarter of it, clamped to [1 GB, 30.5 GB], as `<n>g` or `<n>m`."""
    gib = min(max(_gib(cap) * CRATEDB_HEAP_FRACTION, CRATEDB_HEAP_MIN_GIB), CRATEDB_HEAP_MAX_GIB)
    return f"{int(gib)}g" if gib == int(gib) else f"{int(gib * 1024)}m"


def heap_for(backend, tier_heap, cap):
    """The heap this arm runs with at a tier whose half-cap heap is `tier_heap` and whose cap is `cap`."""
    if is_neo4j(backend):
        return NEO4J_MEMORY[cap][0]
    if is_elasticsearch(backend):
        return elasticsearch_heap(tier_heap, cap)
    if is_cratedb(backend):
        return cratedb_heap(cap)
    return tier_heap


def neo4j_pagecache(cap):
    return NEO4J_MEMORY[cap][1]


# What the JVM and the server need beside the heap and the page cache (thread stacks, metaspace, direct buffers, the native allocator). Neo4j's own check compares
# heap + page cache with the memory of the container and refuses to start when they do not fit ("Invalid memory configuration - exceeds physical memory").
NEO4J_NATIVE_MIB = 1024
# A start error of an engine that says its own memory settings do not fit the container. `breached_cap` reads it like an out-of-memory kill: the cell needs its cap.
MEMORY_START_ERRORS = ("exceeds physical memory",)


def neo4j_floor_mib(heap, cache):
    """The smallest container memory (MiB) that Neo4j's `heap` and `cache` (as the tool prints them: `8g`, `3600m`) fit in: heap + page cache + `NEO4J_NATIVE_MIB`."""
    return int(round((_gib(heap) + _gib(cache)) * 1024)) + NEO4J_NATIVE_MIB


def is_memory_start_error(text):
    """True when `text` (an error of a row) is an engine's refusal to start because its own memory settings do not fit its container."""
    return any(t in str(text or "") for t in MEMORY_START_ERRORS)


def _mib(limit):
    m = re.fullmatch(r"(\d+)([gmGM])", str(limit))
    return int(m.group(1)) * (1024 if m.group(2) in "gG" else 1)


def container_memory(engine, limit, cap_mb):
    """The `docker --memory` of an engine's container: `limit` (what the queue gives this run, as `docker_memory` returns it) raised to the floor the engine class states
    (`engine.memory_floor_mb()`, None for an engine whose settings follow its limit), never above the cell's cap `cap_mb`. This is the one place the rule lives, for the
    calibration, the timed pass and every lane: an engine whose own settings need a minimum is never given less than it, a learned limit included."""
    floor = getattr(engine, "memory_floor_mb", lambda: None)()
    if not floor:
        return limit
    return f"{max(_mib(limit), min(int(floor), int(cap_mb)))}m"


def regenerate(caps):
    """Run the tool from the pinned image for each cap and write the file the test reads."""
    out = {"image": "neo4j@" + NEO4J_IMAGE_DIGEST, "command": NEO4J_RECOMMENDATION_COMMAND, "caps": {}}
    for cap in caps:
        cmd = NEO4J_RECOMMENDATION_COMMAND.format(cap=cap).split()
        r = subprocess.run(cmd, capture_output=True, text=True, check=True)
        hi, hm, pc = parse_recommendation(r.stdout)
        assert hi == hm and hm and pc, (cap, hi, hm, pc)
        out["caps"][cap] = {"heap_initial": hi, "heap_max": hm, "pagecache": pc, "output": r.stdout}
    with open(NEO4J_RECOMMENDATION_FILE + ".new", "w") as f:
        json.dump(out, f, indent=1, sort_keys=False)
        f.write("\n")
    os.replace(NEO4J_RECOMMENDATION_FILE + ".new", NEO4J_RECOMMENDATION_FILE)
    print("wrote", NEO4J_RECOMMENDATION_FILE)
    for cap, v in out["caps"].items():
        print(f'    "{cap}": ("{v["heap_max"]}", "{v["pagecache"]}"),')


if __name__ == "__main__":
    if "--regenerate" not in sys.argv:
        sys.exit(__doc__)
    with open(NEO4J_RECOMMENDATION_FILE) as f:  # the caps already listed, plus any named after --regenerate
        listed = set(json.load(f)["caps"])
    regenerate(sorted(listed | set(sys.argv[sys.argv.index("--regenerate") + 1 :]), key=_gib))
