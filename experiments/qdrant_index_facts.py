"""What Qdrant built the HNSW index with, read back from the server, for the rows of every lane that runs it at the engine's own index defaults (#873, 2026-12-22).

Since v1.21.0 the default `indexing_algorithm` is `auto`: segments of 30,000 points or more that are built from scratch get their graph from PiPNN, which ignores
`ef_construct` and follows `indexing_effort` (default `medium`) and `m`; smaller segments and healed graphs use HNSW insertion
(https://qdrant.tech/documentation/manage-data/indexing/). The collection's configuration reports `indexing_algorithm` and `indexing_effort` only when they were
set, so an unset field is read as the documented default and said so on the row; which algorithm built which segment is not exposed by the API, so the row carries the
points of each segment (telemetry) and the count of segments over the threshold, from which the algorithm follows by the documented rule.
"""

import json
import urllib.request

PIPNN_MIN_POINTS = (
    30_000  # documented: "PiPNN applies to segments of 30,000 or more points that are built from scratch"
)
DEFAULT_ALGORITHM = "auto"
DEFAULT_EFFORT = "medium"


def _value(x):
    return None if x is None else str(getattr(x, "value", x))


def segment_points(host, rest_port, collection, timeout=10):
    """Points of each segment of the collection, from `GET /telemetry?details_level=10`; None when the answer cannot be read."""
    try:
        with urllib.request.urlopen(f"http://{host}:{rest_port}/telemetry?details_level=10", timeout=timeout) as r:
            cols = json.load(r)["result"]["collections"]["collections"]
        out = []
        for col in cols:
            if col.get("id") == collection:
                for sh in col.get("shards", []):
                    out += [int(s["info"]["num_vectors"]) for s in (sh.get("local") or {}).get("segments", [])]
        return sorted(out)
    except Exception:  # noqa: BLE001  the facts are for the page: a failed read is said on the row, never a failed run
        return None


def index_facts(info, points=None):
    """`info`: the answer of `get_collection` (a collection with one unnamed vector); `points`: `segment_points(...)` or None."""
    cfg = info.config
    vec = getattr(cfg.params, "vectors", None)
    hv = getattr(vec, "hnsw_config", None)  # the setting of the vector, which wins over the collection's
    hc = cfg.hnsw_config
    pick = lambda name: _value(getattr(hv, name, None)) or _value(getattr(hc, name, None))  # noqa: E731
    algo, effort = pick("indexing_algorithm"), pick("indexing_effort")
    out = {
        "qdrant_indexing_algorithm": algo or f"{DEFAULT_ALGORITHM} (the default; not set by the lane)",
        "qdrant_indexing_effort": effort or f"{DEFAULT_EFFORT} (the default; not set by the lane)",
        "qdrant_m": getattr(hv, "m", None) or hc.m,
        "qdrant_ef_construct": getattr(hv, "ef_construct", None) or hc.ef_construct,
        "qdrant_rule": f"`auto` builds segments of {PIPNN_MIN_POINTS} points or more with PiPNN (ignores ef_construct, follows indexing_effort and m), the rest with HNSW insertion",
    }
    if points is not None:
        out["qdrant_segment_points"] = points
        out["qdrant_segments_over_pipnn_threshold"] = (
            0 if (algo or DEFAULT_ALGORITHM) == "hnsw" else sum(1 for p in points if p >= PIPNN_MIN_POINTS)
        )
    return out
