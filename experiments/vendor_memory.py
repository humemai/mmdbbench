"""Common heap ceiling for fresh runs and Neo4j page cache recommendations.

Keep the pinned tool output to verify the page cache table and reproduce historical settings.
Only its page cache column applies to new runs. The heap follows the same nominal cell budget
for every JVM, even if calibration temporarily limits a container to less.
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

# Elastic's upper bounds leave room for filesystem cache and native allocations. Use them
# for all engines so matching the ceiling never requires exceeding them on Elasticsearch.
HEAP_CEILING_MIB = 26 * 1024


def jvm_heap(mem_gb):
    """Half the registered GiB budget in whole MiB, at most 26 GiB, as a JVM size."""
    mib = min(int(mem_gb * 512), HEAP_CEILING_MIB)
    if mib < 1:
        raise ValueError(f"invalid JVM memory budget: {mem_gb} GiB")
    return f"{mib}m" if mib % 1024 else f"{mib // 1024}g"


def elasticsearch_heap(es, container, heap):
    """Check only the heap arguments and retain the startup evidence, outside the query loop."""
    (node,) = es.nodes.info(node_id="_local", metric="jvm")["nodes"].values()
    jvm = node["jvm"]
    flags = [x for x in jvm["input_arguments"] if x.startswith(("-Xms", "-Xmx"))]
    if flags != [f"-Xmx{heap}"]:
        raise RuntimeError(f"Elasticsearch heap flags {flags!r}, expected only -Xmx{heap}")
    try:
        log = subprocess.run(["docker", "logs", "--tail", "300", container], capture_output=True, timeout=10)
        warned = b"initial heap size [" in (log.stdout + log.stderr) if log.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        warned = None
    return {
        "jvm_heap_flags": flags,
        "jvm_heap_init_mib": int(jvm["mem"]["heap_init_in_bytes"]) // 1048576,
        "jvm_heap_max_mib": int(jvm["mem"]["heap_max_in_bytes"]) // 1048576,
        "jvm_heap_resize_warning_seen": warned,
    }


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


# What the JVM and the server need beside the heap and the page cache (thread stacks, metaspace, direct buffers, the native allocator). Neo4j's own check compares
# heap + page cache with the memory of the container and refuses to start when they do not fit ("Invalid memory configuration - exceeds physical memory").
NEO4J_NATIVE_MIB = 1024
# A start error of an engine that says its own memory settings do not fit the container. `breached_cap` reads it like an out-of-memory kill: the cell needs its cap.
MEMORY_START_ERRORS = ("exceeds physical memory",)


def neo4j_floor_mib(heap, cache):
    """The smallest container memory (MiB) that Neo4j's `heap` and `cache` (as the tool prints them: `8g`, `3600m`) fit in: heap + page cache + `NEO4J_NATIVE_MIB`."""
    return int(round((_gib(heap) + _gib(cache)) * 1024)) + NEO4J_NATIVE_MIB


def neo4j_memory(mem_gb, *, quarter_cache=False):
    """Keep the vendor cache for standalone servers and a quarter for lifecycle and shared deployments."""
    heap = jvm_heap(mem_gb)
    key = f"{int(mem_gb)}g"
    if not quarter_cache and mem_gb == int(mem_gb) and key in NEO4J_MEMORY:
        return heap, NEO4J_MEMORY[key][1], "common heap, vendor page cache"
    source = "quarter page cache" if quarter_cache else "fallback page cache at 25 percent"
    return heap, f"{int(mem_gb * 256)}m", f"common heap, {source}"


def neo4j_admission_mb(backend, mem_gb, *, lifecycle=False):
    """Minimum to charge before launching the container. Never reserve above the registered cap."""
    if backend == "composed_qdrant_neo4j_sqlite":
        return int(mem_gb * 1024)  # Qdrant shares the container. No learned shrink for this stack.
    if backend != "neo4j":
        return 0
    heap, cache, _ = neo4j_memory(mem_gb, quarter_cache=lifecycle)
    return min(int(mem_gb * 1024), neo4j_floor_mib(heap, cache))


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
