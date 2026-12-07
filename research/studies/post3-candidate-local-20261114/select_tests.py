"""select_tests.py REPO BACKEND NAME...

Print, one per line, the test file names (basenames) among NAME... that BACKEND ("jvm" or "native") collects, and say on stderr which were
dropped and why. A file named on the pytest command line is collected even when tests/conftest.py puts it in collect_ignore, so the
changed-files stage must filter by hand, with the same tables the conftest and native/wheel/parity_wheel.py read:
  jvm:    every collect_ignore.append("...") that sits under `if BACKEND != "native":` (or at module level)
  native: the keys of NATIVE_NOT_APPLICABLE
Both also drop test_docs_examples.py when docs/index.md is absent (conftest does the same). Run with:
  uv run --no-project --python 3.12 python -I select_tests.py <checkout> jvm test_a.py test_b.py
"""

import ast
import os
import sys


def ignored_on_jvm(tree):
    out = set()

    def appends(nodes):
        for n in nodes:
            for c in ast.walk(n):
                if (
                    isinstance(c, ast.Call)
                    and isinstance(c.func, ast.Attribute)
                    and c.func.attr == "append"
                    and isinstance(c.func.value, ast.Name)
                    and c.func.value.id == "collect_ignore"
                    and c.args
                    and isinstance(c.args[0], ast.Constant)
                    and isinstance(c.args[0].value, str)
                ):
                    out.add(c.args[0].value)

    for node in tree.body:
        if isinstance(node, ast.If):
            cond = ast.unparse(node.test).replace("'", '"')
            if cond == 'BACKEND != "native"':
                appends(node.body)
        elif isinstance(node, ast.Expr):
            appends([node])
    return out


def not_applicable_on_native(tree):
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and getattr(node.targets[0], "id", "") == "NATIVE_NOT_APPLICABLE"
        ):
            return set(ast.literal_eval(node.value))
    raise SystemExit("NATIVE_NOT_APPLICABLE not found in tests/conftest.py")


def main(argv):
    repo, backend, *names = argv
    if backend not in ("jvm", "native"):
        raise SystemExit("BACKEND is jvm or native")
    path = os.path.join(repo, "tests", "conftest.py")
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    tree = ast.parse(src)
    drop = ignored_on_jvm(tree) if backend == "jvm" else not_applicable_on_native(tree)
    if not os.path.isfile(os.path.join(repo, "docs", "index.md")):
        drop = drop | {"test_docs_examples.py"}
    kept = []
    for n in names:
        if not os.path.isfile(os.path.join(repo, "tests", n)):
            raise SystemExit(f"tests/{n} does not exist in {repo}")
        if n in drop:
            print(f"dropped for {backend}: {n}", file=sys.stderr)
        else:
            kept.append(n)
    print("\n".join(kept))


if __name__ == "__main__":
    main(sys.argv[1:])
