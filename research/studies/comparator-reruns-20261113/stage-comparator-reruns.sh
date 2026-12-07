#!/usr/bin/env bash
# stage-comparator-reruns.sh (2026-11-13, owner's decision of 2026-11-13)  DRAFT.  NOT INSTALLED.  NOT RUN ON THE MINI.
#
# Reruns the three PG+AGE comparator cells that failed for harness reasons, at n=3, same caps as the original stage lines carry, rep 1 first:
#   l2/sf1/pgage_graph/oltp, l2/sf1/pgage_graph/oltp strict (source stage qC01, passes 2 and 3: qC09, qC17), l2/sf1full/pgage_graph/olap (qC07, qC15, qC23).
# Plus the two FAIRNESS F9 control cells per pass, into their OWN file (never runs_page_*): l1tpc/tpch1/sqlite/oltp and l1tpc/tpch1/postgres/olap (qC03, qC11, qC19).
# Every other failed cell stays reported as capped. No cap is changed (the derived stage's run_cell lines are asserted byte-equal to the source's).
#
# SHAPE (same as stage-catchup-reps-v2.sh of missing-http-reps-20261113): derived stages are NEW files post2/comp/<id>.sh run INSIDE the post2 driver
# as APPENDED lines of post2/ORDER.txt. Nothing about POST2.hold is touched: the waiter removes it only when the driver ends rc 0, so qC49 starts only
# after the last appended item (and by its own deadline in any case).
#
# DERIVED STAGES (ids match the Tower regex q[A-Z]+[0-9]+, qRC<pass><group>): qRC11 qRC12 qRC13 (rep 1), qRC21 qRC22 qRC23 (rep 2), qRC31 qRC32 qRC33 (rep 3);
# group 1 = PG+AGE sf1 oltp + oltp strict, group 2 = PG+AGE sf1full olap, group 3 = the control. Order of the ORDER block: rep-major, 11 12 13 21 22 23 31 32 33.
# WHAT CHANGES IN A DERIVED STAGE (anchors counted exactly once on the REAL source bytes, FILE.new then mv, bash -n):
#   header and ID; the predecessor wait replaced by a NOSTART guard on ~/COMPRERUN.go; `exec < /dev/null` (the driver gives every stage ORDER.txt as stdin);
#   BENCH_CPU_DMA_LATENCY_US=10 exported (the source stages got it from their launcher; the post2 driver's environment has none; the kept rows ran at 10);
#   REPO = the dedicated worktree ~/comprerun-wt, `git pull` replaced by a check that its HEAD is the 40-hex RERUN_SHA and that no tracked file changed, HEAD printed to
#   STATUS; the pinned wheel is read from the live checkout's dist/ (gitignored, so not in a worktree); REPS=3; REPSTATE = ~/rep-state-2026-11-e85469273-comprerun.tsv
#   (own file, never seeded: rep 1 really runs, reps 2 and 3 only after rep 1 is clean, the rep_gate of the source stage); a label filter at the top of run_cell
#   and run_overlay; a row check before `finished` (a planned cell without a clean headline row at its rep: ABORT, no `finished`, the driver stops, the hold stays).
#   Kept: SHA=e85469273..., BENCH_INSTRUMENT=2026-11, BENCH_CPUSET=0-11, every run_cell line (so every cap), the temperature gate, the image build and pin checks.
#   Control group only: RF = control_e85469273_2611.jsonl (the runner's --results-file, a bare name).
#
# MODES (a session never runs append --apply; nothing here kills a process or edits a file in place):
#   check               read-only: anchors and caps on the real stage bytes, the diff-scope guard, the worktree, the post2 queue, the hold margin; writes nothing.
#   gen                 writes ONLY $GEN (default ./generated): derived stages, comprerun_helper.py, plan.tsv, ORDER.block, SOURCES.sha256, one .diff per stage.
#   append [--apply]    default: runs every refusal check and PRINTS what it would do. With --apply: installs the stage files and the helper as NEW files in
#                       post2/comp/ (refuses when one exists), then ONE `printf '%s' ... >> ORDER.txt`. Needs ~/COMPRERUN.go and a running post2 stage.
#   verify              read-only, after the run: done.list, clean rows, row env and manifest runner_env, HEAD lines in STATUS, control vs kept rows.
set -u
export PATH="$HOME/.local/bin:$PATH"
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

usage() { echo "usage: stage-comparator-reruns.sh check | gen | append [--apply] | verify" >&2; exit 64; }
MODE=${1:-}; [ $# -gt 0 ] && shift
APPLY=0
case "$MODE" in
  check|gen|verify) [ $# -eq 0 ] || usage ;;
  append) if [ "${1:-}" = --apply ]; then APPLY=1; shift; fi; [ $# -eq 0 ] || usage ;;
  *) usage ;;
esac

