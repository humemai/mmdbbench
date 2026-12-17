"""check_openalex_published.py: a file SHA256SUMS lists outside small/ and large/ (the `ids/` files) is checked, not skipped (humemai/mmdbbench#766)."""

import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_openalex_published as C  # noqa: E402


def _tree(tmp_path):
    (tmp_path / "ids").mkdir()
    (tmp_path / "small").mkdir()
    (tmp_path / "ids" / "a.txt").write_bytes(b"ids")
    sums = {"ids/a.txt": hashlib.sha256(b"ids").hexdigest(), "small/x.jsonl.gz": "0" * 64}
    return sums


def test_an_intact_id_file_passes_and_work_folders_are_left_to_the_scan(tmp_path):
    C.FAILURES.clear()
    assert C.check_listed_extras(str(tmp_path), _tree(tmp_path)) == 1
    assert C.FAILURES == []


def test_a_changed_or_missing_id_file_fails(tmp_path):
    sums = _tree(tmp_path)
    C.FAILURES.clear()
    (tmp_path / "ids" / "a.txt").write_bytes(b"changed")
    C.check_listed_extras(str(tmp_path), sums)
    assert len(C.FAILURES) == 1 and "ids/a.txt" in C.FAILURES[0]
    C.FAILURES.clear()
    (tmp_path / "ids" / "a.txt").unlink()
    C.check_listed_extras(str(tmp_path), sums)
    assert len(C.FAILURES) == 1 and "not found" in C.FAILURES[0]
    C.FAILURES.clear()
