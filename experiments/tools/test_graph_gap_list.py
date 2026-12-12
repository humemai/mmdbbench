"""graph_gap_list.py on a tiny rows file: medians over repetitions, the leader, the ratio to the columnar engine, censored marks, ArcadeDB arms."""

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import graph_gap_list as g  # noqa: E402

COLS = [
    "lane",
    "rc",
    "backend",
    "workload",
    "scale",
    "gav",
    "engine_backend",
    "hop1_p50_ms",
    "triangles_p50_ms",
    "triangles_censored",
]


def rows(path, items):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, COLS, restval="")
        w.writeheader()
        for it in items:
            w.writerow({"lane": "l2", "rc": "0", **it})


def test_medians_leader_ratio_and_censoring(tmp_path):
    p = str(tmp_path / "r.csv")
    rows(
        p,
        [{"backend": "ladybug_graph", "workload": "oltp", "scale": "sf1", "hop1_p50_ms": v} for v in ("1", "3", "2")]
        + [{"backend": "neo4j_graph", "workload": "oltp", "scale": "sf1", "hop1_p50_ms": "10"}]
        + [
            {"backend": "ladybug_graph", "workload": "olap", "scale": "sf1full", "triangles_p50_ms": "50"},
            {
                "backend": "neo4j_graph",
                "workload": "olap",
                "scale": "sf1full",
                "triangles_p50_ms": "300000",
                "triangles_censored": "True",
            },
            {
                "backend": "arcadedb_graph_embedded",
                "workload": "olap",
                "scale": "sf1full",
                "gav": "True",
                "engine_backend": "jvm",
                "triangles_p50_ms": "5",
            },
        ],
    )
    d = g.collect(p)
    hop = d[("oltp", "sf1", "1 hop")]
    assert hop["ladybug_graph"][0] == 2.0 and hop["neo4j_graph"][0] == 10.0
    tri = d[("olap", "sf1full", "triangles")]
    assert "arcadedb_graph_embedded[jvm]+gav" in tri and tri["neo4j_graph"][1] is True
    text, stats = g.table(d, "ladybug_graph")
    assert "neo4j_graph >6000.0" in text and stats == {"leads": 1, "behind": 1, "absent": 0}
    assert "| 1 hop | ladybug_graph | 2 | 2 | 1.0 |" in g.summary(d, "ladybug_graph")