# ---------------------------------------------------------------- parameters (environment names are COMPRERUN_*; defaults are the mini's)
RERUN_SHA=${RERUN_SHA:-5523daada07b6959bbde6f3f1c823f04a024b1bd}   # the 40-hex harness commit of the worktree (the fix on the unmerged branch)
STAGES=${COMPRERUN_STAGES:-$HOME/stages-2611c}                     # the qC stage files (sources)
POST2=${COMPRERUN_POST2:-$STAGES/post2}
ITEMDIR=${COMPRERUN_ITEMDIR:-comp}                                  # post2/<ITEMDIR>/<id>.sh; items of ORDER.txt are <ITEMDIR>/<id>
BAKED=${COMPRERUN_BAKED_DIR:-\$HOME/stages-2611c/post2/$ITEMDIR}    # where the derived stages find comprerun_helper.py at run time (literal $HOME, expanded on the mini)
GEN=${COMPRERUN_GEN:-$HERE/generated}
LIVE_REPO=${COMPRERUN_LIVE_REPO:-$HOME/repos/humemai/arcadedb-embedded-python}   # the checkout the qC stages use (HEAD = the comparators' harness commit; dist/ holds the wheel)
COMP_SHA=${COMPRERUN_COMP_SHA:-}                                    # laptop tests only; empty = git -C $LIVE_REPO rev-parse HEAD (read only)
DIFF_REPO=${COMPRERUN_DIFF_REPO:-$LIVE_REPO}                        # where `git diff` runs; must hold both commits
WT=${COMPRERUN_WT:-$HOME/comprerun-wt}
GO=${COMPRERUN_GO:-$HOME/COMPRERUN.go}
REPSTATE=${COMPRERUN_REPSTATE:-$HOME/rep-state-2026-11-e85469273-comprerun.tsv}
S=${COMPRERUN_STATUS:-$HOME/STATUS.txt}
KEPT=${COMPRERUN_KEPT_ROWS:-$LIVE_REPO/benchmarks/experiments/results/runs_page_e85469273_2611.jsonl}
HOLD_MAX_S=${COMPRERUN_HOLD_MAX_S:-172800}   # seq_relaunch49.sh default POST2_HOLD_MAX_S; its clock starts at the RELAUNCH HOLD line
EST_S=${COMPRERUN_ESTIMATE_S:-54000}         # 15 h: three passes of (3600 + 3600 + 7200 s of caps) plus the control and starts, upper bound
PHASE_TS=${COMPRERUN_PHASE_TS:-0}            # 1: derived stages also export BENCH_PHASE_TS=1 (a wall clock on PHASE lines, log text only; default OFF = the source's log)
PS_CMD=${COMPRERUN_PS_CMD:-ps -eo pid=,args=}   # tests only
PYRUN=${COMPRERUN_PY:-python3 -I}            # the laptop sets COMPRERUN_PY to `uv run --no-project --python 3.12 python -I`
ORDER=$POST2/ORDER.txt
DONE=$POST2/done.list
TAB=$'\t'
LOCK=$GEN/.append.lock
APPENDED=$GEN/.appended

declare -A SRC_SHA=(   # sha256 of the nine source stage files as read on the mini on 2026-11-13 (a regenerated stage is a different input: tell the parent)
  [qC01]=56498c0492bddfac94f0725b677ba0d71a002230e46432677108f3b619d07c17
  [qC03]=7571bb1a07cd46381e123e9f352ad1927a36c970d0770fa60a3561de7e819dca
  [qC07]=b040413a451494dede09115db7715c9205a6bf5c7e0a8c0124d69868aa1a7011
  [qC09]=a0ddeec60df72c8e8b0c938a9544523b898de95aa3e3e912eec8398eeafc04b4
  [qC11]=4d187fc100db9547a5346686c5209249be27f4ab24040a26a1f31bbc1c5c2dcf
  [qC15]=71fcb62d07e7f8900f18bbb879eb60f914451106bbb7b2b32c95e72f33b78931
  [qC17]=1601cc6f0195e95f88ddefb6b0f5f81b4d70339ffbd3690e8ff2d9386652e0e7
  [qC19]=7bdaaae03c2391bb5accc090948d78fa43da66eeb44f657ce108dad1fd635ced
  [qC23]=ca7cfad18d9a2fea18b4fa5d404704feafe6b517254d8493f03155ef45861579
)

say() { echo "[$(date -Is)] COMPRERUN $*" >> "$S"; }
refuse() { [ "$APPLY" = 1 ] && say "REFUSED: $*"; echo "COMPRERUN REFUSED: $*" >&2; exit 2; }
PROBLEMS=(); NOTES=()
problem() { PROBLEMS+=("$*"); }
note() { NOTES+=("$*"); }

# ---------------------------------------------------------------- the python helper: the cell table, patch, count, scope, verify (one place for all of them)
read -r -d '' PYCODE <<'PY'
import json, os, re, statistics, sys

PIN9 = "e85469273"
SHA40 = "e854692736b48971f92dff78a1e727bc570bb6a2"
CELLS = {   # label: (lane, scale, backend, workload, strict, cap the SOURCE stage line carries: asserted, never substituted)
    "l2/sf1/pgage_graph/oltp": ("l2", "sf1", "pgage_graph", "oltp", False, 3600),
    "l2/sf1/pgage_graph/oltp strict": ("l2", "sf1", "pgage_graph", "oltp", True, 3600),
    "l2/sf1full/pgage_graph/olap": ("l2", "sf1full", "pgage_graph", "olap", False, 7200),
    "l1tpc/tpch1/sqlite/oltp": ("l1tpc", "tpch1", "sqlite", "oltp", False, 1800),
    "l1tpc/tpch1/postgres/olap": ("l1tpc", "tpch1", "postgres", "olap", False, 7326),
}
K = list(CELLS)
GROUPS = [   # (group, {pass: source stage}, labels, rows file kind)
    (1, {1: "qC01", 2: "qC09", 3: "qC17"}, K[0:2], "runs"),
    (2, {1: "qC07", 2: "qC15", 3: "qC23"}, K[2:3], "runs"),
    (3, {1: "qC03", 2: "qC11", 3: "qC19"}, K[3:5], "control"),
]
PASSES = (1, 2, 3)
RFILE = {"runs": "runs_page_%s_2611.jsonl" % PIN9, "control": "control_%s_2611.jsonl" % PIN9}
METRICS = {   # control comparison only (informational): higher_is_better flag not needed, the ratio is printed
    "l1tpc/tpch1/sqlite/oltp": ["oltp_ops_per_s", "build_s"],
    "l1tpc/tpch1/postgres/olap": ["build_s", "q1_ms", "q6_ms", "top_parts_ms", "ship_mode_ms", "by_month_ms"],
}
ENV_WANT = {"BENCH_CPU_DMA_LATENCY_US": "10", "BENCH_INSTRUMENT": "2026-11", "ARCADEDB_ENGINE_COMMIT": PIN9, "BENCH_CPUSET": "0-11",
            "BENCH_HOST": "mini", "ARCADEDB_SERVER_IMAGE": "arcadedb-c25:" + PIN9}
ENV_SAME_AS_KEPT = ("ARCADEDB_WHEEL", "BENCH_DATA", "BENCH_GRAPH_SOURCE")


def group(g):
    for x in GROUPS:
        if x[0] == g:
            return x
    sys.exit("no group %s" % g)


def new_id(p, g):
    return "qRC%d%d" % (p, g)


