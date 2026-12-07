#!/usr/bin/env python3
"""shift_report.py: an entry ADDED by the landing for an arm whose cells the rows files bring is NEW, not a FINDING (the CrateDB landing adds four durability entries).

    uv run --no-project python -I test_shift_report_new_entries.py      (stdlib only; writes under a temp dir)
A removed entry, an added entry of an arm the rows files do not bring, and a changed value outside the landed cells stay FINDING.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def entry(backend, key, scale=None, workload=None, med=1.0):
    return {"backend": backend, "backend_key": key, "build": None, "scale": scale, "workload": workload, "metrics": {"insert p50 ms": {"median": med, "n": 3}}}


def run(old_entries, new_entries):
    d = Path(tempfile.mkdtemp(prefix="shift-test-"))
    for name, es in (("old", old_entries), ("new", new_entries)):
        (d / f"{name}.json").write_text(json.dumps({"tables": [{"id": t, "entries": [e for tt, e in es if tt == t]} for t in ("docs_oltp", "durability")]}))
    (d / "exp.json").write_text(json.dumps({"cells_kept": [{"backend": "cratedb_tpc", "scale": "tpch1", "build": None, "workload": "oltp", "lane": "l1tpc",
                                                              "durability_class": "relaxed", "engine_version": "x", "reps": [1, 2, 3]}]}))
    done = subprocess.run([sys.executable, "-I", str(HERE / "shift_report.py"), "--old", str(d / "old.json"), "--new", str(d / "new.json"), "--expected", str(d / "exp.json"),
                           "--out-md", str(d / "r.md"), "--out-json", str(d / "r.json"), "--out-tsv", str(d / "r.tsv")], capture_output=True, text=True)
    return done.returncode, json.loads((d / "r.json").read_text())["counts"], (d / "r.tsv").read_text()


def test_added_durability_entries_of_a_landed_arm_are_new_not_findings():
    crate = ("docs_oltp", entry("CrateDB", "cratedb_tpc", "tpch1"))
    dur = [("durability", entry("CrateDB", "cratedb_tpc", None, w)) for w in ("doc_insert", "doc_read")]
    rc, counts, tsv = run([crate], [crate] + dur)
    assert rc == 0 and counts == {"NEW": 2}, (rc, counts)
    assert tsv.count("\nNEW\tdurability\t") == 2


def test_other_added_removed_and_unlanded_entries_stay_findings():
    crate = ("docs_oltp", entry("CrateDB", "cratedb_tpc", "tpch1"))
    other = ("durability", entry("MongoDB", "mongodb", None, "doc_insert"))
    assert run([crate], [crate, other])[0] == 1                      # an added entry of an arm the rows files do not bring
    assert run([crate, other], [crate])[0] == 1                      # a removed entry
    assert run([crate, other], [crate, ("durability", entry("MongoDB", "mongodb", None, "doc_insert", med=2.0))])[0] == 1   # a moved value outside the landed cells


if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
