#!/usr/bin/env python3
"""Land a finished queue stage on the page: pull, filter, merge, gate, publish.

Landing by hand goes wrong in two ways: a partial in-progress lane merged into
the freeze, and a raw directory committed so every queued script aborts at its
pull. One script, one order, refuses by default.

    python land_stage.py --exclude-backends surrealdb_tpc,surrealdb_graph \\
        --message "Neo4j vector index joins the dense table (qDK)" [--apply --branch NAME]

Steps, in order:
  1. pull results/runs_page_<pin>_2611.jsonl from the bench host (and, with
     --overlay ARM, the dense multipass files mp_<ARM>_b*.json at both sizes);
  2. REFUSE the pulled file unless every row is stamped 2026-11 and sits at the
     pin (screen_pulled_rows), before anything is merged; then drop rows of the
     backends still running (--exclude-backends), so a stage in progress never
     reaches the freeze; also any row newer than
     --exclude-since for those backends only; and the rows a repair stage
     replaced (--drop-unless BACKEND:LANE:WORKLOAD:FIELD=VALUE drops that
     cell's rows whose FIELD is not the repair's stamp);
  3. merge (merge_campaign.py --from-file --apply);
  4. publish through refresh_web_page.py (page-only, no site build here): the
     gates, then page_build.py builds the run's page.json, page_model_check.py
     checks it and it is copied to the site as src/data/dbbench/<run>.json;
     stop unless every gate passed;
  5. show which page tables changed and how many rows each gained;
  6. build the site, commit the site and the bindings repo (frozen CSV,
     payload, generated tables, the run's page.json, PAGE-SPEC inventory) on a NEW branch named by
     --branch, and push that branch of both (never `main`). Rows land through a
     pull request per repo, merged on green.

The landing goes into one run (--run, default the newest folder of experiments/runs; the
26.12.1 rows land into run 26.12).

Without --apply the script stops after step 5 and reverts the site's page file,
so the merge and the diff can be read first. --apply without --branch is
refused before anything is pulled. Raw directories (results/runs.jsonl,
dense_mp5_*, sparse_mp_*) are never added to git: they are the bench host's
own output and a tracked copy breaks its pull.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
# BENCH_LAND_SITE moves the site checkout, the way BENCH_LAND_HOST moves the bench host: a rehearsal on a scratch clone must not
# write the real checkout's payload. Step 4 hands the same path to refresh_web_page (--site), so the two cannot disagree.
SITE = Path(os.environ.get("BENCH_LAND_SITE") or REPO.parent / "humem.ai")
sys.path.insert(0, str(HERE))
from make_2611_stages import ROWS_SUFFIX  # noqa: E402  (the stage generator names what a stage writes; one place)
from publish_instrument import PUBLISH_INSTRUMENT, instrument_of, refuse_other_instruments  # noqa: E402
import arm_identity  # noqa: E402  (build_of: which build an ArcadeDB row ran on)
import pin_freshness  # noqa: E402  (landing_check: a pin behind the latest compatible release, with no exception line, refuses)
import overlay_merge  # noqa: E402  (pick: the file a table reads for a plain overlay name)
import size_classes  # noqa: E402  (row_size_class: the one classifier of small, large and extra)
import page_build  # noqa: E402  (the runs folder and the page model of a run)
import refresh_web_page  # noqa: E402  (site_page: where a run's page model lives in the site)


def host_name(stem, pin, ext=""):
    """The name a stage writes on the bench host: `<stem>_<pin><suffix><ext>`. Locally the overlays keep `<stem>_<pin>`."""
    return f"{stem}_{pin}{ROWS_SUFFIX}{ext}"


# The checkout's own tracked results tree: a landing merges into it and commits from it, so it never runs under
# BENCH_RESULTS_DIR (which exists for tests).
RESULTS = HERE / "results"
PAYLOAD = RESULTS / "web_benchmarks.json"
# Time windows whose rows are never landed (#557): a known-bad condition on the bench host, such as turbo on during a stage.
EXCLUDED_WINDOWS = HERE / "excluded_windows.json"
# The run this landing publishes into, and the site's copy of its page model (src/data/dbbench/<run>.json). The landing commits that
# one generated file on the site (a dry run restores it). The payload the tables read is its "dataset" (see `_dataset`).
RUN = page_build.latest_run()
SITE_PAYLOAD = SITE / refresh_web_page.site_page(RUN)
SITE_FILES = [refresh_web_page.site_page(RUN)]


def _use_run(name):
    """Point the landing at run `name`: the site's page file, the commit list and the run folder `tracked_artifacts` names."""
    global RUN, SITE_PAYLOAD, SITE_FILES
    RUN = name
    SITE_PAYLOAD = SITE / refresh_web_page.site_page(RUN)
    SITE_FILES = [refresh_web_page.site_page(RUN)]


def _dataset(page_path):
    """The payload a site page model carries (its "dataset"), read from the file at `page_path`. ValueError when the file is no page model."""
    page = json.loads(Path(page_path).read_text(encoding="utf-8"))
    if not isinstance(page, dict) or "dataset" not in page:
        raise ValueError(f'{page_path} is not a page model (no "dataset")')
    return page["dataset"]


HOST = os.environ.get("BENCH_LAND_HOST", "mini")
# The results directory, on HOST, of the checkout the benchmark host runs its stages from: a checkout of this repository (the
# stage generators write BENCH_STAGE_REPO, default $HOME/repos/humemai/mmdbbench, and the rows go to its experiments/results).
# A stage generated before the host switched wrote into the old repository's results directory; landing one of those takes
# BENCH_LAND_REMOTE naming that directory.
REMOTE = os.environ.get("BENCH_LAND_REMOTE", "~/repos/humemai/mmdbbench/experiments/results")
# BENCH_LAND_PY names the interpreter every step runs under, for a rehearsal in a worktree that has no .venv (the default
# is the repository's own).
DEFAULT_PY = str(REPO / ".venv" / "bin" / "python")
PY = os.environ.get("BENCH_LAND_PY") or DEFAULT_PY
SCRATCH = Path(os.environ.get("BENCH_LAND_SCRATCH", "/tmp/claude-1000/land_stage"))
PROTECTED_BRANCHES = ("main", "master")
# Every scp this script runs reads the bench host, which may be timing a cell: the ssh program below starts the host's SFTP server on cores
# 18,19 at nice 19 (humemai/mmdbbench#230). `sh` adds it, so a new pull cannot forget it. What is copied, and where it lands, is scp's own.
PINNED_SSH = str(Path(__file__).resolve().parent / "tools" / "pinned_ssh.sh")


