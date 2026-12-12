"""The loader of the pinned LDBC SNB files (experiments/graph_lanes/graph_ldbc.py) on a tiny unpacked archive written here in the real layout: the mapping of
the files to the five tables, both directions of a friendship, `creator` read from the end of a line whose text holds odd characters, the selection rule, the
manifest, and one reference engine answering every cell as the oracle does."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(HERE, "graph_lanes")
for p_ in (GL, os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import graph_data as data  # noqa: E402
import graph_ldbc as ldbc  # noqa: E402
import table_core as core  # noqa: E402


def write(path, *lines):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def snb(tmp_path):
    root = str(tmp_path / "snb")
    d, s = os.path.join(root, "dynamic"), os.path.join(root, "static")
    write(
        os.path.join(d, "person_0_0.csv"),
        "id|firstName|lastName|gender|birthday|creationDate|locationIP|browserUsed|place|language|email",
        *[f"{i}|N{i}|L|male|1|2|1.1.1.1|Firefox|{100 + i % 2}|en|x@y" for i in (10, 20, 30, 40)],
    )
    write(
        os.path.join(d, "person_knows_person_0_0.csv"),
        "Person.id|Person.id|creationDate",
        "10|20|5",
        "20|30|6",
        "10|30|7",
    )
    write(
        os.path.join(d, "post_0_0.csv"),
        "id|imageFile|creationDate|locationIP|browserUsed|language|content|length|creator|Forum.id|place",
        "1000||1|1.1.1.1|Firefox|en|text with | pipes and | more|9|10|0|58",
        "1001||1|1.1.1.1|Firefox|en|plain|5|40|0|58",
    )
    write(
        os.path.join(d, "comment_0_0.csv"),
        "id|creationDate|locationIP|browserUsed|content|length|creator|place|replyOfPost|replyOfComment",
        "2000|1|1.1.1.1|Chrome|yes|3|20|86|1000|",
    )
    write(os.path.join(d, "post_hasTag_tag_0_0.csv"), "Post.id|Tag.id", "1000|1", "1000|2", "1001|3")
    write(os.path.join(d, "comment_hasTag_tag_0_0.csv"), "Comment.id|Tag.id", "2000|1", "2000|2")
    write(os.path.join(s, "tag_0_0.csv"), "id|name|url|hasType", "1|a|u|0", "2|b|u|0", "3|c|u|0", "4|d|u|0")
    return root


def test_mapping(tmp_path):
    t = ldbc.read_snb(snb(tmp_path))
    assert t["person"][0] == (10, "N10", 100)
    assert sorted(t["knows"]) == sorted([(10, 20, 5), (20, 10, 5), (20, 30, 6), (30, 20, 6), (10, 30, 7), (30, 10, 7)])
    assert sorted(t["message"]) == [(1000, 10), (1001, 40), (2000, 20)]
    assert len(t["has_tag"]) == 5 and len(t["tag"]) == 4


def test_selection_keeps_best_connected_and_what_hangs_on_them(tmp_path):
    t = ldbc.select(ldbc.read_snb(snb(tmp_path)), 3)
    assert [r[0] for r in t["person"]] == [10, 20, 30]  # person 40 has no friend
    assert all(a in (10, 20, 30) and b in (10, 20, 30) for a, b, _ in t["knows"])
    assert sorted(m for m, _ in t["message"]) == [1000, 2000]
    assert sorted(x for (x,) in t["tag"]) == [1, 2]


def test_build_manifest_and_reference_engine(tmp_path):
    root = str(tmp_path / "root")
    man = ldbc.build(snb(tmp_path), root, 3)
    assert man["generator"]["kind"] == "ldbc" and man["generator"]["selection"] == {"max_persons": 3}
    assert core.verify_inputs(root, man) == []
    tables = data.read_tables(root)
    assert {k: len(v) for k, v in tables.items()} == {k: v["rows"] for k, v in man["tables"].items()}
    g = data.Graph(tables)
    assert g.triangle_count() == [(1,)]
    again = ldbc.build(snb(tmp_path), str(tmp_path / "root2"), 3)
    assert again["files"] == man["files"]  # deterministic bytes
