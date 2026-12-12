"""A lane script writes its row even when `--out` is a bare file name (#233).

Run with `python -m pytest test_out_path_without_directory.py -q` from this directory.

`os.path.dirname("row.json")` is the empty string, and `os.makedirs("")` raises, so a cell run by hand with `--out row.json` finished and then lost its row. The
fix is `os.path.dirname(path) or "."`. This test reads every experiment script and fails on a `makedirs(os.path.dirname(...))` call that lacks the fallback.
"""

import ast
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _unsafe_calls(path):
    tree = ast.parse(path.read_text(), filename=str(path))
    found = []
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "makedirs"
            and node.args
        ):
            continue
        arg = node.args[0]
        if isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute) and arg.func.attr == "dirname":
            found.append(node.lineno)
    return found


def test_makedirs_of_a_dirname_has_a_current_directory_fallback():
    bad = {p.name: _unsafe_calls(p) for p in sorted(HERE.glob("*.py")) if p.name != Path(__file__).name}
    bad = {name: lines for name, lines in bad.items() if lines}
    assert not bad, f'os.makedirs(os.path.dirname(x)) without `or "."`: {bad}'
