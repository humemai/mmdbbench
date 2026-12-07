#!/usr/bin/env python3
"""embed.py README.md: paste generated tables into the README between <!--GEN:spec--> and <!--/GEN-->, by script, so that no result number is typed by hand.

spec = FILE  (the whole file)  or  FILE~REGEX  (only the lines that match the regex). Paths are relative to the README's folder. Idempotent: running it twice changes nothing.
  embed.py README.md          rewrite the README in place (a FILE.new is written and moved over it)
  embed.py README.md --check  exit 1 when a marker is stale or a file is missing
  embed.py --selftest
"""
import os
import re
import sys

MARK = re.compile(r"<!--GEN:([^>]+?)-->\n(.*?)<!--/GEN-->", re.S)


def render(base, spec):
    path, _, rx = spec.partition("~")
    text = open(os.path.join(base, path)).read().rstrip("\n")
    if rx:
        keep = [ln for ln in text.splitlines() if re.search(rx, ln)]
        if not keep:
            raise SystemExit(f"{spec}: no line matches")
        text = "\n".join(keep)
    return text


def embed(src, base):
    count = [0]

    def sub(m):
        count[0] += 1
        return f"<!--GEN:{m.group(1)}-->\n{render(base, m.group(1))}\n<!--/GEN-->"
    return MARK.sub(sub, src), count[0]


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        open(os.path.join(td, "a.md"), "w").write("| x | 1 |\n| y | 2 |\n")
        src = "head\n<!--GEN:a.md~^\\| y-->\nold\n<!--/GEN-->\ntail\n<!--GEN:a.md-->\n<!--/GEN-->\n"
        out, n = embed(src, td)
        assert n == 2 and "| y | 2 |" in out and "old" not in out and out.count("| x | 1 |") == 1
        assert embed(out, td) == (out, 2)                                    # idempotent
        try:
            embed("<!--GEN:a.md~^nomatch-->\n<!--/GEN-->", td)
            raise AssertionError("an empty match was accepted")
        except SystemExit:
            pass
    print("embed selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if not argv:
        print(__doc__)
        return 2
    path = argv[0]
    src = open(path).read()
    out, n = embed(src, os.path.dirname(os.path.abspath(path)))
    if n == 0:
        print("no GEN marker found")
        return 1
    if "--check" in argv:
        print("README current" if out == src else "README stale")
        return 0 if out == src else 1
    with open(path + ".new", "w") as fh:
        fh.write(out)
    os.replace(path + ".new", path)
    print(f"{n} generated block(s) embedded")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