def sh(cmd, cwd=None, check=True, capture=False, env=None, quiet=False):
    """Run a command, echoing it so the transcript shows what was done. An `scp` is run through PINNED_SSH.

    `quiet` suppresses the echo for probes whose answer is the point and whose
    command is noise -- asking git whether each of three paths is tracked is
    three lines that say nothing a reader of the log wants.
    """
    if cmd[0] == "scp":
        cmd = ["scp", "-S", PINNED_SSH, *cmd[1:]]
    if not quiet:
        print("  $ " + " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run(cmd, cwd=cwd, check=check, text=True, capture_output=capture or quiet, env=env)


# THE PULLED FILE IS SCREENED BEFORE IT IS MERGED (2026-10-25, found preparing the first 2026-11 landing). The instrument gates
# all sit DOWNSTREAM of the merge: the freeze refuses a row of another instrument, but by then merge_campaign has appended the
# whole pulled file to results/runs.jsonl, and "the merge stands" is the message a refused landing prints. A retired 2026-10
# file, or one that mixes instruments, would therefore leave its rows in the store and block every later landing at the freeze
# until someone edited the store by hand. The host file is named by instrument AND pin (runs_page_<pin>_2611.jsonl), so a
# stray stamp or a stray commit in it means a stage wrote to the wrong file: that is a refusal, not a row to drop.
def screen_pulled_rows(rows, pin, where):
    """SystemExit unless every pulled row is stamped PUBLISH_INSTRUMENT and, when it names an engine commit, names the pin's.

    The commit test is the exporter's (prefix either way: one side may be truncated). A row with no commit is left alone:
    overlay and host-side rows carry none, and the freeze's own pin gates read them by directory name."""
    refuse_other_instruments(rows, where)
    pin = (pin or "").strip().lower()
    wrong: dict = {}
    for r in rows:
        c = str(r.get("engine_commit") or "").strip().lower()
        if c and pin and not (c.startswith(pin) or pin.startswith(c)):
            wrong[c] = wrong.get(c, 0) + 1
    if wrong:
        found = ", ".join(f"{k}: {v}" for k, v in sorted(wrong.items()))
        raise SystemExit(
            f"REFUSING: {where} holds rows of another engine commit ({found}), not the pin {pin}. A stage wrote "
            f"another build's rows into this pin's file; nothing was merged."
        )


# THE PYTHON-COST TABLE'S FILE (CAMPAIGN section 7 row 29). The stage is host-side, not runner
# cells: it writes $HOME/pycost/mini_results_<pin>.csv OUTSIDE the tree (a file the laptop later commits must not sit
# untracked on the bench host, BUGS F19), and the landing is what puts it where export_web reads it, named by the pin
# (`mini_results_<pin>.csv` beside the tracked file, which wins when it exists) and committed with the rest. Without this
# step a landing published the table from a stale file, with every gate green.
PYCOST_DIR = REPO / "benchmarks" / "python-bindings" / "jpype_overhead" / "results"
PYCOST_REMOTE = "~/pycost"


def pull_pycost(pin, lanes, host=None, run=None):
    """Pull the pin's Python-cost file from the bench host. The Path when it landed here (non-empty, with RESULT
    lines), None when the host has none yet or this landing is scoped away from it. `lanes` is the --only-lanes set."""
    if lanes and "pycost" not in lanes:
        return None
    run = run or sh
    dest = PYCOST_DIR / f"mini_results_{pin}.csv"
    run(["scp", "-q", f"{host or HOST}:{PYCOST_REMOTE}/mini_results_{pin}.csv", str(dest)], check=False)
    if not dest.exists() or not dest.read_text(encoding="utf-8", errors="replace").strip():
        if dest.exists():
            dest.unlink()
        print(
            f"  pycost: no mini_results_{pin}.csv on {host or HOST} yet (the pycost stage has not run at this pin); the table keeps reading the tracked file"
        )
        return None
    n = sum(1 for ln in dest.read_text(encoding="utf-8", errors="replace").splitlines() if ",RESULT," in ln)
    print(f"  pycost: mini_results_{pin}.csv, {n} RESULT line(s)")
    return dest


def _warn_rows_predate_lane_changes(lanes, pin):
    """Say when a lane's rows were measured before its own script changed.

    THE GATES CANNOT SEE THIS. An l4 landing passed all six with
    DuckDB rows measured three days before the commit that gave DuckDB the
    `(host, ts)` index every other arm on that lane has (BUGS F98). The rows
    and their index declaration agreed with each other; what changed
    afterwards was the DECISION, and nothing in the payload records that a
    decision has a date. Publishing would have handicapped a comparator by an
    omission we had already fixed -- flattering our own engine, which is the
    direction that costs the most credibility.

    A WARNING AND NOT A REFUSAL, because materiality needs judgment that this
    cannot do. Adding a field to a row is harmless; changing which index an
    arm builds is not, and both look identical from here. What it can do is
    make sure nobody has to notice on their own: it lists the commits, newest
    last, and leaves the call to the person reading.
    """
    if not lanes:
        return
    sys.path.insert(0, str(HERE))
    try:
        import runner as _R
    except Exception:  # noqa: BLE001
        return
    rows_path = RESULTS / "runs.jsonl"
    if not rows_path.exists():
        return
    newest = {}
    with rows_path.open() as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if str(r.get("instrument") or "") != PUBLISH_INSTRUMENT:
                continue
            if pin and not str(r.get("engine_commit") or "").startswith(pin):
                continue
            lane = r.get("lane")
            if lane in lanes:
                newest[lane] = max(newest.get(lane, ""), str(r.get("ts_utc") or ""))
    for lane in sorted(newest):
        spec = _R.LANES.get(lane)
        if not spec:
            continue
        out = sh(
            ["git", "log", f"--since={newest[lane]}", "--format=%h %cI %s", "--", f"experiments/{spec[0]}"],
            cwd=REPO,
            check=False,
            capture=True,
            quiet=True,
        ).stdout.strip()
        commits = [ln for ln in out.splitlines() if ln.strip()]
        if not commits:
            continue
        print(
            f"\n  NOTE {lane}: its newest row is {newest[lane][:16]} and "
            f"{spec[0]} has changed {len(commits)} time(s) since. These rows "
            f"were measured under an earlier version of their own lane:"
        )
        for c in reversed(commits):
            print(f"       {c[:110]}")
        print(
            "       Additive fields are harmless; a changed DECISION is not (BUGS F98 shipped past all six gates this way)."
        )


def _published_lanes(payload_path, pin=None, scope=()):
    """The lanes whose tables are already on the page being republished.

    Derived from the payload's own table ids through export_web's table->lane
    map, so it cannot drift from what the exporter builds. Tables with no lane
    in that map are derived or artifact-backed -- `durability` and
    `multimodel` are summaries over the others, `e4` and `pycost` read pinned
    artifacts -- and contribute no lane, which is right: they are rebuilt from
    whatever lanes are in scope rather than pinning a lane themselves.

    `scope` is the landing's own --only-lanes set. The exporter reads BENCH_ONLY_LANES at import and refuses at module scope when
    `e4decomp_<pin>/` is absent and the scope is empty or names e4, so the import must see the scope. Until humemai/mmdbbench#147 it did
    not: the scope reaches the gates in the subprocess `env` dict, this process had none, and the FIRST scoped landing at a new pin (no
    e4decomp directory yet, nothing pulled yet) ended here with `e4decomp_<pin> missing` and rc 1, before any pull, although a landing
    scoped away from e4 needs no such directory. The exporter's refusal is a SystemExit, which `except Exception` does not catch, so it
    also left as that one line with no word about which step had asked. Both are handled below.
    """
    try:
        payload = _dataset(payload_path)
    except (OSError, ValueError):
        return set()
    # export_web REFUSES TO IMPORT without a pin -- it resolves the dense
    # overlay's artifact path at module scope -- and this process does not set
    # one, because the pin travels to the gates in the subprocess `env` dict.
    # Lend it the landing's own pin for the duration of the import, and put
    # the environment back: a helper must not leave a variable behind that
    # something later reads as configuration.
    sys.path.insert(0, str(HERE))
    _had = os.environ.get("BENCH_ENGINE_COMMIT")
    if pin and not _had:
        os.environ["BENCH_ENGINE_COMMIT"] = pin
    # The scope is lent the same way, and put back the same way. The landing's own scope wins over a value already in the
    # environment: the gates of step 4 get the landing's scope too (the `env` dict of main()).
    _scope = ",".join(sorted(scope)) if scope else ""
    _had_scope = os.environ.get("BENCH_ONLY_LANES")
    if _scope:
        os.environ["BENCH_ONLY_LANES"] = _scope
    try:
        from export_web import _TABLE_LANE
    except SystemExit as exc:
        # A refusal of the exporter's own (a missing artifact directory, an unset pin) is not "export_web did not import": say that it
        # refused, with the scope and the pin it saw and its own words, so the cause is in the output and not guessed from a bare line.
        raise SystemExit(
            f"REFUSING: cannot read which lanes {payload_path} already carries: export_web refused to import "
            f"(scope [{_scope or 'none: the whole store'}], pin {pin or 'none'}): {exc}. Nothing was pulled or merged."
            + (
                f" The e4 lane has run when the host holds {REMOTE}/e4decomp_{pin}/: copy that directory into "
                f"experiments/results/e4decomp_{pin}/ first. This read comes before the pull of the landing, so the pull cannot fill it for a first landing of the pin."
                if "e4decomp_" in str(exc) and pin
                else ""
            )
        ) from exc
    except Exception as exc:  # noqa: BLE001
        # AN EMPTY ANSWER HERE IS NOT HARMLESS. It used to return set() "so a
        # landing does not die on this helper", and a landing then scoped the
        # page to its own lane, rebuilt it without every lane already
        # published, and was refused two steps later for tables that "would
        # disappear" -- after merging, and with the cause (here: export_web
        # imports numpy, and the interpreter had none) nowhere in the output.
        # There is no safe way to land without this answer.
        raise SystemExit(
            f"REFUSING: cannot read which lanes {payload_path} already carries: "
            f"export_web did not import ({type(exc).__name__}: {exc}). Run land_stage.py "
            f"with the repository's environment ({PY})."
        ) from exc
    finally:
        if pin and not _had:
            os.environ.pop("BENCH_ENGINE_COMMIT", None)
        if _scope:
            if _had_scope is None:
                os.environ.pop("BENCH_ONLY_LANES", None)
            else:
                os.environ["BENCH_ONLY_LANES"] = _had_scope
    out = set()
    for t in payload.get("tables") or []:
        got = _TABLE_LANE.get(t.get("id"))
        if got:
            out.add(got[0])
    return out


def _read_jsonl(path):
    """The rows of a jsonl file that parse, as a list; [] when the file is absent. A line that does not parse is skipped, as the freeze does."""
    path = Path(path)
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict):
                rows.append(r)
    return rows


def _at_pin(row, pin):
    """True when the row names the pin's engine commit (prefix either way, the test of screen_pulled_rows). A row with no commit is not at the pin."""
    c = str(row.get("engine_commit") or "").strip().lower()
    pin = (pin or "").strip().lower()
    return bool(c and pin and (c.startswith(pin) or pin.startswith(c)))


def unlisted_comparator_commits(store_rows, landing_rows, pin, scope=None, comparator_pins=()):
    """{commit: [cell, ...]} for the FAILED rows of comparators (not ArcadeDB) that `export_web._censored_cells` would drop, sorted (humemai/mmdbbench#157).

    The exporter keeps a row of the run log only at the pin of its size class (`size_classes.row_at_pin`, the same test: the landing's pin, the large pin
    for a large size) or at one of `comparator_pins` (BENCH_COMPARATOR_PIN). A failed cell (a row with an `error`) read at none of those loses its `envelope` or
    `censored` entry, and its declared outcome with it. Rows read: the store and the rows about to merge, of the instrument that publishes, in `scope` (empty
    or None: every lane). A row with no engine commit is listed as `(none)`."""
    scope = set(scope or ())
    found = {}
    for r in list(store_rows) + list(landing_rows):
        if instrument_of(r) != PUBLISH_INSTRUMENT or arm_identity.is_arcadedb(r) or not r.get("error"):
            continue
        if scope and r.get("lane") not in scope:
            continue
        if size_classes.row_at_pin(r, landing=pin, comparator_pins=comparator_pins):
            continue
        commit = str(r.get("engine_commit") or "").strip()[:9] or "(none)"
        found.setdefault(commit, set()).add(f"{r.get('lane')} {r.get('scale')} {r.get('workload')} {r.get('backend')}")
    return {c: sorted(cells) for c, cells in sorted(found.items())}


def format_unlisted_comparator_commits(found, pin, large_pin, comparator_pins=()):
    """The refusal sentence of `unlisted_comparator_commits`: each commit with its cell count and the first three cells, the pins that were read, and the variable that fixes it."""
    listed = ", ".join(dict.fromkeys([pin, large_pin, *comparator_pins]))
    per = "; ".join(f"{c}: {len(cells)} cell(s), e.g. {', '.join(cells[:3])}" for c, cells in found.items())
    commits = ",".join(c for c in found if c != "(none)")
    return (
        f"REFUSING: the store holds failed comparator cells at engine commit(s) that are none of the pins this landing reads ({listed}; "
        f"{size_classes.COMPARATOR_PIN_VAR} {'is ' + ','.join(comparator_pins) if comparator_pins else 'is unset'}): {per}. The exporter keeps a row only at one of "
        f"those pins, so the payload would lose the envelope and censored entries of these cells and page_check would print MISSING for them. If the commit is the one "
        f"the comparators' chain was launched with, export {size_classes.COMPARATOR_PIN_VAR}={','.join(filter(None, [*comparator_pins, commits]))} and run again. Nothing was merged."
    )


# THE FILES THE EXPORTER WILL NEED, CHECKED BEFORE THE MERGE (humemai/mmdbbench#160). The sparse and dense overlays are directories the landing assembles by
# hand and by pull (the union of two worktrees, the comparators' chain, `--overlay-merge`), and the exporter reads them in step 4, after the merge into the store:
# a missing file stopped the landing there, naming the file and not the step that makes it, or, for a native or a tiny file, was not a stop at all. The lists are the
# exporter's own (`export_web.sparse_files_owed`, `dense_files_owed`), never a second copy.
OVERLAY_STEPS = (
    (
        "sp_arc_",
        "the ArcadeDB chains: the JVM files are sp_arc_<arm>_<tier>.json and the native ones sp_arc_<arm>_native_<tier>.json, each in its own worktree; copy the union "
        'of both worktrees\' sparse_mp_<pin>_2611/ into that directory before the run (PUBLISHING.md, "Two chains, one pin, one landing")',
    ),
    (
        "sp_elastic",
        "nothing: Elasticsearch and Milvus are outside the 2026-11 subset (make_2611_stages.OUTSIDE). A landing with none of their files declares them not "
        "run, so a file of one of them with the others missing is a partial set",
    ),
    (
        "sp_milvus",
        "nothing: Elasticsearch and Milvus are outside the 2026-11 subset (make_2611_stages.OUTSIDE). A landing with none of their files declares them not "
        "run, so a file of one of them with the others missing is a partial set",
    ),
    (
        "sp_",
        "the comparators' chain, which writes sparse_mp_<its own pin>_2611 on the host: export BENCH_COMPARATOR_PIN=<that pin> and the pull copies its files, or copy "
        "them into that directory by hand",
    ),
    (
        "mp_",
        "the dense overlay of the chain that measured the arm: `--overlay ARM` for one host directory, or `--overlay-merge LABEL:PIN:DIR` for several "
        '(the native chain\'s mp_<arm>_native_b<k>.json files sit in its own worktree; PUBLISHING.md, "Dense overlays")',
    ),
)


def overlay_step(name):
    """Which step makes the overlay file `name`, as one sentence (OVERLAY_STEPS, first prefix that matches)."""
    return next(text for prefix, text in OVERLAY_STEPS if name.startswith(prefix))


