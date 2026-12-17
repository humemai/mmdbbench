"""Test of build_caselaw_join.py on a small invented set: the join, the removal of self loops, repeats, unknown and outside ids, the prefix rule, the bytes of the
edge files, a local COLD parquet part, and the byte ranges of the 1M and 3M vector prefixes against the manifest (humemai/mmdbbench#342). No network."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_caselaw_join as J  # noqa: E402

CASE = np.array([50, 10, 30, 20, 40, 60, 70, 80], dtype=np.int64)  # case id of row 0 to 7, not in sorted order
COLD = {
    10: [101, 102],
    20: [201],
    30: [301],
    40: [401],
    50: [501],
    60: [],
    99: [999],
}  # case 99 is not in the set, case 60 has no opinion, 70 and 80 are not in COLD
CITES = [(501, 101), (102, 101), (201, 301), (201, 301), (301, 999), (401, 201), (101, 501), (777, 101)]
# 501 -> 101: row 0 -> row 1; 102 -> 101: both opinions of row 1, a self loop; 201 -> 301 twice: row 3 -> row 2 once; 301 -> 999: 999 is outside the set;
# 401 -> 201: row 4 -> row 3; 101 -> 501: row 1 -> row 0; 777 -> 101: 777 is no opinion of any case
WANT = [(0, 1), (1, 0), (3, 2), (4, 3)]


def pairs():
    c = [k for k, v in COLD.items() for _ in v]
    o = [x for v in COLD.values() for x in v]
    return np.array(c, dtype=np.int64), np.array(o, dtype=np.int64)


def batches():
    a = np.array([x for x, _ in CITES], dtype=np.int64)
    b = np.array([y for _, y in CITES], dtype=np.int64)
    yield a[:3], b[:3]  # two blocks, as a large file arrives
    yield a[3:], b[3:]


def test_the_join_keeps_unique_case_to_case_edges_only():
    cc, oo = pairs()
    keys, counts = J.join(CASE, cc, oo, batches())
    assert [(int(k // 8), int(k % 8)) for k in keys] == WANT
    assert counts["case_to_case_unique_edges"] == 4 and counts["self_loop_case_edges"] == 1
    assert counts["citation_map_edges"] == 8 and counts["edges_with_both_ends_in_caselaw_set"] == 6
    assert counts["caselaw_rows_with_opinion_id"] == 5 and counts["opinion_ids_shared_by_two_cases"] == 0
    assert counts["cold_opinion_rows_in_caselaw_set"] == 6  # case 99 is outside the set


def test_a_prefix_keeps_the_edges_with_both_ends_inside(tmp_path, monkeypatch):
    cc, oo = pairs()
    monkeypatch.setattr(J, "PREFIXES", (4, 6))
    res = J.build(CASE, cc, oo, batches(), str(tmp_path))
    assert sorted(res["prefixes"]) == ["4", "6", "8"]
    assert res["files"]["edges_4.u32"]["rows"] == 3  # (4, 3) has an end outside the first 4 rows
    assert res["files"]["edges_6.u32"]["rows"] == 4 and res["files"]["edges_8.u32"]["rows"] == 4
    raw = (tmp_path / "edges_6.u32").read_bytes()
    assert len(raw) == 4 * 8 == res["files"]["edges_6.u32"]["bytes"]
    assert hashlib.sha256(raw).hexdigest() == res["files"]["edges_6.u32"]["sha256"]
    assert [tuple(int(x) for x in r) for r in np.frombuffer(raw, dtype="<u4").reshape(-1, 2)] == WANT
    p4 = res["prefixes"]["4"]
    assert p4["edges"] == 3 and p4["share_nodes_with_an_edge"] == 1.0 and p4["share_nodes_with_out_edge"] == 0.75


def test_the_bytes_do_not_depend_on_the_batching(tmp_path):
    cc, oo = pairs()
    one = J.build(CASE, cc, oo, batches(), str(tmp_path / "a"))
    a = np.array([x for x, _ in CITES], dtype=np.int64)
    b = np.array([y for _, y in CITES], dtype=np.int64)
    perm = np.random.default_rng(1).permutation(len(a))
    two = J.build(CASE, cc, oo, iter([(a[perm], b[perm])]), str(tmp_path / "b"))
    assert one["files"] == two["files"]


def test_a_local_cold_part_is_read_by_its_two_columns(tmp_path):
    ids = pa.array([10, 20, 99], type=pa.int32())
    ops = pa.array(
        [[{"opinion_id": 101}, {"opinion_id": 102}], [{"opinion_id": 201}], []],
        type=pa.list_(pa.struct([("opinion_id", pa.int32()), ("text", pa.string())])),
    )
    pq.write_table(
        pa.table({"id": ids, "opinions": ops, "other": pa.array(["x", "y", "z"])}), tmp_path / "part-0.parquet"
    )
    c, o = J.read_cold([str(tmp_path / "part-0.parquet")])
    assert c.tolist() == [10, 10, 20] and o.tolist() == [101, 102, 201]


def test_the_metadata_reader_counts_a_doc_id_that_is_not_the_line_number(tmp_path):
    p = tmp_path / "m.jsonl"
    p.write_text('{"doc_id": 0, "case_id": 5}\n{"doc_id": 7, "case_id": 6}\n')
    ids, bad = J.read_metadata(str(p))
    assert ids.tolist() == [5, 6] and bad == 1


def test_the_vector_prefix_ranges_equal_the_manifest_and_the_design():
    m = json.loads((HERE.parent.parent / "datasets" / "manifest.json").read_text())
    f = [x for d in m["datasets"] if d["id"] == "caselaw-1536" for x in d["files"] if x["kind"] == "range"][0]
    rng, n = J.vector_prefix_range(1_000_000, 1536)
    assert rng == f["range"] and n == f["bytes"]
    assert J.vector_prefix_range(3_000_000, 1536) == (
        "0-18432000007",
        18_432_000_008,
    )  # 18.43 GB, the medium size of the vector lane
    assert J.vector_prefix_range(3_000_000, 768)[1] == 9_216_000_008  # 9.22 GB


def test_compare_names_a_changed_file_and_a_changed_count():
    res = {"counts": {"x": 1}, "files": {"edges_4.u32": {"bytes": 8, "sha256": "a", "rows": 1}}}
    entry = {
        "counts": {"x": 2},
        "files": [{"path": "caselaw-courtlistener-join/edges_4.u32", "bytes": 8, "sha256": "b", "rows": 1}],
    }
    bad = J.compare(res, entry)
    assert len(bad) == 2 and any("sha256" in b for b in bad) and any("counts.x" in b for b in bad)


def test_a_range_response_must_be_206_with_the_matching_content_range_and_length():
    import pytest

    J.check_range_response(206, "bytes 10-19/100", b"x" * 10, 10, 19)
    J.check_range_response(206, "bytes 10-19/*", b"x" * 10, 10, 19)
    with pytest.raises(ValueError, match="not 206"):
        J.check_range_response(200, None, b"x" * 100, 10, 19)  # the whole object, Range ignored
    with pytest.raises(ValueError, match="Content-Range"):
        J.check_range_response(206, "bytes 0-9/100", b"x" * 10, 10, 19)
    with pytest.raises(ValueError, match="Content-Range"):
        J.check_range_response(206, None, b"x" * 10, 10, 19)
    with pytest.raises(OSError, match="expected"):
        J.check_range_response(206, "bytes 10-19/100", b"x" * 4, 10, 19)
