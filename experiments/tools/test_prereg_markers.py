"""Test of prereg_markers.py: the counts are the ones #343 printed, a new marker is refused, and a decided one must lower the baseline."""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prereg_markers as P  # noqa: E402


def _tree(tmp_path, a="no marker here", b="x PLACEHOLDER y PLACEHOLDER and UNVERIFIED"):
    root = tmp_path / "experiments"
    (root / "lane_a").mkdir(parents=True)
    (root / "lane_b").mkdir()
    (root / "lane_a" / "PREREG-a.md").write_text(a)
    (root / "lane_b" / "PREREG-b.md").write_text(b)
    (root / "lane_b" / "PREREG.md.in").write_text("PLACEHOLDER PLACEHOLDER")   # a template is not a registration
    return root


def test_counts_words_per_file_and_skips_the_template(tmp_path):
    counts = P.count(_tree(tmp_path))
    assert counts == {"lane_a/PREREG-a.md": {"PLACEHOLDER": 0, "UNVERIFIED": 0}, "lane_b/PREREG-b.md": {"PLACEHOLDER": 2, "UNVERIFIED": 1}}


def test_baseline_ratchet_refuses_growth_and_a_stale_baseline(tmp_path):
    root = _tree(tmp_path)
    base = tmp_path / "base.json"
    assert P.main(["--root", str(root), "--baseline", str(base), "--write"]) == 0
    assert P.main(["--root", str(root), "--baseline", str(base)]) == 0
    (root / "lane_a" / "PREREG-a.md").write_text("now a PLACEHOLDER")
    assert any("new open choice" in p for p in P.problems(P.count(root), json.loads(base.read_text())))
    assert P.main(["--root", str(root), "--baseline", str(base)]) == 1
    (root / "lane_a" / "PREREG-a.md").write_text("no marker")
    (root / "lane_b" / "PREREG-b.md").write_text("one PLACEHOLDER")
    assert any("so the number only falls" in p for p in P.problems(P.count(root), json.loads(base.read_text())))


def test_a_new_file_and_a_gone_file_are_refused(tmp_path):
    root = _tree(tmp_path)
    base = tmp_path / "base.json"
    P.main(["--root", str(root), "--baseline", str(base), "--write"])
    (root / "lane_a" / "PREREG-c.md").write_text("fine")
    assert any("no entry" in p for p in P.problems(P.count(root), json.loads(base.read_text())))
    (root / "lane_a" / "PREREG-c.md").unlink()
    (root / "lane_a" / "PREREG-a.md").unlink()
    assert any("file is gone" in p for p in P.problems(P.count(root), json.loads(base.read_text())))


def test_freeze_needs_zero_and_no_files_is_a_failure(tmp_path):
    root = _tree(tmp_path)
    assert P.main(["--root", str(root), "--freeze"]) == 1
    (root / "lane_b" / "PREREG-b.md").write_text("decided")
    assert P.main(["--root", str(root), "--freeze"]) == 0
    assert P.main(["--root", str(tmp_path / "empty")]) == 1


def test_the_committed_baseline_matches_the_committed_files():
    done = subprocess.run([sys.executable, "-I", str(HERE / "prereg_markers.py")], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-800:]
    got = P.count()
    assert got["key_value_lane/PREREG-key-value-lane.md"]["PLACEHOLDER"] == 3        # the figures of #343 on 2026-12-06
    assert got["text_search_lane/PREREG-text-search-lane.md"] == {"PLACEHOLDER": 13, "UNVERIFIED": 2}