def overlay_gaps(store_rows, landing_rows, pin, scope=(), results=None, comparator_pins=()):
    """{directory name: [missing file, ...]} of the sparse and dense overlay files the exporter will need for this landing, or None when this cannot decide.

    The directories are the ones of the landing (`size_classes.pin_of_size_class`: each sparse tier and each dense size at the pin of its size class) and only those
    that are there: an absent directory is a lane that has not run (the exporter's own rule, `export_web._pinned_dir`). The lists are `export_web.sparse_files_owed`
    and `dense_files_owed`; the native files are owed by the rows (`native_overlay`), which are the store's and the landing's of the publishing instrument at
    the pins (`size_classes.row_at_pin`). `scope` is the landing's lanes: empty reads both overlays, otherwise only the one whose lane is in it. None, and silent,
    when the exporter cannot be imported for this scope and pin (it refuses at import for a scope that needs `e4decomp_<pin>` that is not there yet)."""
    scope = set(scope or ())
    want_sparse, want_dense = not scope or "l3s" in scope, not scope or "l3d" in scope
    if not (want_sparse or want_dense):
        return {}  # a scope without the overlay lanes: nothing of this check is owed, and the exporter need not be imported
    results = Path(results) if results else RESULTS
    sys.path.insert(0, str(HERE))
    _had = {k: os.environ.get(k) for k in ("BENCH_ENGINE_COMMIT", "BENCH_ONLY_LANES")}
    if not _had["BENCH_ENGINE_COMMIT"]:
        os.environ["BENCH_ENGINE_COMMIT"] = pin
    if scope:
        os.environ["BENCH_ONLY_LANES"] = ",".join(sorted(scope))
    _fresh = (
        "export_web" not in sys.modules
    )  # an import made for this check, with a pin and a scope lent for it, is not left behind for a later reader of the module
    try:
        import export_web as X
    except SystemExit:
        return None
    except Exception:  # noqa: BLE001  (an import that fails for another reason is not an overlay finding)
        return None
    finally:
        for k, v in _had.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if _fresh:
            sys.modules.pop("export_web", None)
    frozen = [
        r
        for r in list(store_rows) + list(landing_rows)
        if instrument_of(r) == PUBLISH_INSTRUMENT
        and not r.get("error")
        and r.get("rc") in (0, None)
        and size_classes.row_at_pin(r, landing=pin, comparator_pins=comparator_pins)
    ]
    gaps = {}

    def check(root, names):
        if root.is_dir():
            gone = [f for f in names if not os.path.isfile(overlay_merge.pick(root, f))]
            if gone:
                gaps.setdefault(root.name, [])
                gaps[root.name] += [f for f in gone if f not in gaps[root.name]]

    if want_sparse:
        roots = {
            t: results / f"sparse_mp_{size_classes.pin_of_size_class(size_classes.SIZE_CLASS[('l3s', t)], landing=pin)}"
            for t in ("medium", "small", "tiny")
        }
        run = X.sparse_run_arms(list(roots.values()), frozen)
        for tier, root in roots.items():
            check(root, sum(X.sparse_files_owed(tier, frozen, run), []))
    if want_dense:
        for small, cls in ((False, "large"), (True, "small")):
            check(
                results
                / (("dense_mp5_small_" if small else "dense_mp5_") + size_classes.pin_of_size_class(cls, landing=pin)),
                sum(X.dense_files_owed(small, frozen), []),
            )
    return gaps


def format_overlay_gaps(gaps):
    """The refusal sentence of `overlay_gaps`: each directory with its missing files, and for each kind of file the step that makes it."""
    lines = [
        "REFUSING: the exporter reads overlay files that are not in experiments/results/, and it would stop after the merge into the store (step 4). Missing:"
    ]
    for d, files in gaps.items():
        by = {}
        for f in files:
            by.setdefault(overlay_step(f), []).append(f)
        for step_text, fs in by.items():
            lines.append(f"  {d}: {len(fs)} file(s), {', '.join(fs[:4])}{' ...' if len(fs) > 4 else ''}")
            lines.append(f"    made by: {step_text}")
    lines.append(
        "Nothing was merged. Fill the directories and run again (the list is the exporter's own, `export_web.sparse_files_owed` and `dense_files_owed`)."
    )
    return "\n".join(lines)


def tracked_artifacts(
    _pycost=None,
):  # named as in main(): test_land_stage_pycost.py pins the source text of the expression below
    """The paths step 6 commits: what this publish wrote (the freeze, the payload, the generated tables, PAGE-SPEC.md), `engine_commit_equiv.json`, the registry
    of the native server image's commit, so an entry added for the release being landed is committed with the rows that need it (humemai/mmdbbench#160), and
    `page_status.json`, which the landing day edits to say what the page now holds. The cost file of the pull, when there is one, comes first."""
    return ([str(_pycost.relative_to(REPO))] if _pycost else []) + [
        "experiments/results/runs_paper.csv",
        "experiments/results/web_benchmarks.json",
        f"experiments/runs/{RUN}",
        "experiments/results/generated",
        "experiments/engine_commit_equiv.json",
        "experiments/page_status.json",
        "experiments/PAGE-SPEC.md",
    ]


_COMMIT_IN_VERSION = re.compile(
    "\u00b7\\s*([0-9a-f]{7,40})\\b"
)  # "arcadedb 26.11.1 \u00b7 a3a5d1245": the identity sentence of an entry (export_web._engine_identity)


def published_large_commits(payload_path, pin):
    """{commit: entries}: the large-size ArcadeDB entries of the published payload whose engine commit is not `pin` (prefix either way), or {} (humemai/mmdbbench#157).

    The size class of an entry is `size_classes.row_size_class` over its table's lane (`page_check._table_lanes`, the exporter's table map read by ast, as the other
    gates do) and its size id. An entry whose version names no commit (the native served entry of an old landing) is not counted. {} when there is no payload yet."""
    try:
        payload = _dataset(payload_path)
    except (OSError, ValueError):
        return {}
    import page_check

    lanes = page_check._table_lanes()
    pin = (pin or "").strip().lower()
    found = {}
    for t in payload.get("tables") or []:
        lane = (lanes.get(t.get("id")) or (None,))[0]
        for e in t.get("entries") or []:
            if not lane or not e.get("is_arcadedb"):
                continue
            if size_classes.row_size_class({"lane": lane, "scale": str(e.get("size_id") or e.get("scale"))}) != "large":
                continue
            m = _COMMIT_IN_VERSION.search(str(e.get("version_name") or ""))
            commit = m.group(1).lower() if m else ""
            if commit and not (commit.startswith(pin) or pin.startswith(commit)):
                found[commit[:9]] = found.get(commit[:9], 0) + 1
    return found


def stale_small_cells(store_rows, landing_rows, pin, scope=None, max_rep=0):
    """The small-class ArcadeDB cells that have a repetition with no rc=0 row at `pin`: [(name, {rep: why})], sorted by name.

    A cell is the freeze's key without the repetition and without n_docs: (lane, scale, workload, arm, build, durability class) and, for the
    Graph Analytical View arm that ran without the view, `nogav`. The durability class is in it because a failed strict row must not hide
    behind a relaxed row of the same cell; n_docs is not, so a row of a retired corpus in the store (it never reaches the freeze) neither
    adds a cell nor stands in for a missing one. The rows read are the store (`store_rows`, results/runs.jsonl as it is before the merge) and the rows this
    landing is about to merge (`landing_rows`), of the instrument that publishes, at a small size (`size_classes.row_size_class`) of an
    ArcadeDB arm (`arm_identity.is_arcadedb`; build `-` for an arm with none), in `scope` (the lanes the freeze will hold; empty or
    None: every lane) and, with `max_rep`, of repetitions 1..max_rep. Each repetition seen for a cell at any pin is owed a row at the pin.

    WHY (humemai/mmdbbench#147). The freeze drops every row with rc != 0 BEFORE it keeps the newest row of a key, so a repetition that
    failed at the pin, or never ran at it, does not supersede the row of an older release: that row stays canonical, and the pair gate
    (`arm_identity.pair_problems`) then refuses the size class because its two builds name different engine versions, naming the tables
    and not the cell. This names the cells before the merge. `why` says whether a row at the pin failed (and with what rc) or there is
    none, and which older row the freeze would keep."""
    scope = set(scope or ())
    cells = {}
    for r in list(store_rows) + list(landing_rows):
        if (
            instrument_of(r) != PUBLISH_INSTRUMENT
            or not arm_identity.is_arcadedb(r)
            or size_classes.row_size_class(r) != "small"
        ):
            continue
        if scope and r.get("lane") not in scope:
            continue
        rep = r.get("rep")
        if not isinstance(rep, int) or isinstance(rep, bool) or (max_rep and rep > max_rep):
            continue
        name = (
            str(r.get("lane")),
            str(r.get("scale")),
            str(r.get("workload")),
            str(r.get("backend")),
            arm_identity.build_of(r) or "-",
            str(r.get("durability_class") or "relaxed"),
            "nogav" if r.get("gav") is False else "",
        )
        cells.setdefault(name, {}).setdefault(rep, []).append(r)
    stale = []
    for name in sorted(cells):
        why = {}
        for rep, rs in sorted(cells[name].items()):
            here = [r for r in rs if _at_pin(r, pin)]
            if any(r.get("rc") == 0 for r in here):
                continue
            older = [r for r in rs if not _at_pin(r, pin) and r.get("rc") == 0]
            kept = max(older, key=lambda r: str(r.get("ts_utc"))) if older else None
            kept_text = (
                f"the freeze keeps {kept.get('engine_version') or '?'} at {str(kept.get('engine_commit') or '?')[:9]}"
                if kept
                else "no rc=0 row at any pin"
            )
            if here:
                last = max(here, key=lambda r: str(r.get("ts_utc")))
                why[rep] = f"failed at the pin (rc={last.get('rc')}), {kept_text}"
            else:
                why[rep] = f"no row at the pin, {kept_text}"
        if why:
            stale.append((name, why))
    return stale


def format_stale_small_cells(stale, pin, limit=80):
    """The warning block for `stale_small_cells`: [] when there is none, else a header, one line per cell (at most `limit`) and a count of the rest."""
    if not stale:
        return []
    out = [
        f"\n  WARNING: {len(stale)} small-class ArcadeDB cell(s) have a repetition with no rc=0 row at the pin {pin}. The freeze drops a "
        f"failed row before it keeps the newest row of a key, so such a repetition keeps its row of an older release, and the pair gate "
        f"then refuses the size class naming its tables and not the cell. Rerun these cells, or declare them, before the gate:"
    ]
    for name, why in stale[:limit]:
        lane, scale, workload, arm, build, durability, nogav = name
        who = (
            f"{lane} {scale} {workload} {arm} [{build}]"
            + ("" if durability == "relaxed" else f" {durability}")
            + (" (no view)" if nogav else "")
        )
        out.append(f"    {who}: " + "; ".join(f"rep {rep} {text}" for rep, text in sorted(why.items())))
    if len(stale) > limit:
        out.append(f"    ... and {len(stale) - limit} more cell(s)")
    return out


def _restore_this_runs_writes(dirty_before, site_files, site_new=()):
    """Put back what a publish that is NOT going ahead regenerated, in both repos.

    The bindings side is exact: only results paths that became dirty during
    this run (`dirty_before` is the set taken before the merge). The site side
    is the generated files the publish writes -- payload, never the
    hand-written page source -- restricted to tracked paths, because
    `git checkout` fails the whole command on an untracked one. Shared by the
    dry run, a refused gate, and the step-5 refusal.
    """
    ours = sorted(_dirty_results() - dirty_before)
    if ours:
        sh(["git", "checkout", "--"] + ours, cwd=REPO)
        print(f"  restored {len(ours)} regenerated artifact(s) this run rewrote")
    written = list(site_files)
    tracked = [
        f
        for f in written
        if sh(["git", "ls-files", "--error-unmatch", f], cwd=SITE, check=False, quiet=True).returncode == 0
    ]
    if tracked:
        sh(["git", "checkout", "--"] + tracked, cwd=SITE)
        print(f"  restored the site's generated file(s): {', '.join(tracked)}")
    # THE FIRST LANDING OF A RUN CREATES ITS PAGE FILE. src/data/dbbench/<run>.json is not in the site's tree until the run is first
    # published, so there is nothing to `git checkout` it back to: a rehearsal that
    # stopped at the diff left an untracked page file in the real checkout. The paths that did not exist when the run began
    # (`site_new`, taken at step 3) are removed.
    gone = [f for f in site_new if f in written and (SITE / f).exists() and f not in tracked]
    for f in gone:
        (SITE / f).unlink()
    if gone:
        print(f"  removed the site's new generated file(s): {', '.join(gone)}")


