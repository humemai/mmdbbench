"""vector_lane: recall by score, the operating-point rule, the fixed ladder (humemai/mmdbbench#265)."""

import numpy as np
import pytest

from vector_lane import scoring


def toy():
    rng = np.random.default_rng(3)
    base = rng.normal(size=(200, 6)).astype("f4")
    q = rng.normal(size=(4, 6)).astype("f4")
    return base, q


@pytest.mark.parametrize("metric", ["ip", "l2sq", "l2", "cosine"])
def test_exact_scores_smaller_is_better_and_match_definitions(metric):
    base, q = toy()
    s = scoring.exact_scores_matrix(metric, base, q[0])
    b, x = base.astype("f8"), q[0].astype("f8")
    want = {
        "ip": -(b @ x),
        "l2sq": ((b - x) ** 2).sum(1),
        "l2": np.sqrt(((b - x) ** 2).sum(1)),
        "cosine": 1 - (b @ x) / (np.linalg.norm(b, axis=1) * np.linalg.norm(x)),
    }[metric]
    assert np.allclose(s, want)


def test_perfect_answers_give_recall_one_and_wrong_ones_zero():
    base, q = toy()
    gt_ids, gt_sc = [], []
    for x in q:
        s = scoring.exact_scores_matrix("l2sq", base, x)
        o = np.argsort(s, kind="stable")[:100]
        gt_ids.append(o)
        gt_sc.append(s[o])
    gt_sc = np.array(gt_sc)
    r, hits = scoring.recall_by_score("l2sq", base, q, [g[:10] for g in gt_ids], gt_sc, 1e-6)
    assert r == 1.0 and list(hits) == [10] * 4
    worst = [np.argsort(-scoring.exact_scores_matrix("l2sq", base, x))[:10] for x in q]
    assert scoring.recall_by_score("l2sq", base, q, worst, gt_sc, 1e-6)[0] == 0.0


def test_a_near_tied_neighbour_counts_by_score_not_by_id():
    base = np.zeros((5, 2), dtype="f4")
    base[:, 0] = [0.0, 1.0, 1.00001, 2.0, 3.0]
    q = np.zeros((1, 2), dtype="f4")
    sc = np.array([[0.0, 1.0, 1.0]], dtype="f4")  # published: ids 0,1 and a tie at 1.0 (published id 1, ours 2)
    ret = [np.array([0, 2])]
    assert scoring.recall_by_score("l2sq", base, q, ret, sc, 1e-4, k=3)[0] == pytest.approx(2 / 3)
    assert scoring.recall_by_score("l2sq", base, q, ret, sc, 1e-9, k=3)[0] == pytest.approx(1 / 3)


def test_duplicates_count_once_and_bad_ids_are_misses():
    base, q = toy()
    sc = np.array([np.sort(scoring.exact_scores_matrix("l2sq", base, x))[:100] for x in q])
    best = int(np.argmin(scoring.exact_scores_matrix("l2sq", base, q[0])))
    r, hits = scoring.recall_by_score("l2sq", base, q[:1], [np.array([best, best, best, -1, 10**9])], sc[:1], 1e-6)
    assert hits[0] == 1 and r == pytest.approx(0.1)


def test_operating_point_is_the_smallest_breadth_that_reaches_the_target():
    curve = {b: min(1.0, b / 100) for b in scoring.LADDER}
    seen = []
    p = scoring.select_operating_point(lambda b: (seen.append(b), curve[b])[1])
    assert p["outcome"] == "reached" and p["breadth"] == 96
    assert curve[p["breadth"]] >= 0.95 and all(curve[b] < 0.95 for b in seen[:-1])
    assert seen == sorted(seen) and seen[-1] == p["breadth"]  # stops at the first breadth that reaches it


def test_not_reached_prints_the_best_recall_and_its_breadth():
    p = scoring.select_operating_point(lambda b: 0.5 + 0.0001 * b)
    assert p["outcome"] == "not reached" and p["breadth"] == max(scoring.LADDER) and p["recall"] == pytest.approx(0.6)
    assert len(p["tried"]) == len(scoring.LADDER)


def test_the_ladder_and_target_are_the_preregistered_ones():
    assert scoring.LADDER == (
        10,
        12,
        16,
        20,
        24,
        32,
        40,
        48,
        64,
        80,
        96,
        128,
        160,
        192,
        256,
        320,
        384,
        512,
        640,
        768,
        1000,
    )
    assert scoring.TARGET == 0.95 and scoring.K == 10
    assert scoring.LADDER[0] >= scoring.K


def test_latency_summary():
    s = scoring.latency_summary([0.001] * 99 + [0.1])
    assert s["p50_ms"] == pytest.approx(1.0) and s["p99_ms"] > 1.0 and scoring.latency_summary([])["p50_ms"] is None
