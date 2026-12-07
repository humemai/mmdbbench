"""core3_sigcheck.py: the signature-table checks of the post4 core3 merge rehearsal (read only).

usage: uv run --no-project python -I core3_sigcheck.py <merge worktree> <base ref> <main ref> <H ref>   (refs of the clone, e.g. 26.11.1.post3 origin/main origin/post4/integration-v5-core3)

1. the rule of tests/test_native_lib_signature_names.py (d53301f): every name of the sigs table is assigned in _load
   (the planted fault is run too, so an empty pass cannot happen)
2. every entry of main's table and of H's table is in the merge result, and its signature equals the side that changed it
   relative to the tag (aliases I and N compared as the same C int)
"""

import ast
import subprocess
import sys


def load_node(source):
    tree = ast.parse(source)
    return next(
        n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_load"
    )


def undefined(source):
    load = load_node(source)
    defined, used = set(), set()
    for node in ast.walk(load):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                for name in ast.walk(target):
                    if isinstance(name, ast.Name):
                        defined.add(name.id)
            if any(isinstance(t, ast.Name) and t.id == "sigs" for t in node.targets):
                for value in node.value.values:
                    for name in ast.walk(value):
                        if isinstance(name, ast.Name):
                            used.add(name.id)
    assert used, "no sigs table"
    return sorted(used - defined)


def table(source, alias_int):
    load = load_node(source)
    for node in ast.walk(load):
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "sigs" for t in node.targets)
        ):
            out = {}
            for k, v in zip(node.value.keys, node.value.values):
                toks = [
                    "N" if (isinstance(e, ast.Name) and e.id == alias_int) else ast.unparse(e)
                    for e in v.elts
                ]
                out[k.value] = toks
            return out
    raise SystemExit("no table")


def main():
    wt, base_r, main_r, h_r = sys.argv[1:5]
    res_src = open(f"{wt}/src/arcadedb/_native/lib.py", encoding="utf-8").read()

    def show(ref):
        return subprocess.run(
            ["git", "-C", wt, "show", f"{ref}:src/arcadedb/_native/lib.py"],
            check=True, capture_output=True, text=True,
        ).stdout

    base_src, main_src, h_src = show(base_r), show(main_r), show(h_r)
    broken = 'def _load():\n    P, L, I, S = 1, 2, 3, 4\n    sigs = {"a": [P, L, N]}\n'
    assert undefined(broken) == ["N"], "the planted fault is not found"
    bad = undefined(res_src)
    print(f"undefined names in the table of the merge result: {bad or 'none'}")
    print(f"  (main: {undefined(main_src) or 'none'}, H: {undefined(h_src) or 'none'})")
    base, mn, hh = table(base_src, "I"), table(main_src, "N"), table(h_src, "I")
    res = table(res_src, "N" if "P, L, N, S" in res_src else "I")
    print(f"entries: tag {len(base)}, main {len(mn)}, H {len(hh)}, merge result {len(res)}")
    missing = sorted((set(mn) | set(hh)) - set(res))
    extra = sorted(set(res) - (set(mn) | set(hh)))
    print(f"entries of main or H missing from the result: {missing or 'none'}")
    print(f"entries in the result that neither side has: {extra or 'none'}")
    only_main = sorted(set(mn) - set(base))
    only_h = sorted(set(hh) - set(base))
    print(f"added on main since the tag: {only_main}")
    print(f"added on the release line since the tag: {only_h}")
    wrong = []
    for k in sorted(res):
        want = None
        b, m, h = base.get(k), mn.get(k), hh.get(k)
        if h is not None and h != b and (m is None or m == b or m == h):
            want = h
        elif m is not None:
            want = m
        elif h is not None:
            want = h
        if want != res[k]:
            wrong.append((k, res[k], want))
    print(f"entries whose signature differs from the side that changed it: {wrong or 'none'}")
    ok = not bad and not missing and not extra and not wrong
    print("RESULT:", "OK" if ok else "FAIL")
    sys.exit(0 if ok else 1)


main()