def _dirty_results():
    """Tracked, modified paths under the results tree, the runs folder (page.json) and PAGE-SPEC.md, as a set.

    Used to tell what a rehearsal wrote from what was already in flight, so
    the restore can be exact. Tracked only: the raw row files are deliberately
    untracked (a `git checkout` over them once reverted runs.jsonl mid-campaign
    and lost rows), and nothing here may touch them.
    """
    # PAGE-SPEC.md rides along: refresh_web_page regenerates its "Published tables" block on every publish (before the gates),
    # so a rehearsal or a refused landing rewrote a tracked file the restore never knew about.
    out = sh(
        [
            "git",
            "--no-optional-locks",
            "status",
            "--porcelain",
            "--",
            "experiments/results",
            "experiments/runs",
            "experiments/PAGE-SPEC.md",
        ],
        cwd=REPO,
        check=False,
        capture=True,
        quiet=True,
    )
    got = set()
    for line in (out.stdout or "").splitlines():
        # Porcelain v1 is exactly two status characters, a space, then the
        # path. Splitting on the FIRST space instead keeps the "M " on the
        # front of every path for a " M file" line, and git then refuses the
        # whole checkout with "did not match any file(s)".
        if len(line) < 4 or line.startswith("??"):
            continue
        path = line[3:].strip()
        # A rename prints "old -> new"; the new name is the one on disk.
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if path:
            got.add(path.strip('"'))
    return got


def step(n, title):
    print(f"\n[{n}] {title}", flush=True)


