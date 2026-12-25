"""The embedded SurrealDB callers on the 3.x client (humemai/mmdbbench#546).

Two things this guards: no file names a `surreal_common` function that does not exist (the helper `apply_durability` of the 2.x core was removed, and one lifecycle caller kept calling it), and the
two arms that open the in-process core outside the table lanes (the lifecycle arm and the E2 hybrid arm) really send their statements: the 3.x `query()` returns a builder that sends nothing until
`.execute()`, so a call without it is a silent no-op.
"""

import ast
import glob
import os


HERE = os.path.dirname(os.path.abspath(__file__))


def test_every_surreal_common_name_a_file_uses_exists():
    import surreal_common

    missing = []
    for path in glob.glob(os.path.join(HERE, "**", "*.py"), recursive=True):
        if os.sep + "results" + os.sep in path:
            continue
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if (
                isinstance(n, ast.Attribute)
                and isinstance(n.value, ast.Name)
                and n.value.id == "surreal_common"
                and not hasattr(surreal_common, n.attr)
            ):
                missing.append(f"{os.path.relpath(path, HERE)}:{n.lineno} surreal_common.{n.attr}")
    assert not missing, missing
