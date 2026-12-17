"""Test of check_snb_counts.py on tiny archives built in the test: the vertex, edge and merged foreign key counts of an Interactive set, the update stream operations, a BI
snapshot with batches, the parquet update archive, and that a changed count is named (humemai/mmdbbench#340). Needs the `zstd` program, as the tool does."""

import gzip
import io
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_snb_counts as S  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("zstd") is None, reason="zstd is not installed")


def pack(path, members):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as t:
        for name, data in members.items():
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))
    subprocess.run(["zstd", "-q", "-f", "-o", str(path)], input=raw.getvalue(), check=True)


def test_interactive_counts_vertices_edges_and_the_merged_foreign_keys(tmp_path):
    d = "social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter/"
    members = {
        d
        + "dynamic/person_0_0.csv": b"id|firstName|lastName|gender|birthday|creationDate|locationIP|browserUsed|place|language|email\n1|A|B|f|1|2|ip|ff|10|en|a@b\n2|C|D|m|1|2|ip|ff||en|c@d\n",
        d + "dynamic/person_knows_person_0_0.csv": b"Person.id|Person.id|creationDate\n1|2|5\n2|1|5\n",
        d
        + "dynamic/post_0_0.csv": b"id|imageFile|creationDate|locationIP|browserUsed|language|content|length|creator|Forum.id|place\n7||1|ip|ff|en|a|b|c|1|9|8\n",  # content holds no bar here
        d
        + "dynamic/comment_0_0.csv": b"id|creationDate|locationIP|browserUsed|content|length|creator|place|replyOfPost|replyOfComment\n8|1|ip|ff|x|y|z|1|9|7|\n9|1|ip|ff|a|b|1|9||8\n",
        d + "static/place_0_0.csv": b"id|name|url|type|isPartOf\n1|X|u|continent|\n2|Y|u|country|1\n",
        d + "updateStream_0_0_person.csv": b"1|0|1|x|y\n2|0|1|x|y\n",
        d + "updateStream_0_0_forum.csv": b"1|0|5|x\n1|0|6|x\n",
        d + "dynamic/.person_0_0.csv.crc": b"junk",
    }
    pack(tmp_path / "i.tar.zst", members)
    got = S.count_interactive(str(tmp_path / "i.tar.zst"))
    assert got["vertices"] == {"person": 2, "post": 1, "comment": 2, "place": 2}
    assert got["edge_files"] == {"person_knows_person": 2}
    # person: one place (the second row has none); post: creator, forum and place; place: the isPartOf of one row (the continent has none)
    assert (
        got["foreign_key_edges"]["person"] == 1
        and got["foreign_key_edges"]["post"] == 3
        and got["foreign_key_edges"]["place"] == 1
    )
    assert got["update_stream_operations"] == {"1": 2, "5": 1, "6": 1}
    assert got["total_vertices"] == 7 and got["total_edges"] == 2 + sum(got["foreign_key_edges"].values())


def test_bi_rows_are_summed_over_batches_without_the_headers(tmp_path):
    base = "bi-sf1-composite-merged-fk/graphs/csv/bi/composite-merged-fk/"
    gz = lambda b: gzip.compress(b)  # noqa: E731
    members = {
        base + "initial_snapshot/dynamic/Person/part-0.csv.gz": gz(b"id\n1\n2\n"),
        base + "initial_snapshot/dynamic/Person/part-1.csv.gz": gz(b"id\n3\n"),
        base + "inserts/dynamic/Person/batch_id=2012-01-01/part-0.csv.gz": gz(b"id\n4\n"),
        base + "inserts/dynamic/Person/batch_id=2012-01-02/part-0.csv.gz": gz(b"id\n"),
        base + "inserts/dynamic/Person/_SUCCESS": b"",
    }
    pack(tmp_path / "bi.tar.zst", members)
    got = S.count_bi(str(tmp_path / "bi.tar.zst"))
    assert got["rows"] == {"initial_snapshot/dynamic/Person": 3, "inserts/dynamic/Person": 1}
    assert (
        got["part_files"] == {"initial_snapshot/dynamic/Person": 2, "inserts/dynamic/Person": 2}
        and got["total_rows"] == 4
    )


def test_updates_archive_counts_parquet_rows_per_entity(tmp_path):
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    buf = io.BytesIO()
    pq.write_table(pa.table({"id": [1, 2, 3]}), buf)
    pack(
        tmp_path / "u.tar.zst",
        {
            "interactive-updates-sf1/inserts/Person.parquet": buf.getvalue(),
            "interactive-updates-sf1/deletes/Person.parquet": buf.getvalue(),
        },
    )
    got = S.count_updates(str(tmp_path / "u.tar.zst"))
    assert got["rows"] == {"deletes/Person": 3, "inserts/Person": 3} and got["total_rows"] == 6


def test_a_changed_count_is_named():
    bad = []
    S.diff(
        "f",
        {"vertices": {"person": 2, "post": 1}, "total": 3},
        {"vertices": {"person": 2, "post": 2, "tag": 1}, "total": 4},
        bad,
    )
    assert sorted(bad) == [
        "f/total: counted 4, the pin says 3",
        "f/vertices/post: counted 2, the pin says 1",
        "f/vertices/tag: counted 1, not in the pin",
    ]


def test_the_archives_are_told_apart_by_name():
    assert (
        S.counter_of("x/social_network-sf10-CsvCompositeMergeForeign-LongDateFormatter.tar.zst") is S.count_interactive
    )
    assert S.counter_of("x/interactive-updates-sf10.tar.zst") is S.count_updates
    assert S.counter_of("x/bi-sf10-composite-merged-fk.tar.zst") is S.count_bi
    assert (
        S.counter_of("x/bi-composite-merged-fk-md5sums.tar.zst") is None
        and S.counter_of("x/snb-sf10-factors.tar.zst") is None
    )


def test_lsqb_tables_are_split_into_nodes_and_edges(tmp_path):
    d = "social-network-sf1-merged-fk/"
    pack(
        tmp_path / "l.tar.zst",
        {d + "Person.csv": b"id\n1\n2\n", d + "Person_knows_Person.csv": b"a|b\n1|2\n", d + ".gitignore": b"x"},
    )
    got = S.count_lsqb(str(tmp_path / "l.tar.zst"))
    assert (
        got["node_tables"] == {"Person": 2}
        and got["edge_tables"] == {"Person_knows_Person": 1}
        and got["total_nodes"] == 2
        and got["total_edges"] == 1
    )
    assert S.counter_of("lsqb-sf1/social-network-sf1-projected-fk.tar.zst") is S.count_lsqb


def test_a_selection_that_matches_no_archive_fails(tmp_path, capsys):
    """`--only` matching nothing (a typo) compared nothing: it must not print OK and exit 0 (humemai/mmdbbench#764)."""
    save = tmp_path / "counts.json"
    rc = S.main(["--sf", "1", "--dir", str(tmp_path), "--only", "no-such-archive-name", "--save", str(save)])
    out = capsys.readouterr().out
    assert rc != 0
    assert "no archive matched" in out
    assert "OK: every count equals the manifest" not in out
    assert not save.exists()  # nothing to keep as a record of the run


def test_print_mode_with_no_matching_archive_also_fails(tmp_path):
    assert S.main(["--sf", "1", "--dir", str(tmp_path), "--only", "no-such-archive-name", "--print"]) != 0
