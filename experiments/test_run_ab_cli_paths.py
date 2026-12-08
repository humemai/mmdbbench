"""Every lane's run_ab.sh names a CLI file that exists.

The table lane's script kept pointing at cli.py after the file became
table_cli.py, and the first par-small check on the mini failed on it.
"""

import re
from pathlib import Path

EXPERIMENTS = Path(__file__).resolve().parent
DEFAULT = re.compile(r"^CLI=\$\{[A-Z_]+:-\$HERE/([A-Za-z0-9_./-]+\.py)\}", re.M)


def test_every_run_ab_cli_default_exists():
    scripts = sorted(EXPERIMENTS.glob("*/run_ab.sh"))
    checked = 0
    for script in scripts:
        for name in DEFAULT.findall(script.read_text()):
            assert (script.parent / name).is_file(), f"{script.relative_to(EXPERIMENTS)} names {name}, which does not exist"
            checked += 1
    # the lanes with a CLI: table, document, graph, cross model, key-value, lifecycle, text search, time series
    assert checked >= 8, f"only {checked} CLI defaults found: the pattern no longer matches the scripts"
