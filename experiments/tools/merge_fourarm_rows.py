#!/usr/bin/env python3
"""merge_fourarm_rows.py: the one runs_page_<pin>_2611.jsonl that land_stage.py lands, built from the FOUR places the four-arm rows live.

land_stage.py pulls ONE file from ONE directory of the bench host. The four-arm rows are in two worktrees' own results directories (the symlink to the main
results directory was never made) and the catch-up rows are in two more:
    ~/fourarm-wt/jvm/...  ~/fourarm-wt/native/...  ~/fourarm-catchup-wt/jvm/...  ~/fourarm-catchup-wt/native/...   (each .../<results>/runs_page_<pin>_2611.jsonl)
Rule (per (engine_backend, run_id)): a clean row (no `error`) beats every error row of that (engine_backend, run_id) (the live failed twin and strict rows carry no data,
the catch-up row is the new row at its own pin); several clean rows of one key keep the LAST one in source order (catch-up after live, then by ts_utc); a key with only
error rows keeps its last error row. Row order otherwise follows the first appearance of the key. run_id alone is NOT a key: the JVM and the native chains write the same
run_id for the same cell and are told apart only by engine_backend, and the two arms of the Graph Analytical View (l2 olap: the view built, and BENCH_GAV=0 stamped `gav` false and
`backend_arm` `nogav`) write the SAME run_id for one rep and are told apart only by `gav` (the arm of a row is `gav is False`, as in make_paper_tables). Prints one summary line per source and the totals to stderr.

    merge_fourarm_rows.py --out FILE SOURCE...          SOURCE = local jsonl path
    merge_fourarm_rows.py --pull PIN --out FILE         scp the four files of the bench host first (read-only there), then merge

then land with `BENCH_LAND_PULLED_FILE=FILE python land_stage.py ...` (PUBLISHING.md).

Environment, all optional:
    BENCH_LAND_HOST         the host the files are pulled from (default mini, the same variable land_stage.py reads)
    BENCH_FOURARM_PULL      the four remote directories, separated by colons (default ~/fourarm-wt/jvm:~/fourarm-wt/native:~/fourarm-catchup-wt/jvm:~/fourarm-catchup-wt/native)
    BENCH_FOURARM_RESULTS   the results directory below each of them (default experiments/results, this repository's layout; the four-arm worktrees of 2026-11-14
                            were checkouts of the old repository, where it is benchmarks/experiments/results)
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

PULL = os.environ.get(
    "BENCH_FOURARM_PULL", "~/fourarm-wt/jvm:~/fourarm-wt/native:~/fourarm-catchup-wt/jvm:~/fourarm-catchup-wt/native"
).split(":")
HOST = os.environ.get("BENCH_LAND_HOST", "mini")
RESULTS = os.environ.get("BENCH_FOURARM_RESULTS", "experiments/results")


def pull_targets(pin, rows_name="runs_page_{pin}_2611.jsonl", worktrees=""):
    """[(worktree, remote file)]: the rows file of each worktree. `rows_name` takes {pin} (the post2 rerun writes runs_page_{pin}_2611_post2.jsonl);
    `worktrees` is a colon-separated list that replaces the four four-arm directories (the post2 rerun's are ~/post2-wt/jvm and native)."""
    bases = [b for b in worktrees.split(":") if b] if worktrees else PULL
    return [(b, f"{b}/{RESULTS}/{rows_name.format(pin=pin)}") for b in bases]


def local_name(i, base):
    """Where a pulled copy lands: numbered, so two worktrees of one file name never overwrite each other (humemai/mmdbbench#29)."""
    return f"{i}-{os.path.basename(base)}.jsonl"


def merge(paths, dropped=None):
    """(rows, seen). `dropped` (a list) receives (dropped_row, kept_row, reason) for every row the merge discards: G2 of landing_gates.py refuses a drop whose two rows differ in an identity field."""
    first, best, order, seen = {}, {}, [], {}
    for path in paths:
        n = 0
        for line in open(path, errors="replace"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            n += 1
            # run_id alone is not unique: the JVM and the native chains share it (l2_arcadedb_graph_embedded_oltp_sf1_r1 in both), so keying on
            # it kept 186 of 365 rows in the 2026-11-14 rehearsal; with the build in the key all 365 stay. The two GAV arms of one rep share it as
            # well (l2_arcadedb_graph_embedded_olap_sf1full_r1: view built, then BENCH_GAV=0): the arm is in the key too (humemai/mmdbbench#77),
            # or the later no-GAV row replaces the GAV-on row of every rep (18 rows lost from the round 2 landing).
            rid = (r.get("engine_backend"), r.get("run_id"), r.get("gav") is False)
            if rid not in first:
                first[rid] = len(order)
                order.append(rid)
            clean = not r.get("error")
            cur = best.get(rid)
            if (
                cur is None or clean or not cur[0]
            ):  # a clean row always replaces; an error row replaces only another error row
                if cur is not None and dropped is not None:
                    dropped.append(
                        (
                            cur[1],
                            r,
                            "a row superseded by a later clean row of the same key"
                            if clean
                            else "an error row superseded by a later error row",
                        )
                    )
                best[rid] = (clean, r)
            elif dropped is not None:
                dropped.append((r, cur[1], "an error row dropped: a clean row of the same key exists"))
        seen[path] = n
    rows = [best[rid][1] for rid in order]
    return rows, seen


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pull", metavar="PIN9")
    ap.add_argument(
        "--rows-name",
        default="runs_page_{pin}_2611.jsonl",
        help="the rows file name in each worktree, {pin} filled from --pull",
    )
    ap.add_argument(
        "--worktrees",
        default="",
        help="colon-separated worktrees to pull from, instead of the four four-arm directories",
    )
    ap.add_argument("sources", nargs="*")
    a = ap.parse_args()
    srcs = list(a.sources)
    d = tempfile.mkdtemp(prefix="fourarm-rows-") if a.pull else None
    try:  # the pulled copies are removed whatever happens (a failed scp used to leave /tmp/fourarm-rows-* behind)
        if a.pull:
            for i, (base, remote) in enumerate(pull_targets(a.pull, a.rows_name, a.worktrees)):
                dst = os.path.join(d, local_name(i, base))
                # -S: the host's SFTP server runs on cores 18,19 at nice 19, so a pull takes no core from a timed cell (humemai/mmdbbench#230)
                pinned = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pinned_ssh.sh")
                r = subprocess.run(["scp", "-q", "-S", pinned, f"{HOST}:{remote}", dst])
                if r.returncode != 0:
                    if "catchup" in base:
                        print(f"note: no catch-up file {base} (not started yet?)", file=sys.stderr)
                        continue
                    sys.exit(f"scp of {base} failed")
                srcs.append(dst)
        if not srcs:
            sys.exit("no source")
        pairs = []
        rows, seen = merge(srcs, dropped=pairs)
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import landing_gates as G  # G2 (humemai/mmdbbench#78): every drop is reported and written beside the output; a drop that is not a retry is refused

        bad = G.drop_problems(pairs)
        if bad:
            sys.exit(
                "REFUSING: the merge would drop "
                + str(len(bad))
                + " row(s) that are not a retry of one row:\n  "
                + "\n  ".join(bad[:10])
            )
        sha = G.write_dropped(a.out + ".dropped_rows.jsonl", [G.drop_record(d, k, why) for d, k, why in pairs])
        print(f"dropped rows: {len(pairs)} listed in {a.out}.dropped_rows.jsonl, sha256 {sha}", file=sys.stderr)
        with open(a.out, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        for p, n in seen.items():
            print(f"{n:7d} rows  {p}", file=sys.stderr)
        errs = sum(1 for r in rows if r.get("error"))
        print(f"{len(rows)} rows after the merge ({errs} error rows) -> {a.out}", file=sys.stderr)
        return 0
    finally:
        if d:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
