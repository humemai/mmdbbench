#!/usr/bin/env python3
"""Companion of known_issues_release_edit.py: removes the pointers to known-issues entries that leave the page.
Run from the repository root. Each replacement must match exactly once."""

import sys

EDITS = {
    "bindings/python/docs/guide/core/queries.md": [
        (
            "orders, could fail at commit; on 26.9.1, index such a property with `NOTUNIQUE` instead (see\n[Known Engine Issues](../known-issues.md)).",
            "orders, could fail at commit; on 26.9.1, index such a property with `NOTUNIQUE` instead.",
        ),
        (
            "and on 26.9.1 do not bind `None` to `=`\n(see [Known Engine Issues](../known-issues.md)). Before 26.10.1,",
            "and on 26.9.1 do not bind `None` to `=`. Before 26.10.1,",
        ),
        (
            "on 26.9.1, add `AND p IS NOT NULL` to it (see [Known Engine Issues](../known-issues.md)). Descending",
            "on 26.9.1, add `AND p IS NOT NULL` to it. Descending",
        ),
    ],
    "bindings/python/docs/api/vector.md": [
        (
            "anything more reliably than one already in the graph. One exception, on the\n26.10.1 snapshots between ArcadeDB PR #9132 (2026-10-03) and PR #9252, fixed in\n26.10.1: while `COMPACT INDEX` ran on the index, a vector added since the last graph\nbuild was not found (ArcadeDB #9241, see\n[Known Engine Issues](../guide/known-issues.md)).\n",
            "anything more reliably than one already in the graph.\n",
        ),
    ],
    "bindings/python/docs/api/graph_batch.md": [
        (
            "on the thread, yours included; see [Known Engine Issues](../guide/known-issues.md) for the\ndetails of both. Commit your own writes",
            "on the thread, yours included. Commit your own writes",
        ),
        (
            "on an older engine, write edges with declared properties through `Vertex.new_edge`. See\n    [Known Engine Issues](../guide/known-issues.md).",
            "on an older engine, write edges with declared properties through `Vertex.new_edge`.",
        ),
    ],
}
bad = 0
for path, pairs in EDITS.items():
    s = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if s.count(old) != 1:
            print(f"NO UNIQUE MATCH in {path}: {old[:70]!r} (count {s.count(old)})")
            bad += 1
            continue
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8").write(s)
print("done" if not bad else f"{bad} edit(s) did not apply")
sys.exit(1 if bad else 0)
