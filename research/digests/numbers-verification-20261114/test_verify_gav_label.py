#!/usr/bin/env python3
"""verify_numbers.is_gav_label: the label of the view-built arm names GAV before the build ("ArcadeDB (embedded, GAV, native build)"); the endswith test read it as the other arm
(round 2 GAV landing rehearsal: DIFF page=96.16 recomputed=676.16 on 'average friend age p50 ms'). Run: uv run --no-project python -I test_verify_gav_label.py"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("vn", Path(__file__).with_name("verify_numbers.py"))
vn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vn)


def test_the_gav_label_with_and_without_a_build():
    for yes in ("ArcadeDB (embedded, GAV)", "ArcadeDB (embedded, GAV, native build)", "ArcadeDB (server, GAV, JVM build)", "ArcadeDB (GAV)"):
        assert vn.is_gav_label(yes), yes
    for no in ("ArcadeDB (embedded)", "ArcadeDB (embedded, native build)", "ArcadeDB (server, JVM build)", "Neo4j", "ArcadeDB (embedded, GAVx)"):
        assert not vn.is_gav_label(no), no


if __name__ == "__main__":
    test_the_gav_label_with_and_without_a_build()
    print("ok")