def current_pin(payload_path=None):
    """The one engine commit the current payload was built from, or None.

    `--pin` defaults to it, so a stage landed on top of a published payload names the same
    build without being told. None when there is no payload yet or it carries several
    commits: a first landing, or a mixed freeze, has no pin to guess."""
    try:
        payload = json.loads(Path(payload_path or PAYLOAD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pins = payload.get("arcadedb_commits") or []
    return str(pins[0]) if len(pins) == 1 else None


# The plan is n=3 (the owner, 2026-11-14: n=4 and n=5 are dropped), so a landing takes repetitions 1..3 unless it says otherwise (--max-rep 0).
MAX_REP_DEFAULT = 3


def drop_reps_above(rows, max_rep, source="the rows file"):
    """(kept, {rep: count dropped}): the rows of repetitions 1..max_rep, and how many rows of each later repetition were left out.

    The page is n=3 and stays n=3 (the n=4 and n=5 passes were dropped on 2026-11-14), but the comparator pass 4 started once and left a
    few rep 4 rows in the same rows file on the bench host, so a landing at n=3 caps the repetitions it takes. A row whose `rep` is not an integer cannot be placed under a cap: the run ends
    instead of keeping or dropping it unseen: the message names the row number, its run id (or backend, lane and workload) and `source`."""
    kept, dropped = [], {}
    for i, r in enumerate(rows, 1):
        rep = r.get("rep")
        if not isinstance(rep, int) or isinstance(rep, bool):
            who = r.get("run_id") or "/".join(str(r.get(k)) for k in ("backend", "lane", "workload", "scale"))
            raise SystemExit(
                f"REFUSING --max-rep {max_rep}: row {i} of {source} ({who}) has rep={rep!r}, not an integer; "
                f"nothing was merged. Fix the row, or pass --max-rep 0 to land every row as pulled."
            )
        if rep > max_rep:
            dropped[rep] = dropped.get(rep, 0) + 1
        else:
            kept.append(r)
    return kept, dropped


def parse_drop_unless(spec):
    """BACKEND:LANE:WORKLOAD:FIELD=VALUE -> (backend, lane, workload, field, value). A malformed spec ends the run:
    a landing that silently dropped nothing would publish the rows the repair replaced."""
    try:
        backend, lane, workload, cond = spec.split(":", 3)
        field, value = cond.split("=", 1)
    except ValueError:
        raise SystemExit(f"--drop-unless {spec!r}: expected BACKEND:LANE:WORKLOAD:FIELD=VALUE")
    if not all((backend, lane, workload, field)):
        raise SystemExit(f"--drop-unless {spec!r}: every part must be non-empty")
    return backend, lane, workload, field, value


def _utc(ts):
    """An ISO timestamp as an aware datetime ('Z' or an offset); None when it is missing or unreadable."""
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def load_windows(path=EXCLUDED_WINDOWS):
    """[(start, end, reason)] from excluded_windows.json, start inclusive and end exclusive. A window that does not parse ends the
    run: a landing that silently kept a bad window's rows would publish them."""
    if not Path(path).exists():
        return []
    out = []
    for w in json.loads(Path(path).read_text(encoding="utf-8")).get("windows", []):
        a, b = _utc(w.get("from")), _utc(w.get("to"))
        if a is None or b is None or a.tzinfo is None or b.tzinfo is None or not a < b:
            raise SystemExit(f"{path}: window {w!r} needs timezone-aware 'from' < 'to'")
        out.append((a, b, str(w.get("reason") or "")))
    return out


def excluded_by_window(row, windows):
    """The reason of the first window that holds the row's ts_utc, else None (a row without a readable ts_utc is never excluded)."""
    t = _utc(row.get("ts_utc")) if row.get("ts_utc") else None
    if t is None or t.tzinfo is None:
        return None
    return next((why for a, b, why in windows if a <= t < b), None)


def replaced_by_repair(row, u):
    """True when the row is BACKEND on LANE and WORKLOAD and its FIELD is not VALUE (absent counts as not VALUE)."""
    backend, lane, workload, field, value = u
    return (
        str(row.get("backend")) == backend
        and str(row.get("lane")) == lane
        and str(row.get("workload")) == workload
        and str(row.get(field)) != value
    )


def _head(repo):
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, text=True, capture_output=True).stdout.strip()


def _commit(repo, paths, subject, name):
    """Add and commit `paths` in `repo` and return True when no change of them is left uncommitted.

    THE COMMIT IS VERIFIED, NOT ASSUMED (BUGS F56), in both repos: a pre-commit hook rewrote a staged JSON file, git aborted the
    commit, this script printed LANDED and pushed nothing, and the frozen rows sat staged and uncommitted while the site had already
    moved. A hook that rewrites a file aborts the commit; the fix is to re-add and commit once more, and to refuse unless HEAD
    moved or there was nothing to commit."""
    before = _head(repo)
    for attempt in (1, 2):
        sh(["git", "add"] + paths, cwd=repo)
        rc = sh(["git", "commit", "-q", "-m", subject], cwd=repo, check=False).returncode
        if _head(repo) != before:
            return True
        dirty = subprocess.run(
            ["git", "status", "--short", "--"] + paths, cwd=repo, text=True, capture_output=True
        ).stdout.strip()
        if not dirty:
            print(f"  nothing to commit in {name} (unchanged)")
            return True
        print(
            f"  commit attempt {attempt} in {name} did not move HEAD (rc={rc}); a hook rewrote a staged file, retrying"
        )
    return False


def publish_branch(branch, message, site_files, tracked, restore=None):
    """Step 6: build the site, commit `site_files` in the site repo and `tracked` in the bindings repo, each on the NEW branch `branch`,
    and push that branch of both. Never pushes `main`. Returns the exit code.

    A failed site build ends here, before any branch, commit or push, and `restore` puts back what this run regenerated: left in the
    tree, the new payload was what the next run read as "the published page", so its step 5 compared the new page with itself.
    Both repos are switched to the branch and committed BEFORE anything is pushed, so a branch that already exists or a commit that
    does not land fails with nothing on either remote."""
    # The gate build writes to its own dist directory (next.config.ts distDir),
    # so it never replaces what a running dev server in the checkout serves from.
    try:
        sh(["npm", "run", "build"], cwd=SITE, env=dict(os.environ, NEXT_DIST_DIR=".next-gate"))
    except (subprocess.CalledProcessError, OSError, KeyboardInterrupt) as exc:
        if restore:
            restore()
        print(
            f"\nREFUSED: the site build did not finish ({type(exc).__name__}: {exc}). Nothing was committed or pushed; the merge "
            "stands and the regenerated files are put back. Run the same command again."
        )
        return 1
    sh(["git", "switch", "-c", branch], cwd=SITE)
    sh(["git", "switch", "-c", branch], cwd=REPO)
    repos = (
        (SITE, site_files, f"dbbench: {message}", "the site"),
        (REPO, tracked, f"results: {message}", "the bindings repo"),
    )
    for repo, paths, subject, name in repos:
        if not _commit(repo, paths, subject, name):
            print(
                f"\nREFUSED: the commit in {name} did not land after two attempts; nothing was pushed. Commit {repo} by hand on "
                f"{branch}, then push that branch in both repos."
            )
            return 1
    for repo, _paths, _subject, name in repos:
        rc = sh(["git", "push", "-q", "-u", "origin", branch], cwd=repo, check=False).returncode
        pushed = subprocess.run(
            ["git", "rev-parse", f"origin/{branch}"], cwd=repo, text=True, capture_output=True
        ).stdout.strip()
        if rc != 0 or pushed != _head(repo):
            print(
                f"\nREFUSED: push did not land in {name} (rc={rc}, origin/{branch} {pushed[:10]} != HEAD {_head(repo)[:10]}). "
                f"Both commits are on {branch}; push it by hand in each repo that lacks it."
            )
            return 1
    print(
        f"\nPUSHED branch {branch} in the bindings repo ({_head(REPO)[:10]}) and in the site ({_head(SITE)[:10]}). Open one pull "
        f"request per repo from `{branch}` (`Closes #N`) and merge on green; nothing is on main yet."
    )
    return 0


def apply_overlay_merge(specs, exclude_arms, pin, results=None, large_pin=None):
    """--overlay-merge LABEL:PIN:DIR (repeatable) and --overlay-exclude ARM or ARM@LABEL: build results/dense_mp5_<large pin> and dense_mp5_small_<pin> from the
    overlay directories of other sources (humemai/mmdbbench#28, #29), through overlay_merge.merge: the comparators of another engine pin, a
    catch-up directory of the same pin. DIR holds dense_mp5_<PIN> and/or dense_mp5_small_<PIN> (also with the host's `_2611` suffix). The
    directory a landing already holds is a source too (its label is `existing`), so nothing is overwritten silently; a name collision refuses.

    `ARM` leaves the arm out of every source. `ARM@LABEL` (humemai/mmdbbench#147) leaves it out of the source labelled LABEL only: the old
    overlay (the comparators and ArcadeDB's old arms) and the new one (ArcadeDB's new arms) both hold `mp_fp32_*` and `mp_arcsrv_*`, and a
    global exclude took the new files out with the old. A LABEL that no source carries refuses, so a typo cannot keep a file the call
    meant to drop.

    The target of each size is the directory of its size class (humemai/mmdbbench#151): `dense_mp5_<large pin>` for the 9.99M size and
    `dense_mp5_small_<pin>` for the 1M one; `large_pin` None is the landing's pin, the same two directories as before. Each source is read at its own PIN."""
    if not specs:
        return
    import overlay_merge

    results = Path(results) if results else RESULTS
    parsed = []
    for spec in specs:
        parts = spec.split(":", 2)
        if len(parts) != 3 or not all(parts):
            sys.exit(f"REFUSING: --overlay-merge {spec!r} must be LABEL:PIN:DIR")
        parsed.append(parts)
    _known = {label for label, _spin, _d in parsed} | {"existing"}
    for _arm, _label in overlay_merge.parse_exclude(exclude_arms)[1]:
        if _label.split("@", 1)[0] not in _known:
            sys.exit(
                f"REFUSING: --overlay-exclude {_arm}@{_label}: no source is labelled {_label!r} (the labels are {sorted(_known)}); nothing was merged."
            )
    for stem, tpin in (("dense_mp5", large_pin or pin), ("dense_mp5_small", pin)):
        target = results / f"{stem}_{tpin}"
        sources = [("existing@" + tpin, target)] if target.is_dir() else []
        held = len(sources)
        for label, spin, d in parsed:
            src = next(
                (c for c in (Path(d) / f"{stem}_{spin}", Path(d) / f"{stem}_{spin}{ROWS_SUFFIX}") if c.is_dir()), None
            )
            if src is None:
                print(f"  overlay-merge: no {stem}_{spin} in {d}")
                continue
            sources.append((f"{label}@{spin}", src))
        if held and len(sources) == held:
            # NOTHING NEW FOR THIS SIZE: merging the directory into itself rewrote MANIFEST.txt with every file under `existing`, and the record of which
            # chain and pin each file came from was gone (the 9.99M overlay, kept from an earlier landing, at every landing of small rows).
            print(
                f"  {target.name}: no source holds this size; the directory and its MANIFEST.txt are left as they are"
            )
            continue
        if sources:
            lines = overlay_merge.merge(sources, target, exclude_arms=tuple(exclude_arms))
            print(f"  {target.name}: {len(lines)} file(s) from {len(sources)} source(s), MANIFEST.txt beside them")


def pull_post_rows(post_file, pin, tag, dest, scp=None):
    """The rerun's rows file: the local merged file named by --post-file when given (the post2 rows live in two worktrees, so no single scp has
    them; humemai/mmdbbench#29), else the one file of the host by name. A --post-file that is not a file stops: it never falls back to the host."""
    if post_file:
        if not Path(post_file).is_file():
            sys.exit(f"REFUSING: --post-file {post_file} is not a file; not falling back to pulling from {HOST}.")
        shutil.copyfile(post_file, dest)
        return
    (scp or sh)(["scp", "-q", f"{HOST}:{REMOTE}/{host_name('runs_page', pin, '_' + tag + '.jsonl')}", str(dest)])


def apply_mp_builds(n):
    """--mp-builds N: the dense overlay of this landing holds N builds per arm (humemai/mmdbbench#27). The environment carries it to
    every step that counts overlay files (make_paper_tables.mp_builds() reads BENCH_MP_BUILDS), so there is one number and one
    reader. 0, the flag's default, leaves the environment alone; a flag given wins over a BENCH_MP_BUILDS already set (it is the
    explicit one, and this function only writes the variable: the count is read in make_paper_tables.mp_builds() alone)."""
    if not n:
        return
    if n < 1:
        sys.exit(f"REFUSING: --mp-builds {n}: builds per arm must be at least 1.")
    os.environ["BENCH_MP_BUILDS"] = str(n)


def apply_mp_arms(spec):
    """--mp-arms a,b,c: the arms the dense overlay of this landing holds (humemai/mmdbbench#27). Like apply_mp_builds it only writes the
    variable; make_paper_tables.mp_required() reads and validates it. An empty flag leaves the environment alone."""
    if not spec.strip():
        return
    os.environ["BENCH_MP_ARMS"] = ",".join(x.strip() for x in spec.split(","))


# What the publish steps import beyond the standard library: the exporter (numpy, through e2_hybrid), the figures (matplotlib) and the guide's cost table
# (tools/small_cell_cost.py, pandas). The dependency group `publish` of pyproject.toml installs them.
PUBLISH_PACKAGES = ("numpy", "matplotlib", "pandas")


def missing_publish_packages(find=None):
    """The names of PUBLISH_PACKAGES this interpreter cannot import. `find` stands in for importlib.util.find_spec in a test."""
    if find is None:
        from importlib.util import find_spec as find
    return [name for name in PUBLISH_PACKAGES if find(name) is None]


def apply_large_pin(value):
    """--large-pin COMMIT: the commit of the release the LARGE rows are on (humemai/mmdbbench#151). Like apply_mp_builds it only writes the variable, so
    the exporter and the gates of every step (they read BENCH_LARGE_ENGINE_COMMIT through size_classes.pin_of_size_class) and this script's own pulls
    have one number and one reader. A flag given wins over a variable already set; an empty flag leaves the environment alone, so the default is the
    variable and, with neither, the landing's pin (nothing moves for a landing whose two size classes are on one release)."""
    value = (value or "").strip()
    if value:
        os.environ[size_classes.LARGE_PIN_VAR] = value


def pull_overlay_arm(arm, pin, large_pin, results=None, scp=None):
    """--overlay ARM: the arm's dense multipass files at both sizes into results/dense_mp5_<large pin> (the 9.99M size, the LARGE class) and
    results/dense_mp5_small_<pin> (the 1M size, the small class), each from the host directory of its own pin (size_classes.pin_of_size_class,
    humemai/mmdbbench#151). Before #151 both were at the landing's pin, so a landing whose large rows stay on an earlier release made an empty
    dense_mp5_<new pin> and left the large overlay unpulled. One pin for both classes is the same two directories as before."""
    import overlay_merge

    results = Path(results) if results else RESULTS
    for stem, p in (("dense_mp5", large_pin), ("dense_mp5_small", pin)):
        d = f"{stem}_{p}"
        (results / d).mkdir(exist_ok=True)
        # two names per arm: the plain one, and the one a served ArcadeDB arm's lean job writes since humemai/mmdbbench#62 (the files named
        # for the vendor driver and the PostgreSQL wire stay on the host: no table reads them). A pattern that matches nothing is not an error.
        _src = f"{HOST}:{REMOTE}/{host_name(stem, p)}"
        for _pat in (f"mp_{arm}_b*.json", f"mp_{arm}_clientlean_b*.json"):
            (scp or sh)(["scp", "-q", f"{_src}/{_pat}", str(results / d)], check=False)
        have = overlay_merge.files(results / d, f"mp_{arm}_b*.json")
        print(f"  {d}: {len(have)} files for {arm}")


def sparse_pulls(pin, large_pin):
    """[(pin of the directory, glob of the files pulled into it)] for the sparse second pass (humemai/mmdbbench#151). The files of a tier sit in the
    directory of its size class (`SIZE_CLASS[("l3s", tier)]`, the exporter's own rule): the medium size is LARGE, so with a large pin of its own
    its files come from `sparse_mp_<large pin>` and the others from `sparse_mp_<pin>`. One pin for both classes is the one pull of every file."""
    if large_pin == pin:
        return [(pin, "sp_*.json")]
    return [
        (large_pin if cls == "large" else pin, f"sp_*_{tier}.json")
        for (lane, tier), cls in size_classes.SIZE_CLASS.items()
        if lane == "l3s"
    ]


def pull_sparse_overlays(pin, large_pin, results=None, scp=None, comparator_pins=()):
    """The sparse second-pass files into results/sparse_mp_<pin> (and results/sparse_mp_<large pin> when the large rows are on another release), per
    `sparse_pulls`. A directory that gets nothing is removed again: an empty one would read as present and move the failure somewhere less obvious.

    `comparator_pins` (BENCH_COMPARATOR_PIN; humemai/mmdbbench#157): the comparators' chain writes its sparse files into `sparse_mp_<its own pin>_2611`, not into the landing's
    directory, and `export_web` reads the six arms of a small tier from one directory. The files of those host directories that are not ArcadeDB's (`sp_arc_*` stays
    where it was measured: an old release's file must not stand in for a new one) are copied into the directory of their tier's class unless the landing already holds a
    file of that name. A comparator pin that is the landing's own is the directory pulled above."""
    results = Path(results) if results else RESULTS
    plan = sparse_pulls(pin, large_pin)
    for p in dict.fromkeys(p for p, _glob in plan):
        _sp = results / f"sparse_mp_{p}"
        _sp.mkdir(exist_ok=True)
        _globs = [g for q, g in plan if q == p]
        for g in _globs:
            (scp or sh)(["scp", "-q", f"{HOST}:{REMOTE}/{host_name('sparse_mp', p)}/{g}", str(_sp)], check=False)
        _files = sorted({f for g in _globs for f in _sp.glob(g)})
        if _files:
            print(f"  sparse_mp_{p}: {len(_files)} file(s)")
        elif not any(_sp.glob("sp_*.json")):
            _sp.rmdir()
    for cp in comparator_pins:
        if cp and not any(cp.startswith(q) or q.startswith(cp) for q in (pin, large_pin)):
            _tmp = results / f".sparse_comparators_{cp}"
            _tmp.mkdir(exist_ok=True)
            for _p, g in plan:
                (scp or sh)(["scp", "-q", f"{HOST}:{REMOTE}/{host_name('sparse_mp', cp)}/{g}", str(_tmp)], check=False)
            _took, _held = [], []
            for f in sorted(_tmp.glob("sp_*.json")):
                _dest = results / f"sparse_mp_{next(q for q, g in plan if f.match(g))}"
                if f.name.startswith("sp_arc_"):
                    continue
                if (_dest / f.name).exists():
                    _held.append(f.name)
                    continue
                _dest.mkdir(exist_ok=True)
                shutil.copyfile(f, _dest / f.name)
                _took.append(f"{_dest.name}/{f.name}")
            shutil.rmtree(_tmp)
            print(
                f"  comparators' sparse files at {cp}: {len(_took)} file(s) copied into the directory of their tier's class"
                if _took
                else f"  comparators' sparse files at {cp}: the host's {len(_held)} file(s) are already in the landing's directory, none to add"
                if _held
                else f"  comparators' sparse files at {cp}: none on {HOST}:sparse_mp_{cp}; the check before the merge names what is then missing"
            )


def under_repo_python():
    """True when PY exists and this process runs under it: the interpreter every step uses."""
    return Path(PY).exists() and Path(sys.prefix).resolve() == Path(PY).parent.parent.resolve()


def _entry():
    # RUN UNDER THE REPOSITORY'S ENVIRONMENT, whatever interpreter started the script.
    # Every step this script shells out to already uses PY; the one piece that
    # runs in-process, _published_lanes' import of export_web, needs that
    # environment's packages too (numpy, through e2_hybrid). Started with the
    # system python3 it silently lost the published lanes.
    # HERE AND NOT IN main(), as make_2611_stages does it: an exec inside main() replaced any process that called it. On a checkout with a
    # .venv, a test session on another interpreter became `land_stage.py <that test's argv>` with every stub gone: exit 1 and no summary.
    if Path(PY).exists() and not under_repo_python():
        print(f"(re-running under {PY})", flush=True)
        os.execv(PY, [PY, str(Path(__file__).resolve())] + sys.argv[1:])
    return main()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--run",
        default=None,
        help="the run whose page the landing updates (default: the newest folder of experiments/runs; the 26.12.1 rows land into run 26.12)",
    )
    ap.add_argument(
        "--pin",
        default=os.environ.get("BENCH_ENGINE_COMMIT"),
        help="engine commit whose rows are pulled (default: BENCH_ENGINE_COMMIT; there is no other default: the one commit the "
        "current payload names is the build already published, so before the first landing of a new release it is the OLD "
        "commit, and a landing that took it pulled the old rows file without a word) (humemai/mmdbbench#157)",
    )
    ap.add_argument(
        "--only-lanes",
        default="",
        help="comma list of lanes to land (e.g. l4,e4); rows of every other lane "
        "are left on the host for a later landing. A STAGED LANDING NEEDS "
        "THIS: the gates read the whole freeze and have no notion of which "
        "tables a landing publishes, so merging every lane's rows fails a "
        "landing on lanes it was not trying to publish. Empty lands everything.",
    )
    ap.add_argument(
        "--exclude-backends",
        default="",
        help="comma list of backends still running on the host; their rows are dropped",
    )
    ap.add_argument(
        "--exclude-since",
        default="",
        help="ISO UTC timestamp; rows of the excluded backends newer than this are dropped (default: every row of those backends)",
    )
    ap.add_argument(
        "--drop-unless",
        action="append",
        default=[],
        metavar="BACKEND:LANE:WORKLOAD:FIELD=VALUE",
        help="drop the rows of BACKEND on LANE and WORKLOAD whose FIELD is not VALUE (compared as text); "
        "repeatable. For rows a repair stage replaced, keyed on the stamp only the repair carries: "
        "qP01's served graph OLTP rows lack server_http_body_max_bytes=68719476736 (DECISIONS #172)",
    )
    ap.add_argument(
        "--overlay",
        action="append",
        default=[],
        help="dense multipass arm token to pull at both sizes (e.g. neo4jvec, pgvector)",
    )
    ap.add_argument("--message", required=True, help="one-line commit subject for both repos")
    ap.add_argument("--apply", action="store_true", help="build, commit and push; default stops after the diff")
    ap.add_argument(
        "--max-rep",
        type=int,
        default=MAX_REP_DEFAULT,
        metavar="N",
        help="land repetitions 1..N only: rows of a later repetition are left out before the screen, the filters and the "
        f"merge, and the count per dropped repetition is printed (default {MAX_REP_DEFAULT}: the page is n=3 and stays n=3, the n=4 and n=5 "
        "passes were dropped on 2026-11-14 and the rows file holds a few rep 4 rows that never land). 0 lands every repetition as "
        "pulled (explicit opt-out). A row whose rep is not an integer ends the run, with its row number, run id and the file",
    )
    ap.add_argument(
        "--post1-orphans",
        choices=("refuse", "leave-out"),
        default="refuse",
        help="what --post1-reps does with a complete set of build-only rows that has NO older wheel to merge into (a cell the "
        "older chain never measured, e.g. the GAV default arm at l2/sf1full): refuse (default, nothing lands) or leave-out "
        "(the rows are left out and each cell is printed as LEFT OUT)",
    )
    ap.add_argument(
        "--post-tag",
        default="post1",
        metavar="postN",
        help="the rerun whose rows file --post1-reps pulls: runs_page_<pin>_2611_<postN>.jsonl (default post1)",
    )
    ap.add_argument(
        "--post1-reps",
        type=int,
        default=0,
        metavar="N",
        help="also pull runs_page_<pin>_2611_post1.jsonl (the wheels-only rerun) and land, per cell, the rows of ONE wheel "
        "(post1_rows.resolve at N repetitions); exits nonzero on a cell that would mix wheels or is short of repetitions. Off by default",
    )
    ap.add_argument(
        "--large-pin",
        default="",
        metavar="COMMIT",
        help="engine commit of the release the LARGE rows are on, when it is not the one of --pin: until the large sizes are rerun the small "
        "rows move to the new pin and the large rows keep the release that measured them. The large overlays are read and pulled at it: "
        "the 9.99M dense overlay (dense_mp5_<COMMIT>, also the --overlay-merge target) and the medium files of the sparse second pass "
        "(sparse_mp_<COMMIT>); every other overlay stays at --pin (e4decomp_<pin> is the small e4 size). Sets BENCH_LARGE_ENGINE_COMMIT for the "
        "steps below and wins over it. Default: BENCH_LARGE_ENGINE_COMMIT, else --pin (a landing whose two size classes are on one "
        "release needs no flag and nothing moves; without it at a split landing the exporter refuses to write a page whose large entries lost "
        "their warm columns) (humemai/mmdbbench#146, #151)",
    )
    ap.add_argument(
        "--overlay-merge",
        action="append",
        default=[],
        metavar="LABEL:PIN:DIR",
        help="build the dense overlay directories of this landing from another source's directories (the comparators of another "
        "engine pin, a catch-up directory); repeatable; a name collision refuses (humemai/mmdbbench#28, #29)",
    )
    ap.add_argument(
        "--overlay-exclude",
        action="append",
        default=[],
        metavar="ARM[@LABEL]",
        help="with --overlay-merge: leave an arm's overlay files out (its JVM and native files). ARM leaves it out of every "
        "source. ARM@LABEL leaves it out of the one source called LABEL (the LABEL of its --overlay-merge, or `existing` "
        "for the directory this landing already holds) and keeps it from the others: the old overlay (the comparators and "
        "ArcadeDB's old arms) and the new one (ArcadeDB's new arms) both hold mp_fp32_* and mp_arcsrv_*, so "
        "--overlay-exclude fp32@old --overlay-exclude arcsrv@old drops the old files only (humemai/mmdbbench#147). "
        "Repeatable; a LABEL no source carries refuses",
    )
    ap.add_argument(
        "--post-file",
        default="",
        metavar="FILE",
        help="the rerun's rows as one local file (merge the worktrees' files first, tools/merge_fourarm_rows.py), instead of pulling "
        "runs_page_<pin>_2611_<postN>.jsonl from the host",
    )
    ap.add_argument(
        "--mp-builds",
        type=int,
        default=0,
        metavar="N",
        help="builds per arm of the dense overlay this landing holds: sets BENCH_MP_BUILDS for the steps below "
        "(make_paper_tables.mp_builds(); humemai/mmdbbench#27). Default: BENCH_MP_BUILDS from the environment, else 3",
    )
    ap.add_argument(
        "--mp-arms",
        default="",
        metavar="A,B,C",
        help="the arms the dense overlay of this landing holds: sets BENCH_MP_ARMS (make_paper_tables.mp_required(); "
        "humemai/mmdbbench#27). Default: BENCH_MP_ARMS from the environment, else the 13 arms of the plan",
    )
    ap.add_argument(
        "--branch",
        default="",
        help="with --apply: commit both repos (the bindings repo and the site) on a NEW branch of this name and push THAT "
        "branch, never `main`; then open one pull request per repo and merge on green. Required with --apply: rows "
        "land through a pull request, and `main` of the bindings repo stays frozen until the comparator pass ends",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="pull and filter, then STOP before the merge. Without this, a run with no --apply still merges: --apply governs the publish, not the merge.",
    )
    args = ap.parse_args()
    if args.run:
        if args.run not in page_build.run_names():
            sys.exit(
                f"REFUSING: --run {args.run}: no such run in {page_build.RUNS} (runs: {', '.join(page_build.run_names())}). A new run starts as a folder with its run.json."
            )
        _use_run(args.run)
    # NO UNNOTICED PIN HOLD (humemai/mmdbbench#175, item 2). The pins of the stages are checked against the latest compatible release before
    # anything is pulled or written: a pin behind it with no exception line refuses, a hold with a line passes and is printed.
    _pin_problems = pin_freshness.landing_check()
    if _pin_problems:
        sys.exit(
            "REFUSING: the pin-freshness report does not allow this landing:\n  - "
            + "\n  - ".join(_pin_problems)
            + "\nFetch the weekly report of the `Pin Freshness` workflow with `bash experiments/tools/fetch_pin_freshness.sh`, or run "
            "`uv run python pin_freshness.py --json experiments/results/pin_freshness.json` (it reads PyPI, Docker Hub and GitHub), "
            "then give a pin that stays behind an exception line in comparator_constraints.json. Nothing was pulled or merged."
        )
    # THE LIBRARIES OF STEP 4 ARE THERE, OR THE LANDING REFUSES HERE, BEFORE THE MERGE. A plain `uv sync` installs neither: the exporter's import ended
    # the run before the pull, and matplotlib was missed only by make_paper_figures.py, after the rows were already in the store.
    # Only the checkout's own environment is asked, by the process that runs in it (_entry moved it there): BENCH_LAND_PY names a
    # rehearsal's interpreter, and a test calls main() under its own.
    if PY == DEFAULT_PY and under_repo_python():
        _missing = missing_publish_packages()
        if _missing:
            sys.exit(
                f"REFUSING: {PY} lacks {', '.join(_missing)}, which the publish steps import. Run `uv sync --group publish` in {REPO} and run again. "
                "Nothing was pulled or merged."
            )
    apply_mp_builds(args.mp_builds)
    apply_mp_arms(args.mp_arms)
    apply_large_pin(args.large_pin)

    # A LANDING PUSHES A BRANCH, NEVER `main`. The refusal comes before the pull, so a forgotten flag costs nothing: the first version of
    # this check sat at step 6, after the merge into the store, the gates and the site build.
    if args.apply and not args.branch:
        sys.exit(
            "REFUSING: --apply needs --branch NAME. Rows land from a new branch through a pull request per repo, never by a push to main."
        )
    if args.branch in PROTECTED_BRANCHES:
        sys.exit(
            f"REFUSING: --branch {args.branch}: a landing never pushes {'/'.join(PROTECTED_BRANCHES)}; name a new branch."
        )

    # Step 1 pulls `runs_page_<pin>_2611.jsonl` by exact name, so a landing with no pin would fetch nothing, and a
    # guessed one would fetch another build's rows. Refuse instead of guessing.
    if not args.pin:
        _guess = current_pin()
        if _guess:
            sys.exit(
                f"REFUSING: no --pin and no BENCH_ENGINE_COMMIT. The current payload names {_guess} alone, but that is the build already published, "
                f"not the one being landed: before the first landing of a new release it is the OLD commit, and a landing that took it would pull "
                f"{host_name('runs_page', _guess, '.jsonl')} and merge the old rows again. Pass --pin <commit> or set BENCH_ENGINE_COMMIT."
            )
        sys.exit(
            "REFUSING: no --pin, no BENCH_ENGINE_COMMIT, and the current payload does not name exactly one "
            "engine commit. Pass --pin <commit> or set BENCH_ENGINE_COMMIT."
        )
    # The pin the large overlays are read at: --large-pin (written to the environment above), else BENCH_LARGE_ENGINE_COMMIT, else the landing's pin,
    # by the one rule of size_classes.pin_of_size_class. `env` below is copied from the environment, so the gates of step 4 read the same value.
    large_pin = size_classes.pin_of_size_class("large", landing=args.pin)
    if large_pin != args.pin:
        print(
            f"  large pin {large_pin}: dense_mp5_{large_pin} and the medium files of sparse_mp_{large_pin} are the large overlays; the rest is at {args.pin}"
        )
    if os.environ.get("BENCH_INSTRUMENT", PUBLISH_INSTRUMENT) != PUBLISH_INSTRUMENT:
        sys.exit(
            f"REFUSING: BENCH_INSTRUMENT={os.environ['BENCH_INSTRUMENT']!r}; this tooling lands {PUBLISH_INSTRUMENT} rows only (DECISIONS #196)."
        )
    # A FORGOTTEN LARGE PIN REFUSES HERE, BEFORE ANYTHING IS PULLED OR WRITTEN (humemai/mmdbbench#157). It used to refuse in step 4, after the merge into
    # results/runs.jsonl and a wrong dense_mp5_<pin> directory, with a sentence that did not name the pin.
    if not os.environ.get(size_classes.LARGE_PIN_VAR, "").strip():
        _held = published_large_commits(SITE_PAYLOAD, args.pin)
        if _held:
            _n = sum(_held.values())
            sys.exit(
                f"REFUSING: the published page holds {_n} large-size ArcadeDB entr{'y' if _n == 1 else 'ies'} at engine commit "
                f"{', '.join(sorted(_held))}, not at the pin {args.pin}, and no large pin is set, so this landing would read the large overlays "
                f"(dense_mp5_{args.pin}, the medium files of sparse_mp_{args.pin}) at the new pin and write the large rows under it. Pass --large-pin "
                f"<commit of the large rows> (here {sorted(_held)[0]}), or set {size_classes.LARGE_PIN_VAR}. A landing of large rows rerun at the pin says "
                f"so with --large-pin {args.pin}. Nothing was pulled or merged."
            )
    site_files = SITE_FILES

    SCRATCH.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, BENCH_ENGINE_COMMIT=args.pin)
    env.pop("BENCH_PAPER_DIR", None)
    # AND THE FREEZE HEARS ABOUT --only-lanes TOO. If it filtered the PULL
    # alone, a landing scoped to one lane would still freeze and gate the whole
    # store: undurable e4 rows would block an e2 landing that had nothing to do
    # with them. It must go in THIS dict, not os.environ -- step
    # 4 hands the subprocess `env=env` explicitly, so a variable set on our own
    # environment never reaches the gates, which is how the first attempt at
    # this fix passed every local test and still failed the real landing.
    _lanes = {ln.strip() for ln in args.only_lanes.split(",") if ln.strip()}
    # A LANDING IS CUMULATIVE. The page is built fresh from the scoped freeze
    # every time, so a scope of exactly one lane does not ADD that lane to the
    # page -- it rebuilds the page as if no other lane existed. Landing `l2`
    # over this morning's `e2` publish would have dropped `e2` and `e2atom`
    # from the payload entirely, and the pending-table mechanism would then
    # have labelled them "Still being measured at this version": a false
    # statement about two tables measured, gated and published hours earlier.
    #
    # It also emptied the cross-lane tables. The durability table is one row
    # per timed write across every lane; scoped to l2 it holds the three graph
    # writes alone, while its own condition sentence says it holds "the six
    # document operations, the three graph writes, and the cross-model
    # transaction".
    #
    # So the scope is the lane being landed PLUS every lane already on the
    # page, read from the published payload rather than remembered. Every
    # published row therefore passes every gate on every landing, which is the
    # property that makes republishing safe at all.
    if _lanes:
        _already = _published_lanes(SITE_PAYLOAD, pin=args.pin, scope=_lanes)
        if _already - _lanes:
            print(
                f"  cumulative: landing {','.join(sorted(_lanes))} and keeping {','.join(sorted(_already - _lanes))} already on the page"
            )
        _lanes |= _already
        env["BENCH_ONLY_LANES"] = ",".join(sorted(_lanes))
    step(1, f"pull {host_name('runs_page', args.pin, '.jsonl')} from {HOST}")
    pulled = SCRATCH / "runs_page_host.jsonl"
    # BENCH_LAND_PULLED_FILE: the rows were pulled and merged outside this script (the four-arm chains write into several
    # results directories, so no single scp has them all). Set and present: copy it in place of the scp. Set and absent:
    # stop, never fall back to the host. Unset: the scp below, unchanged.
    _pulled_file = os.environ.get("BENCH_LAND_PULLED_FILE")
    if _pulled_file:
        if not Path(_pulled_file).is_file():
            sys.exit(
                f"BENCH_LAND_PULLED_FILE is set to {_pulled_file}, which is not a file; refusing to fall back "
                f"to pulling from {HOST}. Unset it to pull from the host."
            )
        shutil.copyfile(_pulled_file, pulled)
    else:
        sh(["scp", "-q", f"{HOST}:{REMOTE}/{host_name('runs_page', args.pin, '.jsonl')}", str(pulled)])
    for arm in args.overlay:
        pull_overlay_arm(arm, args.pin, large_pin)
    apply_overlay_merge(args.overlay_merge, args.overlay_exclude, args.pin, large_pin=large_pin)

    # THE E4 TABLE IS A DIRECTORY OF ARTIFACTS, NOT ROWS IN THE JSONL, and
    # nothing pulled it. `export_web` aborts outright when
    # results/e4decomp_<pin>/ is not there, so a landing would have died at
    # the export step with "e4decomp_417314c18 missing" -- after pulling,
    # filtering and merging. A directory somebody scp'd by hand once and left
    # untracked is exactly the kind of step that works until the person who knew
    # about it is not the one doing the landing.
    # THE SPARSE SECOND-PASS TABLE IS A DIRECTORY OF ARTIFACTS TOO, and this
    # step must pull it too.
    # export_web reads results/sparse_mp_<pin>/sp_<arm>_<tier>.json and treats
    # an ABSENT directory as a lane not yet run, so a sparse landing without it
    # would have published the sparse table and silently left its second-pass
    # table off the page. Pulled whenever sparse is part of what lands.
    # An `scp: ... No such file or directory` line below is expected for a path the host does not hold: the ArcadeDB union is pre-created locally (two worktrees),
    # the medium files do not exist while the large sizes are not rerun, and e4decomp is in the JVM worktree only. A miss that matters is named by the check
    # before the merge, not by scp.
    print(
        "  (scp: No such file or directory lines for the sparse, medium and e4 directories are expected when the host does not hold them)"
    )
    if not _lanes or "l3s" in _lanes:
        pull_sparse_overlays(args.pin, large_pin, comparator_pins=size_classes.comparator_pins())

    _pycost = pull_pycost(args.pin, {ln.strip() for ln in args.only_lanes.split(",") if ln.strip()})

    _e4 = RESULTS / f"e4decomp_{args.pin}"
    _e4.mkdir(exist_ok=True)
    sh(["scp", "-q", f"{HOST}:{REMOTE}/e4decomp_{args.pin}/decomp3m_*.json", str(_e4)], check=False)
    _reps = sorted(_e4.glob("decomp3m_*_rep*.json"))
    if _reps:
        print(f"  e4decomp_{args.pin}: {len(_reps)} rep file(s)")
    else:
        # An EMPTY directory is worse than no directory: export_web's check is
        # `is_dir()`, so an empty one passes it and the failure moves
        # somewhere less obvious. Leave the clear error in place.
        _e4.rmdir()
        print(
            f"  e4decomp_{args.pin}: none on {HOST} yet (the e4 lane has not run at this pin); the export will say so"
        )

    step(2, "drop rows of the backends still running")
    excl = {b.strip() for b in args.exclude_backends.split(",") if b.strip()}
    lanes = {ln.strip() for ln in args.only_lanes.split(",") if ln.strip()}
    rows = [json.loads(ln) for ln in pulled.read_text().splitlines() if ln.strip()]
    if args.max_rep < 0:
        raise SystemExit(f"--max-rep {args.max_rep}: a repetition cap is 1 or more, or 0 for no cap")
    if args.max_rep:
        rows, _late = drop_reps_above(rows, args.max_rep, str(pulled))
        print(
            f"  --max-rep {args.max_rep}: {sum(_late.values())} row(s) of later repetitions left out "
            f"({', '.join(f'rep {k}: {v}' for k, v in sorted(_late.items())) or 'none'}); {len(rows)} kept"
        )
    if args.post1_reps:
        import post1_rows

        if not re.fullmatch(r"post\d+", args.post_tag):
            sys.exit(f"REFUSING: --post-tag {args.post_tag!r} must look like post2")
        _p1 = SCRATCH / f"runs_page_host_{args.post_tag}.jsonl"
        pull_post_rows(args.post_file, args.pin, args.post_tag, _p1)
        rows, _dec, _prob = post1_rows.resolve(
            rows + post1_rows.load_jsonl(str(_p1)), args.post1_reps, orphans=args.post1_orphans
        )
        for _d in _dec:
            print("  post1: " + _d)
        if _prob:
            sys.exit(
                "REFUSING: the post1 rows do not resolve to one wheel per cell, nothing was merged:\n  "
                + "\n  ".join(_prob)
            )
        if args.max_rep:
            # the post rows joined after the first cap: cap again, so a repetition above --max-rep cannot arrive through the post file (#766)
            rows, _late2 = drop_reps_above(rows, args.max_rep, str(_p1))
            if _late2:
                print(
                    f"  --max-rep {args.max_rep} after the post rows joined: {sum(_late2.values())} row(s) of later repetitions left out "
                    f"({', '.join(f'rep {k}: {v}' for k, v in sorted(_late2.items()))}); {len(rows)} kept"
                )
        pulled = SCRATCH / "runs_page_host_resolved.jsonl"
        pulled.write_text("".join(json.dumps(r) + "\n" for r in rows))
    # A BUILD-ONLY ROW IS NOT A CELL (post1_rows.py): it has no timed figure, and the canonical rule (newest ts_utc per key) would let it
    # shadow a full row. It reaches the freeze only merged into a full row by --post1-reps; any other way is refused.
    _bo = [r for r in rows if r.get("row_kind") == "build_only"]
    if _bo:
        sys.exit(
            f"REFUSING: {len(_bo)} build-only row(s) in the pulled rows; land them with --post1-reps N (post1_rows.py), never as cells"
        )
    # Before the --exclude filters and before any merge: the whole file is one instrument at one pin or it is not landed.
    screen_pulled_rows(rows, args.pin, host_name("runs_page", args.pin, ".jsonl") + f" on {HOST}")
    unless = [parse_drop_unless(x) for x in args.drop_unless]
    windows = load_windows()
    keep, dropped, other_lane, in_window = [], [], [], []
    for r in rows:
        if excluded_by_window(r, windows):
            in_window.append(r)
            continue
        if lanes and str(r.get("lane") or "") not in lanes:
            other_lane.append(r)
            continue
        if any(replaced_by_repair(r, u) for u in unless):
            dropped.append(r)
            continue
        be = str(r.get("backend", ""))
        hit = any(be == x or be.startswith(x) for x in excl)
        if hit and (not args.exclude_since or str(r.get("ts_utc", "")) >= args.exclude_since):
            dropped.append(r)
        else:
            keep.append(r)
    if lanes:
        _held = sorted({str(r.get("lane")) for r in other_lane})
        print(
            f"  landing lanes {sorted(lanes)}; {len(other_lane)} row(s) of {_held} stay on the host for a later landing"
        )
    filtered = SCRATCH / "runs_page_filtered.jsonl"
    filtered.write_text("".join(json.dumps(r) + "\n" for r in keep))
    print(f"  {len(rows)} rows pulled, {len(dropped)} dropped ({sorted({r.get('backend') for r in dropped})})")
    if in_window:
        print(
            f"  {len(in_window)} row(s) in excluded time windows never landed ({EXCLUDED_WINDOWS.name}; "
            f"{sorted({str(r.get('lane')) + '/' + str(r.get('backend')) for r in in_window})})"
        )
    # FAILED AND CENSORED CELLS LAND AS WHAT THEY ARE, and this says how many of each. A row with an error or rc != 0 is a
    # failed cell: it merges as a failure and the freeze skips it (make_paper_tables keeps rc == 0 only), so no number is
    # published for it. A row with a `*_censored` flag set is a cell that hit its budget: the flag travels to the page, which
    # shows it as censored. Neither is rewritten here; the rows are merged exactly as the host wrote them.
    errs = [r for r in keep if r.get("error") or r.get("rc") not in (0, None)]
    if errs:
        print(
            f"  NOTE {len(errs)} rows are failed cells (an error or rc != 0); they merge as failures and the freeze skips "
            f"them: {sorted({(r.get('lane'), r.get('backend')) for r in errs})}"
        )
    cens = [r for r in keep if r not in errs and any(k.endswith("_censored") and r[k] is True for k in r)]
    if cens:
        print(
            f"  NOTE {len(cens)} rows carry a censored query (budget hit); they land with the flag and the page shows "
            f"them as censored: {sorted({(r.get('lane'), r.get('backend')) for r in cens})}"
        )

    # A FAILED OR MISSING SMALL CELL IS NAMED HERE, BEFORE THE GATE THAT REFUSES FOR IT NAMES ONLY TABLES (humemai/mmdbbench#147). A warning, not a
    # refusal: whether a cell is owed (an arm the rerun leaves out on purpose) is a judgment this cannot make. It prints on a dry run too.
    for _line in format_stale_small_cells(
        stale_small_cells(_read_jsonl(RESULTS / "runs.jsonl"), keep, args.pin, scope=_lanes, max_rep=args.max_rep),
        args.pin,
    ):
        print(_line)

    # A FAILED COMPARATOR CELL AT A COMMIT THE EXPORTER DOES NOT READ REFUSES HERE, BEFORE THE MERGE (humemai/mmdbbench#157). The comparators' chain has a pin of its
    # own (BENCH_COMPARATOR_PIN), and the exporter keeps a row of the run log only at the pin of its size class or at one of those: with the variable unset the
    # failed cells of the comparators were dropped, the payload lost their `envelope` and `censored` entries and page_check printed MISSING, three gates away.
    _unlisted = unlisted_comparator_commits(
        _read_jsonl(RESULTS / "runs.jsonl"),
        keep,
        args.pin,
        scope=_lanes,
        comparator_pins=size_classes.comparator_pins(),
    )
    if _unlisted:
        sys.exit(format_unlisted_comparator_commits(_unlisted, args.pin, large_pin, size_classes.comparator_pins()))

    # THE OVERLAY FILES THE EXPORTER WILL NEED ARE THERE, OR THE LANDING REFUSES HERE, BEFORE THE MERGE (humemai/mmdbbench#160). Silent when it cannot decide.
    _gaps = overlay_gaps(
        _read_jsonl(RESULTS / "runs.jsonl"),
        keep,
        args.pin,
        scope=_lanes,
        comparator_pins=size_classes.comparator_pins(),
    )
    _would_refuse = False
    if _gaps:
        if args.dry_run:
            # A dry run says it and goes on to its usual stop, with rc 1 (humemai/mmdbbench#163): it merges nothing either way, and the same list is the refusal of
            # the run without --dry-run, so a script that runs a dry run first sees the refusal in the exit status and not only in the text.
            _would_refuse = True
            print(
                "\n  "
                + format_overlay_gaps(_gaps)
                .replace("REFUSING:", "WOULD REFUSE (the run without --dry-run stops here):", 1)
                .replace("\n", "\n  ")
            )
        else:
            sys.exit(format_overlay_gaps(_gaps))

    if args.dry_run:
        # STOP BEFORE ANYTHING WRITES. Without --apply this script still runs
        # steps 2 and 3, and step 3 MERGES: "dry run" in the docstring above
        # describes the PUBLISH, not the merge, and reading it as covering both
        # risks merging an in-progress stage's rows into the canonical log. A
        # pipeline that writes needs a mode that does not.
        n = sum(1 for _ in open(filtered)) if filtered.exists() else 0
        print(
            f"\n  DRY RUN: {n} row(s) would be merged into results/runs.jsonl,"
            f"\n           then the gates would run and the diff would print."
            f"\n           Nothing was merged (the overlay directories of step 1 are written). Drop --dry-run to proceed."
        )
        if _would_refuse:
            print("\n  The run without --dry-run would refuse (WOULD REFUSE above), so this dry run exits 1.")
        return 1 if _would_refuse else 0

    step(3, "merge into results/runs.jsonl")
    try:
        before = json.dumps(_dataset(SITE_PAYLOAD))
    except (OSError, ValueError):
        before = "{}"
    _site_new = [f for f in site_files if not (SITE / f).exists()]  # what this run creates, so a dry run can remove it
    # WHAT WAS ALREADY DIRTY IN THE RESULTS TREE, so a rehearsal can put back
    # what IT wrote without touching what someone else was mid-way through.
    # Same rule as the site restore below and the same reason: this run
    # regenerates the payload, the freeze and the .tex tables, and on a dry run
    # or a failed gate it leaves them behind: the file a reader opens to ask
    # "what is on the page?" would answer with a payload that was refused.
    _dirty_before = _dirty_results()
    # AN EMPTY FILTERED FILE IS NOT A BROKEN PULL WHEN WE DID THE EMPTYING.
    #
    # merge_campaign refuses an empty incoming file, and it is right to: an
    # empty pull usually means the copy failed, and merging nothing silently
    # would hide that. But under --only-lanes it is THIS script that emptied
    # the file, by keeping only the rows of a lane the bench host has not
    # measured yet -- and that is the normal state when rehearsing a landing
    # BEFORE its data arrives, which is the whole point of rehearsing.
    #
    # Rehearsing a landing before its data arrives died here with a traceback
    # out of subprocess, which reads like a broken tool rather than "that lane has no
    # rows yet". Since "every incoming row was already present" is not an
    # error one line down, "there were no incoming rows for this lane" should
    # not be either. The pull itself is still checked, above.
    _n_in = sum(1 for _ in open(filtered)) if filtered.exists() else 0
    if _n_in == 0 and lanes:
        print(
            f"  no incoming rows for {','.join(sorted(lanes))} at this pin; the store is unchanged and the gates run over what it holds"
        )
    else:
        sh([PY, str(HERE / "merge_campaign.py"), "--from-file", str(filtered), "--apply"], cwd=HERE)

    _warn_rows_predate_lane_changes(lanes, args.pin)

    step(4, "publish through the gates (page-only, no site build)")
    log = SCRATCH / "refresh.log"
    with open(log, "w") as fh:
        rc = subprocess.run(
            [PY, str(HERE / "refresh_web_page.py"), "--no-build", "--site", str(SITE), "--run", RUN],
            cwd=REPO,
            env=env,
            stdout=fh,
            stderr=subprocess.STDOUT,
        ).returncode
    text = log.read_text()
    for line in text.splitlines():
        # REFUSING/REFUSED too: a step that declines with a reason is the most
        # useful line in the log, and it was the one line not surfaced here.
        # It mattered once tracebacks stopped being printed -- before that the
        # traceback was the only signal, and it named the file rather than the
        # cause.
        if (
            "_check " in line
            or "STALE" in line
            or "LOST" in line
            or "UNFLAGGED" in line
            or "Traceback" in line
            or line.lstrip().startswith(("REFUSING", "REFUSED"))
        ):
            print("  " + line.strip()[:160])
    if rc != 0 or "_check  FAIL" in text.replace("   ", " ") or " FAIL " in text:
        print(f"\nREFUSED: refresh rc={rc}; read {log}. The merge stands; nothing was pushed.")
        # A REFUSED RUN MUST NOT LEAVE ITS PAYLOAD IN THE TREE. This is the
        # path a rehearsal actually takes -- it fails at a gate, which returns
        # here and not through the dry-run block below -- and step 1 has
        # already regenerated the payload, the freeze and the .tex tables from
        # the scoped rows. Leaving them means the file a reader opens to ask
        # what is published answers with a payload the gates just refused.
        _restore_this_runs_writes(_dirty_before, site_files, _site_new)
        return 1

    step(5, "what changed on the page")
    try:
        old = {t["id"]: t for t in json.loads(before).get("tables", [])}
    except json.JSONDecodeError:
        old = {}
    new_payload = _dataset(SITE_PAYLOAD)
    new = {t["id"]: t for t in new_payload["tables"]}

    def _differs(a, b):
        return json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True)

    changed = 0
    for tid, t in new.items():
        n_old = len(old.get(tid, {}).get("entries", []))
        n_new = len(t["entries"])
        rows_old = {(e["backend"], str(e.get("scale"))) for e in old.get(tid, {}).get("entries", [])}
        rows_new = {(e["backend"], str(e.get("scale"))) for e in t["entries"]}
        added = sorted(rows_new - rows_old)
        if n_new != n_old or added or _differs(t, old.get(tid)):
            changed += 1
            # SAY WHAT CHANGED. "cells changed" for any difference in the
            # table's JSON would make a landing that only rewrote the notes
            # under a table read as if its numbers had moved.
            o = old.get(tid) or {}
            what = sorted(k for k in set(t) | set(o) if _differs(t.get(k), o.get(k)))
            if added:
                tail = f", new: {added[:6]}"
            elif "entries" in what:
                rest = [k for k in what if k != "entries"]
                tail = ", cells changed" + (f"; also {', '.join(rest)}" if rest else "")
            else:
                tail = f", no cell changed; {', '.join(what)} changed"
            print(f"  {tid}: {n_old} -> {n_new} rows{tail}")
    # The page-level fields (the notes above every table, the provenance of
    # generated sentences) are part of what a landing publishes too.
    try:
        old_payload = json.loads(before)
    except json.JSONDecodeError:
        old_payload = {}
    page_level = sorted(
        k
        for k in set(old_payload) | set(new_payload)
        if k != "tables" and _differs(old_payload.get(k), new_payload.get(k))
    )
    if page_level:
        print(f"  page level: {', '.join(page_level)} changed")
    # A TABLE THAT VANISHES IS THE CHANGE MOST WORTH PRINTING, and this loop
    # walked the NEW payload only, so it could not see one. A scoped landing
    # used to rebuild the page as if no other lane existed; that is fixed
    # above, and this is the net under it, because "the page lost a table" is
    # the one diff nobody would accept by accident.
    gone = sorted(set(old) - set(new))
    if gone:
        for tid in gone:
            print(f"  {tid}: {len(old[tid].get('entries', []))} -> GONE")
        print(
            f"\n  REFUSING: {len(gone)} table(s) on the page would disappear: {gone}. A landing adds to the page; it does not replace it.",
            file=sys.stderr,
        )
        _restore_this_runs_writes(_dirty_before, site_files, _site_new)
        return 1
    if not changed and not page_level:
        print("  no table changed; the stage was not page material or its rows were excluded")

    if not args.apply:
        # Put the site's payload back so the working tree is what the last
        # publish left; the merge into runs.jsonl stands (it is idempotent).
        #
        # RESTORE ONLY WHAT THIS RUN WROTE, and only TRACKED paths: git checkout
        # fails the whole command on an untracked one. `site_files` is the
        # COMMIT list -- payload and the hand-written page source -- and a dry
        # run writes only the payload; reverting the page source would throw
        # away uncommitted edits while printing "site payload restored". A dry
        # run must leave the tree as it found it, which cuts both ways: it may
        # not keep what it wrote, and it may not drop what it did not write.
        _restore_this_runs_writes(_dirty_before, site_files, _site_new)
        print("\nDRY RUN: stopping before build and commit; site payload restored. Re-run with --apply to publish.")
        return 0

    step(6, "build the site, commit both repos on a branch, push the branch")
    # COMMIT THE ARTIFACTS THIS PUBLISH WROTE: the freeze, the payload and the
    # generated tables, so the page never serves numbers whose frozen rows are in
    # no commit. results/generated is allowlisted in .gitignore; under the
    # allowlist an unnamed path is ignored and `git add` on it commits NOTHING,
    # silently.
    tracked = tracked_artifacts(_pycost)
    return publish_branch(
        args.branch,
        args.message,
        site_files,
        tracked,
        restore=lambda: _restore_this_runs_writes(_dirty_before, site_files, _site_new),
    )


if __name__ == "__main__":
    sys.exit(_entry())
