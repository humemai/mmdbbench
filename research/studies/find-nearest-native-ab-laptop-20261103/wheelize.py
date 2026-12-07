#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished.
wheelize.py < src-file > wheel-file: the transform native/wheel/build_wheel.py (main 7e64c5e5de, lines ~195-235) applies to every src/arcadedb/*.py
when it builds the native wheel: `import jpype` lines become `from arcadedb import _jpype_stub as ...`, and the install hint 'arcadedb-jvm[' becomes 'arcadedb['.
The native wheel has no jpype, so a PR file overlaid on the wheel's tree must get the same transform (a raw PR vector.py has `import jpype` and cannot be imported there).
pin_wheels.sh proves the transform: wheelize(main's file at the PINS repo commit) must equal the wheel's own copy, for all three overlaid files. Stdlib only; run as `python3 -I`."""
import re
import sys

JP = re.compile(
    r"^(\s*)(?:import jpype(?:\.imports)?|import jpype as _jpype|import jpype\.types as jtypes|from jpype import JException)\s*$",
    re.M,
)


def sub(m):
    line = m.group(0).strip()
    ind = m.group(1)
    if line == "import jpype.imports":
        return f"{ind}pass  # jpype.imports: no JVM in this wheel"
    tail = {"import jpype as _jpype": "_jpype", "import jpype.types as jtypes": "jtypes"}.get(line, "jpype")
    if line == "from jpype import JException":
        return f"{ind}from arcadedb._jpype_stub import JException"
    return f"{ind}from arcadedb import _jpype_stub as {tail}"


def main():
    t = sys.stdin.buffer.read().decode("utf-8")
    t = t.replace("'arcadedb-jvm[", "'arcadedb[")
    t = JP.sub(sub, t)
    if re.search(r"^\s*(import|from)\s+jpype", t, re.M):
        sys.exit("wheelize.py: jpype imports left in the input")
    sys.stdout.buffer.write(t.encode("utf-8"))


main()
