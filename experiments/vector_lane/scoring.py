"""Recall by score, the operating-point rule and latency summaries (PREREG-vector-lane.md sections 2 and 3)."""

import numpy as np

K = 10
TARGET = 0.95
CHOICE_TARGET = 0.955  # the search effort is chosen at this recall, on queries that are never timed: a small margin above the target, so that a build that lands a little lower still reaches 0.95 (#881)
CALIBRATION_EVERY = 5  # the queries at positions 4, 9, 14, ... (a fifth of them) choose the effort; the others are timed and scored. A fixed rule of position, the same for every arm and dataset
SMOKE_BEST_FLOOR = 0.90  # the smoke (10,000 vectors, 100 queries) passes a "not reached" cell whose best recall is at least this: indexes built fresh each run vary by a few points (#500)
LADDER = (10, 12, 16, 20, 24, 32, 40, 48, 64, 80, 96, 128, 160, 192, 256, 320, 384, 512, 640, 768, 1000)


def exact_scores_matrix(metric, rows, q):
    """Scores of one query q against rows, float64, in the published convention (smaller is better)."""
    r = np.asarray(rows, dtype=np.float64)
    q = np.asarray(q, dtype=np.float64)
    if metric == "ip":
        return -(r @ q)
    if metric == "l2sq":
        d = r - q
        return np.einsum("ij,ij->i", d, d)
    if metric == "l2":
        d = r - q
        return np.sqrt(np.einsum("ij,ij->i", d, d))
    if metric == "cosine":
        den = np.linalg.norm(r, axis=1) * np.linalg.norm(q)
        return 1.0 - (r @ q) / np.maximum(den, 1e-300)
    raise ValueError(f"unknown score metric {metric!r}")


def recall_by_score(metric, base, queries, returned, gt_scores, tol, k=K):
    """Recall@k by score.

    The threshold of a query is the published score of its k-th neighbour plus `tol`. A returned id is a hit when its exact score, from the
    stored base row, is at or below the threshold. A repeated id counts once; an id outside the base counts as a miss.
    Returns (mean recall, per-query hits array).
    """
    n = len(base)
    hits = np.zeros(len(returned), dtype=np.int64)
    for i, ids in enumerate(returned):
        seen = []
        for v in ids:
            v = int(v)
            if 0 <= v < n and v not in seen:
                seen.append(v)
        seen = seen[:k]
        if not seen:
            continue
        sc = exact_scores_matrix(metric, base[np.array(seen)], queries[i])
        hits[i] = int(np.sum(sc <= float(gt_scores[i, k - 1]) + tol))
    return float(hits.sum()) / (k * len(returned)), hits


def select_operating_point(measure, ladder=LADDER, target=TARGET):
    """The engine's own smallest breadth on the ladder that reaches the target, from the bottom up.

    `measure(breadth)` returns the recall at that breadth. Returns a dict: outcome ("reached" or "not reached"), breadth, recall (the best
    one when not reached) and tried [(breadth, recall)]. The ladder is fixed and never derived from one engine's results.
    """
    tried = []
    for b in ladder:
        r = measure(b)
        tried.append((b, r))
        if r >= target:
            return {"outcome": "reached", "breadth": b, "recall": r, "tried": tried}
    best_b, best_r = max(
        tried, key=lambda t: (t[1], -(t[0] or 0))
    )  # an index that takes no breadth has the one rung None
    return {"outcome": "not reached", "breadth": best_b, "recall": best_r, "tried": tried}


def latency_summary(seconds):
    a = np.asarray(seconds, dtype=np.float64) * 1000.0
    if a.size == 0:
        return {"p50_ms": None, "p95_ms": None, "p99_ms": None, "mean_ms": None}
    return {
        "p50_ms": float(np.percentile(a, 50)),
        "p95_ms": float(np.percentile(a, 95)),
        "p99_ms": float(np.percentile(a, 99)),
        "mean_ms": float(a.mean()),
    }
