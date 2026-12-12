"""The source line under a table names the files its rows come from, and links only files the repository holds (humemai/mmdbbench#124).

Two faults the next full export would have put on the page. The sparse table's warm columns come from the second-pass overlay (`sparse_mp_<pin>`), which
`_restructure_tables` attaches to the table and the source loop then dropped, so the page named the frozen rows alone. The E4 table named its overlay
directory with the real pin, which the site links, and that directory is not in the repository.

The site prints a path that holds `<` as text and links every other one. Run under the suite, from this directory (numpy and pandas are needed).
"""

import subprocess
from pathlib import Path

from test_sparse_large_overlay_by_release import _landing, _page

ROOT = Path(__file__).resolve().parent.parent
OTHER_REPO = "benchmarks/python-bindings/"  # export_web._source_url links these in the retired repository


def test_every_linked_source_is_a_file_the_repository_holds():
    with _landing() as (X, _results):
        paths = {p for rel in X.SOURCES.values() for p in ([rel] if isinstance(rel, str) else rel)} | {
            X._SERVED_CLIENT_SOURCE
        }
    linked = sorted(p for p in paths if "<" not in p and not p.startswith(OTHER_REPO))
    assert linked
    tracked = subprocess.run(
        ["git", "ls-files", "--", *linked], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.split()
    assert sorted(tracked) == linked


def test_the_e4_overlay_is_named_and_not_linked():
    with _landing() as (X, _results):
        assert X._source_paths({"id": "e4", "entries": []}) == ["experiments/results/e4decomp_<pin>"]


def test_the_sparse_table_names_the_second_pass_its_warm_columns_come_from():
    with _landing() as (X, _results):
        table = _page(X)["tables"][0]
        assert "warm p50 ms" in table["columns"]
        # the served ArcadeDB arm of the table adds the benchmark's own HTTP client after them
        assert X._source_paths(table) == [
            f"experiments/results/{X.FROZEN_NAME}",
            "experiments/results/sparse_mp_<pin>",
            X._SERVED_CLIENT_SOURCE,
        ]


def test_a_sparse_table_with_no_second_pass_names_no_overlay():
    with _landing(old_dir=False, new_dir=False) as (X, _results):
        table = _page(X)["tables"][0]
        assert "warm p50 ms" not in table["columns"]
        assert X._source_paths(table) == [f"experiments/results/{X.FROZEN_NAME}", X._SERVED_CLIENT_SOURCE]
