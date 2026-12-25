"""LDBC SNB BI in the graph OLAP lane (experiments/graph_lanes/graph_snb_bi.py, humemai/mmdbbench#993): off by default, the stand-in answered by the SQLite
reference, and every graph database registered with the 20 queries and a text for each.

No docker, no JVM and no server here; the engines themselves are checked by the adapter smoke (`adapter_ci.graph_suite_check`).
"""

import argparse
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(HERE, "graph_lanes")
for p_ in (GL, os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import graph_cells as gc  # noqa: E402
import graph_cli  # noqa: E402
import graph_snb_bi as bi  # noqa: E402


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("snbbiroot"))
    bi.generate(r, "micro")
    return r


def test_snb_bi_is_off_unless_the_data_root_is_snb_bi(root, tmp_path):
    default = gc.cell_list(["sqlite", "ladybugdb"], gc.scale_name("small"))
    assert not [c for c in default if c["workload"] in bi.IDS]
    on = gc.cell_list(["sqlite"], bi.scale_name(root, "micro"))
    assert [c["workload"] for c in on] == bi.IDS


def test_every_database_has_the_twenty_queries():
    assert len(bi.IDS) == 20
    for name, eng in bi.ENGINES.items():
        assert sorted(eng.FORMS) == sorted(bi.IDS), name
        assert all(callable(getattr(eng, forms[0])) for forms in eng.FORMS.values()), name
    text = bi.query_texts()
    for title in ("Neo4j", "ArcadeDB", "LadybugDB", "HumemDB", "ArangoDB", "SurrealDB"):
        assert title in text


def test_every_rewrite_says_why():
    for folder, _, files in os.walk(bi.QUERIES):
        if os.path.basename(folder) in ("cypher", "snb_bi_queries"):
            continue
        for name in files:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                assert "rewrite:" in fh.read(), os.path.join(folder, name)


def test_the_reference_answers_the_stand_in(root, tmp_path):
    work = str(tmp_path / "study")
    args = argparse.Namespace(
        data_root=root, work=work, cpus="0-1", mem_gb=1, profile="micro", backend="sqlite", cap_s=60
    )
    assert graph_cli.cmd_prepare(args) == 0 and graph_cli._load_body(args) == 0 and graph_cli.cmd_qualify(args) == 0
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert sorted(forms) == sorted(bi.IDS)
    assert {f["outcome"] for f in forms.values()} <= {"answered", "rewrite"}, forms
