"""aa_repeat.py THIS_TABLES_JSON PREVIOUS_TABLES_JSON [--run ID] [--previous-run ID] (humemai/mmdbbench#718): exit 3 when a (layer, dataset) group is A/A invalid in this run
and in the previous scheduled run on main (the `aa_invalid` list of tables.json). One invalid group in one run is a chance false alarm (#704); the same group twice in a row
has a chance of 0.25 percent. A missing or unreadable previous file is a notice and exit 0, never a failure."""

import argparse
import json
import os
import sys


def groups(path):
    """The set of invalid (layer, dataset) groups in a tables.json, or None when the file is missing or unreadable."""
    try:
        return {tuple(g) for g in json.load(open(path))["aa_invalid"]}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def repeated(this_path, prev_path):
    """The groups invalid in both files, sorted, or None when there is no previous run to compare with."""
    if not prev_path or not os.path.exists(prev_path):
        return None
    prev, cur = groups(prev_path), groups(this_path)
    if prev is None or cur is None:
        return None
    return sorted(prev & cur)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("this")
    ap.add_argument("previous", nargs="?")
    ap.add_argument("--run", default="this run")
    ap.add_argument("--previous-run", default="the previous run")
    a = ap.parse_args()
    rep = repeated(a.this, a.previous)
    if rep is None:
        print("::notice title=A/A repeat check skipped::no previous scheduled run with a readable tables.json")
        return 0
    for g in rep:
        print(
            f"::error title=A/A invalid twice in a row::{g[0]} {g[1]} is A/A invalid in run {a.previous_run} and in run {a.run}"
        )
    return 3 if rep else 0


if __name__ == "__main__":
    sys.exit(main())
