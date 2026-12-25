"""LSQB Q1 to Q9 in the graph lanes (experiments/graph_lanes/graph_lsqb.py, humemai/mmdbbench#993): off by default, the loader of LSQB's files, the oracle against
LSQB's published SQL on SQLite, and every graph database's class with a text for each query.

No docker, no JVM and no server here; the engines themselves are checked by the adapter smoke (`adapter_ci.graph_lsqb_check`).
"""

import argparse
import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(HERE, "graph_lanes")
for p_ in (GL, os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import graph_cells as gc  # noqa: E402
import graph_cli  # noqa: E402
import graph_engines as ge  # noqa: E402
import graph_lsqb as lsqb  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("lsqbroot"))
    lsqb.generate(r, "smoke")
    return r


def test_lsqb_is_off_unless_the_data_root_is_lsqb(root, tmp_path):
    default = gc.cell_list(["sqlite", "ladybugdb"], gc.scale_name("small"))
    assert not [c for c in default if c["workload"] in gc.LSQB] and not set(gc.LSQB) & set(gc.ALL)
    on = gc.cell_list(["sqlite", "ladybugdb"], gc.scale_name("small", lsqb.suite_of(root)))
    assert [c["workload"] for c in on] == gc.LSQB * 2  # and no write cell
    assert lsqb.suite_of(root) == "lsqb" and lsqb.suite_of(str(tmp_path)) == "lanes"


def test_the_published_counts_are_the_design_pages():
    text = "; ".join(f"Q{i} {n:,}" for i, n in enumerate(lsqb.EXPECTED["1"], 1))
    assert text in DESIGN


def test_every_graph_database_of_the_kit_has_the_nine_queries():
    graph = {n for n in ge.ENGINES if n not in ("sqlite", "mongodb")}  # MongoDB is not on the roster of #788
    assert set(lsqb.ENGINES) == graph | {"sqlite"}
    for name, cls in lsqb.ENGINES.items():
        assert sorted(cls.FORMS) == gc.LSQB, name
        assert all(hasattr(cls, f) for forms in cls.FORMS.values() for f in forms), name
    assert list(lsqb.CYPHER) == list(lsqb.LB_CYPHER) == list(lsqb.AQL) == list(lsqb.SURREAL) == list(lsqb.SQL)


def test_humemdb_rewrite_names_only_tables_of_the_schema():
    declared = set(re.findall(r"CREATE REL TABLE (\w+)", lsqb.LsqbHumemDB.SCHEMA))
    for q in gc.LSQB:
        for text in lsqb.humem_texts(q):
            assert set(re.findall(r"\[:(\w+)\]", text)) <= declared, (q, text)


def test_the_oracle_and_the_published_sql_agree_on_the_stand_in(root, tmp_path, capsys):
    params, golden = lsqb.draw_params(root)
    assert all(golden[q][0][0][0] > 0 for q in gc.LSQB), golden
    work = str(tmp_path / "study")
    args = argparse.Namespace(
        data_root=root, work=work, cpus="0-1", mem_gb=1, profile="smoke", backend="sqlite", cap_s=60
    )
    assert graph_cli.cmd_prepare(args) == 0 and graph_cli._load_body(args) == 0 and graph_cli.cmd_qualify(args) == 0
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert sorted(forms) == gc.LSQB and {f["outcome"] for f in forms.values()} == {"answered"}, forms


def test_the_loader_of_lsqbs_files(root, tmp_path):
    nodes, edges = lsqb.read_data(root)
    src = tmp_path / "projected-fk"
    src.mkdir()
    for n in lsqb.NODES:
        (src / f"{n}.csv").write_text(f"id:ID({n})\n" + "".join(f"{i}\n" for i in nodes[n]))
    for f, _, a, b in lsqb.EDGES:
        (src / f"{f}.csv").write_text(f":START_ID({a})|:END_ID({b})\n" + "".join(f"{x}|{y}\n" for x, y in edges[f]))
    out = str(tmp_path / "data")
    man = lsqb.build(str(src), out, "1")
    assert lsqb.read_data(out) == (nodes, edges)
    assert lsqb.scale_name(out, "smoke") == "lsqb_small" and lsqb.scale_name(root, "smoke") == "lsqb_smoke"
    assert man["tables"] == json.load(open(os.path.join(root, "inputs.json")))["tables"]
    assert [v[0][0][0] for v in lsqb.draw_params(out)[1].values()] == lsqb.EXPECTED["1"]