def run_id(label, rep):
    lane, scale, be, wl, strict, _c = CELLS[label]
    return "%s_%s_%s_%s_r%d%s" % (lane, be, wl, scale, rep, "_dstrict" if strict else "")


def rows(path):
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path, errors="replace"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def pick(rs, rid):
    hit = [r for r in rs if r.get("run_id") == rid]
    return max(hit, key=lambda r: r.get("ts_utc") or "") if hit else None


def clean(r):
    return bool(r) and r.get("rc") == 0 and not r.get("error") and r.get("engine_commit") == PIN9 and r.get("instrument") == "2026-11"


def cmd_plan(a):
    for p in PASSES:
        for g, srcs, labs, kind in GROUPS:
            print("\t".join([str(p), str(g), srcs[p], new_id(p, g), kind, ";".join(labs)]))
    return 0


def once(t, anchor, new, what):
    n = t.count(anchor)
    if n != 1:
        sys.exit("anchor for %s found %dx, expected 1: %r" % (what, n, anchor[:100]))
    return t.replace(anchor, new)


RUN_CELL = re.compile(r'^[ \t]*run_cell "([^"]+)" (\S+) (\S+) ("\$BE"|\S+) (\S+)', re.M)


def caps_of(t, label):
    """Every (backend, scale, cap, workload) a run_cell line of the stage gives to this label (the stage loops `for BE in $BACKENDS`)."""
    bl = re.findall(r'^BACKENDS="([^"]*)"$', t, re.M)
    if len(bl) != 1:
        sys.exit("BACKENDS line found %dx, expected 1" % len(bl))
    bes = bl[0].split()
    hits = []
    for lab, scale, cap, be, wl in RUN_CELL.findall(t):
        for b in (bes if be == '"$BE"' else [be.strip('"')]):
            if lab.replace("$BE", b) == label:
                hits.append((b, scale, cap, wl))
    return hits


