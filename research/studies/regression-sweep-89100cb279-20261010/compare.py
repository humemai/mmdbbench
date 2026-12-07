#!/usr/bin/env python3
"""compare.py NEW OLD [--exact-times]: normalized diff of a sweep output against the recorded after-output.

Normalizes only what legitimately varies between runs: the run header (engine stamp, lib, image, sha256), version and
build stamps, commit SHAs, JVM warnings, temp-dir ids, ports, wall-clock timestamps, and (unless --exact-times) every number followed by a time or rate unit. Prints SAME or DIFFERS plus a unified diff.
"""
import difflib
import re
import sys

UNIT = r"(?:ms|s|sec|secs|seconds|us|µs|μs|ns|min|M/s|K/s|/s|ops/s|rows/s|docs/s|qps|MB/s|x)"
SUBS = [
    (re.compile(r"^# engine jar stamp:.*$"), None),
    (re.compile(r"^WARNING: .*$"), None),
    (re.compile(r"^OpenJDK 64-Bit Server VM warning:.*$"), None),
    (re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"), "<UUID>"),
    (re.compile(r"\b26\.\d+\.\d+(-SNAPSHOT)?\b"), "<VER>"),
    (re.compile(r"\b(?=[0-9a-f]*[a-f])[0-9a-f]{40}\b"), "<SHA>"),
    (re.compile(r"\b(?=[0-9a-f]*[a-f])[0-9a-f]{10,12}\b"), "<SHA>"),
    (re.compile(r"[Jj]ava \d+(\.\d+)*"), "Java <J>"),
    (re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(\.\d+)?Z?"), "<TS>"),
    (re.compile(r"(run|r|tmp|vb3|rs)-[A-Za-z0-9]{6}\b"), r"\1-<ID>"),
    (re.compile(r'"requestId":"[^"]*"'), '"requestId":"<ID>"'),
    (re.compile(r"localhost:\d{2,5}|127\.0\.0\.1:\d{2,5}"), "<HOST:PORT>"),
    (re.compile(r"(\w_\d+_)\d{12,}"), r"\1<FILEID>"),
    (re.compile(r"(\[[A-Z]|[A-Za-z0-9_$.]+)@[0-9a-f]{5,8}\b"), r"\1@<HASH>"),
]
TIMING = re.compile(r"[-+]?\d[\d,]*(\.\d+)?(e[-+]?\d+)?\s?" + UNIT + r"\b")


def norm(path, timing):
    out = []
    with open(path, errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            drop = False
            for rx, rep in SUBS:
                if rep is None:
                    if rx.match(line):
                        drop = True
                        break
                else:
                    line = rx.sub(rep, line)
            if drop:
                continue
            if timing:
                line = TIMING.sub("<T>", line)
                line = re.sub(r"\s+", " ", line).strip()
            out.append(line)
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    timing = "--exact-times" not in sys.argv
    new, old = args
    a, b = norm(old, timing), norm(new, timing)
    if a == b:
        print("SAME")
        return 0
    print("DIFFERS")
    for d in difflib.unified_diff(a, b, "recorded", "sweep", n=0, lineterm=""):
        print(d)
    return 1


if __name__ == "__main__":
    sys.exit(main())