def cmd_patch(a):
    src, dst, p, g, baked, sha, phase_ts = a[0], a[1], int(a[2]), int(a[3]), a[4], a[5], a[6] == "1"
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        sys.exit("RERUN_SHA is not 40 hex: %r" % sha)
    _g, srcs, labs, kind = group(g)
    old, nid = srcs[p], new_id(p, g)
    t0 = open(src).read()
    t = t0
    # facts the source must have BEFORE any patch (all asserted, nothing assumed)
    if re.findall(r"^PASS=(\d+) ", t, re.M) != [str(p)]:
        sys.exit("%s is not pass %d" % (src, p))
    for what, s in (("engine pin line", "SHA=%s\n" % SHA40), ("instrument", "export BENCH_INSTRUMENT=2026-11\n"),
                    ("cpuset", "export BENCH_CPUSET=0-11 BENCH_GRAPH_SOURCE=ldbc\n")):
        if t.count(s) != 1:
            sys.exit("source has %r %dx, expected 1" % (what, t.count(s)))
    if re.search(r"^[ \t]*CENSORED_AT\[", t, re.M):
        sys.exit("a CENSORED_AT seed line exists in the source: the rerun must not inherit a censoring")
    caps = []
    for lab in labs:
        lane, scale, be, wl, _st, want = CELLS[lab]
        hits = caps_of(t, lab)
        if len(hits) != 1:
            sys.exit("label %r has %d run_cell line(s) in %s, expected 1" % (lab, len(hits), src))
        b, sc, cap, w = hits[0]
        if (b, sc, w) != (be, scale, wl) or cap != str(want):
            sys.exit("label %r: source carries %s, expected backend %s scale %s workload %s cap %d (no cap substitution is allowed)" % (lab, hits[0], be, scale, wl, want))
        caps.append("%s cap=%s" % (lab, cap))
    # the patches
    wait = re.findall(r'^while ! grep -qx "([^"]+) ALL-DONE" "\$S" 2>/dev/null; do sleep 300; done\nsay "\$ID: \1 finished, taking the machine"\n', t, re.M)
    if len(wait) != 1:
        sys.exit("predecessor wait found %dx, expected 1" % len(wait))
    wait_re = re.compile(r'^while ! grep -qx "[^"]+ ALL-DONE" "\$S" 2>/dev/null; do sleep 300; done\nsay "\$ID: [^\n]* finished, taking the machine"\n', re.M)
    extra = ("# COMPARATOR RERUN (derived by stage-comparator-reruns.sh from %s, pass %d, group %d): only the labels named in run_cell's filter run; caps, pins and checks are the source's.\n" % (old, p, g))
    if "BENCH_CPU_DMA_LATENCY_US" in t:
        sys.exit("the source already exports BENCH_CPU_DMA_LATENCY_US: review how it is set before deriving")
    extra += "export BENCH_CPU_DMA_LATENCY_US=${BENCH_CPU_DMA_LATENCY_US:-10}  # DECISIONS #234: the source stage got it from its launcher; the post2 driver has none; the kept rows ran at 10 us\n"
    extra += "exec < /dev/null   # the post2 driver gives every stage ORDER.txt as stdin; a read here would eat the next items\n"
    if phase_ts:
        extra += "export BENCH_PHASE_TS=1   # wall clock on PHASE lines (mmdbbench#24), log text only\n"
    t = once(t, "# %s. " % old, "# %s. " % nid, "header id")
    t = once(t, "ID=%s\n" % old, "ID=%s\n" % nid + extra, "ID")
    t = once(t, "REPO=$HOME/repos/humemai/arcadedb-embedded-python\n",
             "REPO=$HOME/comprerun-wt   # a dedicated worktree at RERUN_SHA, never the live checkout (no git pull: a merge to main must not reach this stage)\n"
             "LIVE_REPO=$HOME/repos/humemai/arcadedb-embedded-python   # read only here: its dist/ holds the pinned wheel (gitignored, so not in a worktree)\n"
             "RERUN_SHA=%s\n" % sha, "REPO line")
    t = wait_re.sub("[ -e \"$HOME/COMPRERUN.go\" ] || { say \"$ID NOSTART: no $HOME/COMPRERUN.go (the owner's go for the comparator reruns)\"; exit 0; }\n"
                    "say \"$ID: comparator rerun stage, run by the post2 driver\"\n", t, count=1)
    t = once(t, 'cd "$REPO" && git pull -q --ff-only || { say "$ID ABORT: pull"; exit 1; }\n',
             'cd "$REPO" || { say "$ID ABORT: no worktree $REPO"; exit 1; }\n'
             '[ "$(git -C "$REPO" rev-parse HEAD 2>/dev/null)" = "$RERUN_SHA" ] || { say "$ID ABORT: $REPO is not at RERUN_SHA $RERUN_SHA (no pull: the worktree is pinned)"; exit 1; }\n'
             '[ -z "$(git -C "$REPO" status --porcelain --untracked-files=no 2>/dev/null)" ] || { say "$ID ABORT: $REPO has tracked changes"; exit 1; }\n'
             'say "$ID: harness HEAD $(git -C "$REPO" rev-parse HEAD) in $REPO (a worktree, no pull)"\n', "pull line")
    t = once(t, 'W="$REPO/bindings/python/dist/', 'W="$LIVE_REPO/bindings/python/dist/', "wheel path")
    t = once(t, "REPS=5   # fixed at generation (make_2611_stages --reps)\n",
             "REPS=3   # comparator rerun: n=3 (the source stage was generated at 5)\n", "REPS")
    t = once(t, "REPSTATE=$HOME/rep-state-2026-11-$PIN.tsv\n",
             "REPSTATE=$HOME/rep-state-2026-11-$PIN-comprerun.tsv   # comparator rerun: its own file, never seeded; the live rep-state is not read or written\n", "REPSTATE")

    def flt(ls):
        return "|".join('"%s"' % x for x in ls) if ls else '""'

    t = once(t, "  local dur=${7:-}\n",
             "  local dur=${7:-}\n  case \"$label\" in " + flt(labs) + ") ;; *) return 0 ;; esac   # comparator rerun: only the cells this file names\n", "run_cell filter")
    t = once(t, "  local label=$1 scale=$2 cap=$3 be=$4 wl=$5 drv=$6 outdir=$7 orf=$8 oreps=$9 oenv=${10}\n",
             "  local label=$1 scale=$2 cap=$3 be=$4 wl=$5 drv=$6 outdir=$7 orf=$8 oreps=$9 oenv=${10}\n  case \"$label\" in \"\") ;; *) return 0 ;; esac   # comparator rerun: no overlay\n",
             "run_overlay filter")
    if kind == "control":
        t = once(t, 'RF="runs_page_${PIN}_2611.jsonl"   # land_stage.py pulls this exact name; the\n',
                 'RF="control_${PIN}_2611.jsonl"   # CONTROL (FAIRNESS F9): never a runs_page_* name; the file land_stage.py pulls is not touched. The old comment follows: the\n',
                 "RF line (control)")
    check = ('python3 -I "%s/comprerun_helper.py" count "$R/results/$RF" "$PASS" %s >> "$S" 2>&1 || '
             '{ say "$ID ABORT: a planned cell has no clean headline row at rep $PASS in $RF (no finished line: the driver stops, the hold stays)"; exit 1; }\n') % (
                 baked, " ".join('"%s"' % x for x in labs))
    t = once(t, 'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n', check + 'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n', "row check before finished")
    # the result must say what it promises
    def lines(x):
        return [l for l in x.splitlines() if re.match(r'[ \t]*run_cell "', l)]
    if lines(t) != lines(t0) or not lines(t):
        sys.exit("a run_cell line changed: no cap or argument may move")
    if re.findall(r'^RF="runs_page_', t, re.M) and kind == "control":
        sys.exit("control stage still writes runs_page_*")
    for s, n in (("git pull -q", 0), ("ID=%s\n" % nid, 1), ("RERUN_SHA=%s\n" % sha, 1), ("REPS=3 ", 1), ("-comprerun.tsv", 1), ("exec < /dev/null", 1),
                 ("export BENCH_CPU_DMA_LATENCY_US=", 1), ("BENCH_INSTRUMENT=2026-11\n", 1), ("SHA=%s\n" % SHA40, 1), ("--timeout \"$cap\"", t0.count("--timeout \"$cap\"")),
                 ("while ! grep -qx", 0)):
        if t.count(s) != n:
            sys.exit("post-patch check: %r found %dx, expected %d" % (s, t.count(s), n))
    if dst != "-":
        open(dst + ".new", "w").write(t)
        os.chmod(dst + ".new", 0o755)
    print("%s: %s <- %s, %d cell(s); %s; predecessor wait on %s replaced by the go guard" % (dst + ".new" if dst != "-" else "(dry)", nid, old, len(labs), "; ".join(caps), wait[0]))
    return 0


def cmd_count(a):
    path, p, labs = a[0], int(a[1]), a[2:]
    rs = rows(path)
    bad = 0
    for lab in labs:
        r = pick(rs, run_id(lab, p))
        ok = clean(r)
        print(("CELL ok   " if ok else "CELL FAIL ") + "%s rep %d: %s" % (lab, p, "clean headline row (rc 0, no error, engine_commit %s)" % PIN9 if ok else
              ("no row %s in %s" % (run_id(lab, p), os.path.basename(path)) if not r else "row %s rc=%r error=%r engine_commit=%r" % (r.get("run_id"), r.get("rc"), r.get("error"), r.get("engine_commit")))))
        bad += 0 if ok else 1
    return 4 if bad else 0


def cmd_scope(a):
    names = [x.strip() for x in sys.stdin if x.strip()]
    ok = set("benchmarks/experiments/" + n for n in ("l2_graph.py", "graph_common.py", "bench_common.py", "page_check.py"))
    bad = [n for n in names if n not in ok and not re.fullmatch(r"benchmarks/experiments/test_[A-Za-z0-9_]+\.py", n)]
    for n in bad:
        print("  out of scope: " + n)
    print("diff names: %d, out of scope: %d" % (len(names), len(bad)))
    return 1 if bad else 0


def load_env(resdir, r):
    mf = os.path.join(resdir, "manifest-%s.json" % (r or {}).get("manifest"))
    if not r or not os.path.exists(mf):
        return None, mf
    return json.load(open(mf)).get("runner_env", {}), mf


def cmd_verify(a):
    wt_res, kept_path = a[0], a[1]
    kept = rows(kept_path)
    kept_dir = os.path.dirname(os.path.abspath(kept_path))
    bad = 0
    news = {k: rows(os.path.join(wt_res, f)) for k, f in RFILE.items()}
    stray = [r.get("run_id") for r in news["runs"] if str(r.get("run_id", "")).startswith("l1tpc_")]
    if stray:
        print("PROBLEM control rows in the runs file: %s" % stray)
        bad += 1
    for p in PASSES:
        for g, _srcs, labs, kind in GROUPS:
            for lab in labs:
                r = pick(news[kind], run_id(lab, p))
                if not clean(r):
                    print("FAIL %s rep %d: %s" % (lab, p, "no row" if not r else "rc=%r error=%r engine_commit=%r instrument=%r" % (r.get("rc"), r.get("error"), r.get("engine_commit"), r.get("instrument"))))
                    bad += 1
                    continue
                env, mf = load_env(wt_res, r)
                kr = pick(kept, run_id(lab, 1))
                kenv, _kmf = load_env(kept_dir, kr)
                problems = []
                if r.get("cpu_dma_latency_us") != 10 or r.get("cpuset") != "0-11" or r.get("bench_host") != "mini":
                    problems.append("row dma=%r cpuset=%r host=%r" % (r.get("cpu_dma_latency_us"), r.get("cpuset"), r.get("bench_host")))
                if env is None:
                    problems.append("manifest %s missing" % mf)
                else:
                    problems += ["%s=%r, want %r" % (k, env.get(k), v) for k, v in ENV_WANT.items() if env.get(k) != v]
                    problems += ["%s missing" % k for k in ("BENCH_PRECELL_GATE_MAX_C", "BENCH_PRECELL_GATE_OK") if k not in env]
                    if kenv:
                        problems += ["%s=%r, the kept row's manifest has %r" % (k, env.get(k), kenv.get(k)) for k in ENV_SAME_AS_KEPT if env.get(k) != kenv.get(k)]
                    else:
                        print("  note: no kept manifest to compare for %s" % lab)
                print("%s %s rep %d: clean, ts %s, image %s, kept rep 1 image %s%s" % ("OK  " if not problems else "FAIL", lab, p, r.get("ts_utc"), str(r.get("server_image"))[:19],
                      str((kr or {}).get("server_image"))[:19], "" if not problems else "; " + "; ".join(problems)))
                bad += 1 if problems else 0
    print("control vs kept rows (informational; the F9 verdict is the owner's):")
    for lab in K[3:5]:
        new_rows = [pick(news["control"], run_id(lab, p)) for p in PASSES]
        kept_rows = [x for x in (pick(kept, run_id(lab, p)) for p in range(1, 6)) if clean(x)]
        for m in METRICS[lab]:
            nv = [x.get(m) for x in new_rows if clean(x) and isinstance(x.get(m), (int, float))]
            kv = [x.get(m) for x in kept_rows if isinstance(x.get(m), (int, float))]
            if nv and kv:
                nm, km = statistics.median(nv), statistics.median(kv)
                print("  %-27s %-16s new median %.4g (n=%d), kept median %.4g (n=%d), ratio %.3f" % (lab, m, nm, len(nv), km, len(kv), nm / km if km else float("nan")))
            else:
                print("  %-27s %-16s no values (new n=%d, kept n=%d)" % (lab, m, len(nv), len(kv)))
    print("verify rows: %s" % ("OK" if not bad else "%d PROBLEM(s)" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit({"plan": cmd_plan, "patch": cmd_patch, "count": cmd_count, "scope": cmd_scope, "verify": cmd_verify}[sys.argv[1]](sys.argv[2:]))
PY
py() { $PYRUN -c "$PYCODE" "$@"; }

# ---------------------------------------------------------------- helpers over processes and STATUS
procs() { $PS_CMD 2> /dev/null; }
post2_driver_pids() { procs | awk '$2 == "bash" && $3 ~ /run_post2\.sh$/ {print $1}'; }
post2_stage_pids() { procs | awk '$2 == "bash" && $3 ~ /(^|\/)q[A-Z]+[0-9]+\.sh$/ {print $1}'; }   # any q<letters><digits>.sh stage; the driver runs one at a time
n_lines() { grep -c . "$1" 2> /dev/null || true; }
hold_line_no() { grep -n '\] RELAUNCH HOLD: .* present, qC49 waits' "$S" 2> /dev/null | tail -1 | cut -d: -f1; }
since_hold() { local ln; ln=$(hold_line_no); [ -n "$ln" ] && tail -n +"$ln" "$S"; }
post2_finished() {   # done.list = ORDER.txt, no post2 driver, and the STATUS line the driver writes at the end
  local no nd; no=$(n_lines "$ORDER"); nd=$(n_lines "$DONE")
  [ "${no:-0}" -gt 0 ] && [ "${nd:-0}" = "$no" ] || return 1
  [ -z "$(post2_driver_pids)" ] || return 1
  since_hold | grep -qF '] POST2 driver finished: every stage of ORDER.txt ran' || return 1
}

# ---------------------------------------------------------------- the diff-scope guard (PLAN section 2: only the instrument files the fix touches may differ from the comparators' commit)
scope_guard() {
  local comp=$COMP_SHA names
  if [ -z "$comp" ]; then comp=$(git -C "$LIVE_REPO" rev-parse HEAD 2> /dev/null) || comp=""; fi
  [[ "$comp" =~ ^[0-9a-f]{40}$ ]] || { problem "scope: cannot read the comparators' harness commit (git -C $LIVE_REPO rev-parse HEAD gave '${comp}')"; return; }
  note "comparators' harness commit (HEAD of $LIVE_REPO): $comp"
  git -C "$DIFF_REPO" cat-file -e "$comp^{commit}" 2> /dev/null || { problem "scope: $DIFF_REPO has no commit $comp"; return; }
  git -C "$DIFF_REPO" cat-file -e "$RERUN_SHA^{commit}" 2> /dev/null || { problem "scope: $DIFF_REPO has no commit $RERUN_SHA (git -C $DIFF_REPO fetch origin bench/comparator-reruns-2611 first)"; return; }
  git -C "$DIFF_REPO" merge-base --is-ancestor "$comp" "$RERUN_SHA" 2> /dev/null || problem "scope: RERUN_SHA ${RERUN_SHA:0:10} is not a descendant of the comparators' commit ${comp:0:10}: the rerun branch must be cut from it (cherry-pick the fix commits onto it)"
  names=$(git -C "$DIFF_REPO" diff --name-only "$comp" "$RERUN_SHA" 2> /dev/null) || { problem "scope: git diff failed"; return; }
  local out
  out=$(printf '%s\n' "$names" | py scope) && note "diff-scope guard: $comp..$RERUN_SHA touches only l2_graph.py, graph_common.py, bench_common.py, page_check.py and test_*.py ($(printf '%s\n' "$names" | grep -c .) file(s))" \
    || problem "scope: git diff --name-only ${comp:0:10} ${RERUN_SHA:0:10} leaves the allowed set (runner.py, build_images.sh, Dockerfiles, COMPARATORS.md must never move):
$out"
}

# ---------------------------------------------------------------- preconditions (collected; check prints them, append refuses on any)
preflight() {   # preflight <for_append 0|1>
  local fa=$1 out f p g srcid nid
  [[ "$RERUN_SHA" =~ ^[0-9a-f]{40}$ ]] || problem "RERUN_SHA '$RERUN_SHA' is not 40 hex"
  [ -e "$GO" ] || problem "no $GO: the go is a file only the owner writes (expected until he does)"
  # source stages: present, unchanged since the read of 2026-11-13, anchors and caps hold on their real bytes
  while IFS=$'\t' read -r p g srcid nid _k _l; do
    f=$STAGES/$srcid.sh
    [ -f "$f" ] || { problem "no source stage $f"; continue; }
    if [ "$(sha256sum "$f" | cut -d' ' -f1)" != "${SRC_SHA[$srcid]}" ] && [ "${COMPRERUN_ALLOW_SRC_CHANGE:-0}" != 1 ]; then problem "source stage $f changed since it was read (sha256 differs): tell the parent"; fi
    out=$(py patch "$f" - "$p" "$g" "$BAKED" "$RERUN_SHA" "$PHASE_TS" 2>&1) && note "anchors+caps ok: $out" || problem "patch of $f: $out"
  done < <(py plan)
  scope_guard
  # worktree
  if [ -d "$WT" ]; then
    [ "$(git -C "$WT" rev-parse HEAD 2> /dev/null)" = "$RERUN_SHA" ] || problem "worktree $WT is not at RERUN_SHA $RERUN_SHA (HEAD: $(git -C "$WT" rev-parse HEAD 2> /dev/null))"
    [ -z "$(git -C "$WT" status --porcelain --untracked-files=no 2> /dev/null)" ] || problem "worktree $WT has tracked changes"
  else problem "no worktree $WT (the README gives the git worktree add command)"; fi
  # the pinned wheel, read from the source stage's own lines, under the live checkout's dist/
  local wname wsha
  wname=$(sed -n 's#^W="\$REPO/bindings/python/dist/\(.*\)"$#\1#p' "$STAGES/qC01.sh" 2> /dev/null | head -1)
  wsha=$(grep 'sha256sum "\$W"' "$STAGES/qC01.sh" 2> /dev/null | grep -o '[0-9a-f]\{64\}' | head -1)
  if [ -n "$wname" ] && [ -n "$wsha" ]; then
    [ -f "$LIVE_REPO/bindings/python/dist/$wname" ] && [ "$(sha256sum "$LIVE_REPO/bindings/python/dist/$wname" | cut -d' ' -f1)" = "$wsha" ] \
      || problem "pinned wheel $LIVE_REPO/bindings/python/dist/$wname is missing or not sha256 $wsha"
  else problem "cannot read the pinned wheel name and sha256 from $STAGES/qC01.sh"; fi
  # the rep-state file: own file, never seeded (an existing one means a restart: its ok lines are honoured)
  if [ -e "$REPSTATE" ]; then note "rep-state $REPSTATE exists ($(n_lines "$REPSTATE") line(s)): a restart, its ok lines are honoured"; else note "rep-state $REPSTATE does not exist (expected: rep 1 really runs)"; fi
  # the queue
  [ -f "$ORDER" ] || problem "no $ORDER"
  [ -f "$ORDER" ] && { [ "$(tail -c 1 "$ORDER" | od -An -c | tr -d ' ')" = '\n' ] || problem "$ORDER does not end with a newline: an appended line would glue to the last one"; }
  note "post2 queue: done.list $(n_lines "$DONE") of $(n_lines "$ORDER") items; driver pid(s): $(post2_driver_pids | tr '\n' ' '); stage pid(s): $(post2_stage_pids | tr '\n' ' ')"
  while IFS=$'\t' read -r p g srcid nid _k _l; do
    [ ! -e "$POST2/$ITEMDIR/$nid.sh" ] || problem "$POST2/$ITEMDIR/$nid.sh exists already (a new file or nothing)"
    cut -f1 "$ORDER" 2> /dev/null | grep -qxF "$ITEMDIR/$nid" && problem "$ITEMDIR/$nid is already in $ORDER"
  done < <(py plan)
  # generated files
  if [ -f "$GEN/plan.tsv" ]; then
    while IFS=$'\t' read -r p g srcid nid _k _l; do
      f=$GEN/$nid.sh
      [ -f "$f" ] || { problem "generated stage $f missing (run gen)"; continue; }
      bash -n "$f" 2> /dev/null || problem "generated stage $f fails bash -n"
      [ "$(grep -c "^RERUN_SHA=$RERUN_SHA\$" "$f")" = 1 ] || problem "generated stage $f carries another RERUN_SHA than $RERUN_SHA (run gen again)"
    done < <(py plan)
    [ -f "$GEN/comprerun_helper.py" ] || problem "no $GEN/comprerun_helper.py (run gen)"
  else
    if [ "$fa" = 1 ]; then problem "nothing generated yet in $GEN (run gen)"; else note "nothing generated yet in $GEN (run gen)"; fi
  fi
  # the relaunch hold: its own deadline must leave room for the whole run
  local ln t0 dl
  ln=$(hold_line_no)
  if [ -n "$ln" ]; then
    t0=$(date -d "$(sed -n "${ln}p" "$S" | sed -E 's/^\[([^]]+)\].*/\1/')" +%s 2> /dev/null) || t0=""
    dl=$(( ${t0:-0} + HOLD_MAX_S ))
    if [ -n "$t0" ] && [ $(( $(date +%s) + EST_S )) -lt "$dl" ]; then note "relaunch hold expires $(date -d "@$dl" -Is) by its own deadline; margin after the ${EST_S} s estimate: $(( dl - $(date +%s) - EST_S )) s"
    else problem "the relaunch hold expires at $(date -d "@$dl" -Is 2> /dev/null) by its own deadline: not enough margin for ${EST_S} s (comparators would start beside the rerun; move the hold or cut passes)"; fi
  else problem "no RELAUNCH HOLD line in $S: nothing keeps the comparators waiting"; fi
}
print_report() { local x; for x in "${NOTES[@]:-}"; do [ -z "$x" ] || echo "  ok/info: $x"; done; for x in "${PROBLEMS[@]:-}"; do [ -z "$x" ] || echo "  PROBLEM: $x"; done; }

# ---------------------------------------------------------------- gen: derived stages, helper, plan, ORDER block (writes ONLY $GEN)
gen() {
  local p g srcid nid kind labs f d n=0 block=""
  mkdir -p "$GEN" || { echo "cannot create $GEN" >&2; exit 2; }
  printf '%s\n' "$PYCODE" > "$GEN/comprerun_helper.py.new" \
    && $PYRUN -c 'import sys; compile(open(sys.argv[1]).read(), "comprerun_helper", "exec")' "$GEN/comprerun_helper.py.new" \
    && mv "$GEN/comprerun_helper.py.new" "$GEN/comprerun_helper.py" || { echo "helper write failed" >&2; exit 2; }
  py plan > "$GEN/plan.tsv.new" && mv "$GEN/plan.tsv.new" "$GEN/plan.tsv" || { echo "plan failed" >&2; exit 2; }
  : > "$GEN/SOURCES.sha256.new"
  while IFS=$'\t' read -r p g srcid nid kind labs; do
    f=$STAGES/$srcid.sh; d=$GEN/$nid.sh
    [ -f "$f" ] || { echo "no source stage $f" >&2; exit 2; }
    if [ "$(sha256sum "$f" | cut -d' ' -f1)" != "${SRC_SHA[$srcid]}" ] && [ "${COMPRERUN_ALLOW_SRC_CHANGE:-0}" != 1 ]; then echo "source stage $f changed since it was read (sha256 differs)" >&2; exit 2; fi
    py patch "$f" "$d" "$p" "$g" "$BAKED" "$RERUN_SHA" "$PHASE_TS" || { rm -f "$d.new"; echo "patch of $f failed (anchors, caps)" >&2; exit 2; }
    bash -n "$d.new" || { rm -f "$d.new"; echo "bash -n failed on $d.new" >&2; exit 2; }
    [ "$(grep -c "^ID=$nid\$" "$d.new")" = 1 ] && [ "$(grep -c '^REPS=3 ' "$d.new")" = 1 ] && [ "$(grep -c -- '-comprerun.tsv' "$d.new")" = 1 ] \
      || { rm -f "$d.new"; echo "post-patch check failed on $d.new" >&2; exit 2; }
    diff -u "$f" "$d.new" | sed -e "1s#.*#--- $srcid.sh (the source stage, as read)#" -e "2s#.*#+++ $nid.sh (derived)#" > "$GEN/$nid.diff.new"
    mv "$d.new" "$d" && mv "$GEN/$nid.diff.new" "$GEN/$nid.diff"
    printf '%s  %s\n' "${SRC_SHA[$srcid]}" "$srcid.sh" >> "$GEN/SOURCES.sha256.new"
    n=$(awk -F';' '{print NF}' <<< "$labs")
    block+="$ITEMDIR/$nid${TAB}$p${TAB}comp-rerun${TAB}$n"$'\n'
  done < "$GEN/plan.tsv"
  sort -u "$GEN/SOURCES.sha256.new" > "$GEN/SOURCES.sha256" && rm -f "$GEN/SOURCES.sha256.new"
  printf '%s' "$block" > "$GEN/ORDER.block.new" && mv "$GEN/ORDER.block.new" "$GEN/ORDER.block"
  echo "gen done: $(wc -l < "$GEN/plan.tsv") stage(s) in $GEN (RERUN_SHA $RERUN_SHA), see plan.tsv, ORDER.block and the .diff files"
}

# ---------------------------------------------------------------- append: print by default, --apply installs NEW files and appends ONE block
do_append() {
  local p g srcid nid kind labs f d block
  [ -e "$GO" ] || refuse "no $GO: the go is a file only the owner writes"
  [ -f "$GEN/plan.tsv" ] || refuse "no $GEN/plan.tsv: run gen first"
  [ ! -e "$APPENDED" ] || refuse "appended once already ($APPENDED); remove it only on purpose"
  [ -n "$(post2_driver_pids)" ] || refuse "no post2 driver (bash .../run_post2.sh) is alive: nothing to append to"
  [ -n "$(post2_stage_pids)" ] || refuse "no post2 stage is running now: the driver may reach EOF of ORDER.txt within milliseconds, and a line appended after that is never read"
  post2_finished && refuse "the post2 rerun has finished"
  block=$(cat "$GEN/ORDER.block"; printf x); block=${block%x}   # keep the final newline
  [ "$(printf '%s' "$block" | grep -c .)" = 9 ] || refuse "$GEN/ORDER.block does not hold 9 lines"
  echo "append: refusal checks passed. It would:"
  echo "  1. install as NEW files (mkdir -p $POST2/$ITEMDIR; each via FILE.new, bash -n, cmp, mv; nothing is overwritten):"
  while IFS=$'\t' read -r p g srcid nid kind labs; do echo "       $GEN/$nid.sh -> $POST2/$ITEMDIR/$nid.sh"; done < "$GEN/plan.tsv"
  echo "       $GEN/comprerun_helper.py -> $POST2/$ITEMDIR/comprerun_helper.py"
  echo "  2. ONE append of 9 lines (rep-major) to $ORDER:"
  printf "       printf '%%s' %q >> %q\n" "$block" "$ORDER"
  [ "$APPLY" = 1 ] || { echo "(print only: nothing was written; rerun with --apply to do it)"; return 0; }
  mkdir -p "$POST2/$ITEMDIR" || refuse "cannot create $POST2/$ITEMDIR"
  while IFS=$'\t' read -r p g srcid nid kind labs; do
    [ ! -e "$POST2/$ITEMDIR/$nid.sh" ] || { rm -f "$POST2/$ITEMDIR"/*.new; refuse "$POST2/$ITEMDIR/$nid.sh exists already"; }
  done < "$GEN/plan.tsv"
  [ ! -e "$POST2/$ITEMDIR/comprerun_helper.py" ] || refuse "$POST2/$ITEMDIR/comprerun_helper.py exists already"
  while IFS=$'\t' read -r p g srcid nid kind labs; do   # all or nothing: every .new is made and checked before one is moved into place
    f=$GEN/$nid.sh; d=$POST2/$ITEMDIR/$nid.sh
    cp "$f" "$d.new" && chmod 755 "$d.new" && bash -n "$d.new" && cmp -s "$f" "$d.new" || { rm -f "$POST2/$ITEMDIR"/*.new; refuse "could not prepare $d.new (nothing installed, nothing appended)"; }
  done < "$GEN/plan.tsv"
  cp "$GEN/comprerun_helper.py" "$POST2/$ITEMDIR/comprerun_helper.py.new" && cmp -s "$GEN/comprerun_helper.py" "$POST2/$ITEMDIR/comprerun_helper.py.new" || { rm -f "$POST2/$ITEMDIR"/*.new; refuse "could not prepare the helper"; }
  while IFS=$'\t' read -r p g srcid nid kind labs; do mv "$POST2/$ITEMDIR/$nid.sh.new" "$POST2/$ITEMDIR/$nid.sh" || { say "STOPPED: mv of $nid.sh failed midway: remove the qRC* files of $POST2/$ITEMDIR before a new try"; exit 3; }; done < "$GEN/plan.tsv"
  mv "$POST2/$ITEMDIR/comprerun_helper.py.new" "$POST2/$ITEMDIR/comprerun_helper.py" || { say "STOPPED: mv of the helper failed"; exit 3; }
  printf '%s' "$block" >> "$ORDER" || { say "STOPPED: append to $ORDER failed"; exit 3; }   # ONE write of a few hundred bytes, O_APPEND: a reader sees none of it or all of it
  [ "$(tail -c "${#block}" "$ORDER")" = "${block%$'\n'}" ] || say "WARNING: the tail of $ORDER is not the appended block (someone else wrote to it?)"
  date -Is > "$APPENDED"
  say "appended 9 item(s) to $ORDER (RERUN_SHA $RERUN_SHA); the post2 driver runs them after its last item; the waiter removes POST2.hold only when the driver ends rc 0; $GO must exist until then"
  echo "append done: 9 items; watch STATUS for 'POST2 driver: $ITEMDIR/qRC11'"
}

do_verify() {
  local bad=0 p g srcid nid kind labs res=$WT/benchmarks/experiments/results
  [ -f "$GEN/plan.tsv" ] || { echo "no $GEN/plan.tsv (run gen on the same host, or copy generated/)" >&2; exit 2; }
  while IFS=$'\t' read -r p g srcid nid kind labs; do
    grep -qxF "$ITEMDIR/$nid" "$DONE" 2> /dev/null && echo "done.list: $ITEMDIR/$nid" || { echo "NOT in done.list: $ITEMDIR/$nid"; bad=1; }
    grep -qF "] $nid: harness HEAD $RERUN_SHA " "$S" 2> /dev/null && echo "STATUS: $nid harness HEAD $RERUN_SHA" || { echo "NO 'harness HEAD $RERUN_SHA' line for $nid in $S"; bad=1; }
  done < "$GEN/plan.tsv"
  [ "$(git -C "$WT" rev-parse HEAD 2> /dev/null)" = "$RERUN_SHA" ] && echo "worktree $WT still at $RERUN_SHA" || { echo "worktree $WT is not at $RERUN_SHA"; bad=1; }
  [ -f "$REPSTATE" ] && { echo "rep-state ($REPSTATE):"; sed 's/^/  /' "$REPSTATE"; } || echo "no rep-state file $REPSTATE"
  py verify "$res" "$KEPT" || bad=1
  [ "$bad" = 0 ] && echo "verify: every item is in done.list, every planned cell has its clean row, the env matches" || echo "verify: PROBLEM (see above)"
  return "$bad"
}

# ================================================================ main
case "$MODE" in
check)
  echo "COMPRERUN check (read-only), RERUN_SHA $RERUN_SHA, stages $STAGES, worktree $WT"
  preflight 0
  echo "plan (pass, group, source stage, derived stage, rows file, labels):"; py plan | sed 's/^/  /'
  print_report
  [ "${#PROBLEMS[@]}" -eq 0 ] && echo "check: no problem" || echo "check: ${#PROBLEMS[@]} problem(s)"
  exit 0 ;;
gen)
  gen; exit 0 ;;
append)
  if [ "$APPLY" = 1 ]; then mkdir -p "$GEN" || exit 2; exec 9> "$LOCK"; flock -n 9 || refuse "another stage-comparator-reruns.sh holds $LOCK"; fi
  preflight 1
  if [ "${#PROBLEMS[@]}" -gt 0 ]; then print_report; refuse "preconditions failed (${#PROBLEMS[@]}); run check"; fi
  do_append
  exit 0 ;;
verify)
  do_verify; exit $? ;;
esac
