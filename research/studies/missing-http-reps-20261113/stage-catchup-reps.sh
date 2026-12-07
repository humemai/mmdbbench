#!/usr/bin/env bash
# stage-catchup-reps.sh (2026-11-13, OPEN-ITEMS row 158)  DRAFT.  NOT INSTALLED.  NOT RUN ANYWHERE.  Only `bash -n` and a laptop smoke of `gen` were done.
#
# WHAT IT IS FOR. Reps 2 and 3 of the lean and the official HTTP series of seven served ArcadeDB cells that have ONE clean HTTP rep (rows_audit.py, 2026-11-13):
#   JVM    l1tpc/tpch1/arcadedb_server  oltp, oltp strict, olap     and  l3d/small/arcadedb_dense_server  search
#   native l1tpc/tpch1/arcadedb_server  oltp, olap                  and  l3d/small/arcadedb_dense_server  search
# Cause (PLAN.md section 1): the PostgreSQL-wire twin failed its settings check in rep 1 of the four-arm pass, the runner exited nonzero, the stage wrote
# `<label>	1	fail` to the rep-state file, and rep_gate then refused rep 2 and 3 ("has no clean rep 1, rep N not run (rep 1 first)").
# Optional (HTTPREPS_MULTIPASS=1): the two `search multipass` overlays of the dense server cell, which have the same single rep in mp_rows_small_*.jsonl.
#
# HOW. Each stage is DERIVED from the catch-up's generated stage of the same pass (catchup/work/run/<arm>/<id>.sh), as catchup_strict.py derived its strict stages:
# every anchor asserted exactly once, written to FILE.new, bash -n, then mv. The derived stage has a new id (qHV11 for qV11), REPS=3 (the live chain's value, so the
# runner command line is the live one), its OWN rep-state file (rep-state-2026-11-a3a5d1245-<arm>-httpreps.tsv, seeded with `<label> 1 ok` only after the rows of
# rep 1 are proven clean), and a label filter so that only the seven cells run. Rows land in ~/fourarm-catchup-wt/<arm>/benchmarks/experiments/results/ (harness
# defe8f18ac, engine pin a3a5d1245, the pinned 26.11.1 wheel and images), where the twin rows of the catch-up already are.
#
# NEEDS FROM THE USER'S GO (a session never writes any of these; PLAN.md section 7 lists the questions):
#   1. the FILE ~/HTTPREPS.go (run and arm refuse without it; removing it stops the run at the next stage boundary);
#   2. the decision that reps 2 and 3 of these cells are new rows at the catch-up harness defe8f18ac, with `--clients all` (the default), which runs the PG-wire twin
#      AGAIN for these cells: its reps 2 and 3 already exist, so they become DUPLICATE rows of the same run_id (about +2 h, PLAN.md section 6);
#   3. HTTPREPS_MULTIPASS=0 (default, the seven cells) or 1 (plus the two overlays).
#
# ORDER IN WHICH THE OWNER WOULD RUN IT (on the mini, after copying this file to ~/stages-2611c/httpreps/; nothing here is started by a session):
#   1. bash stage-catchup-reps.sh check      read-only: prints every precondition and the plan; writes nothing, not even STATUS lines. Any time.
#   2. bash stage-catchup-reps.sh gen        writes ONLY $BASE/work (derived stages, plan), the two -httpreps rep-state files (a .bak-<date> first when one
#                                            exists) and one STATUS line; no timed work, safe beside the post2 rerun. It proves rep 1 clean in the live rows first
#                                            (headline and lean row, rc 0, no error) and refuses to seed a label otherwise. Read the derived stages (diff against the
#                                            sources), then decide.
#   3. the user writes ~/HTTPREPS.go
#   4a. while the post2 rerun still runs:  cd ~/stages-2611c/httpreps && setsid nohup nice -n 19 bash stage-catchup-reps.sh arm > arm.out 2>&1 < /dev/null & echo $! > arm.pid
#       `arm` waits (coarse poll, then 0.2 s poll during the LAST post2 stage) for post2_after_handover.sh to remove POST2.hold, re-creates the hold at once so
#       seq_relaunch49.sh (which polls every 60 s) keeps waiting, then runs. If it loses that race (a `RELAUNCH HOLD released` line appears), it runs NOTHING.
#   4b. after the post2 rerun has ended and POST2.hold is gone:  bash stage-catchup-reps.sh run      (refuses while any post2 process or stage is alive; refuses
#       when the comparators have started, because nothing runs beside a timed job)
#   5. after `HTTPREPS finished`: the rows must be landed (land_stage.py with both catch-up directories as sources); that is not this script's job.
#
# REFUSALS. `run` refuses while the post2 rerun is alive or unfinished (waiter or run_post2.sh or a post2 stage in ps, done.list shorter than ORDER.txt, or the two
# end-of-run STATUS lines missing); `arm` instead WAITS (a deadline, nothing started, nothing run) and re-checks everything once post2 has ended. Both refuse: no ~/HTTPREPS.go;
# any other bash q*.sh stage alive after post2; the comparators started after the hold; the live pins changed since install; a worktree not at the harness commit or with tracked changes; more or fewer than one wheel in dist/ or a
# wrong sha256; a missing image; a derived stage that fails bash -n; a missing seed line; the relaunch hold's own 48 h deadline too close for the estimate.
# It never edits a file in place: every write is FILE.new, a check, then mv. It never kills a process and never touches the live stages, pins, rep-state files or worktrees.
set -u
export PATH="$HOME/.local/bin:$PATH"

MODE=${1:-}
case "$MODE" in check|gen|run|arm) ;; *) echo "usage: stage-catchup-reps.sh check|gen|run|arm" >&2; exit 64 ;; esac

PIN9=a3a5d1245
BASE=${HTTPREPS_BASE:-$HOME/stages-2611c/httpreps}
LIVE_BASE=${HTTPREPS_LIVE_BASE:-$HOME/stages-2611c}
SRC=${HTTPREPS_SRC:-$LIVE_BASE/catchup/work/run}
POST2=${HTTPREPS_POST2:-$LIVE_BASE/post2}
HOLD=${HTTPREPS_HOLD:-$LIVE_BASE/POST2.hold}
S=${HTTPREPS_STATUS:-$HOME/STATUS.txt}
GO=${HTTPREPS_GO:-$HOME/HTTPREPS.go}
PINS=${HTTPREPS_PINS:-$LIVE_BASE/fourarm/pins}
PINS_SHA=${HTTPREPS_PINS_SHA:-$LIVE_BASE/catchup/live-pins.sha256}
CWT=${HTTPREPS_CWT:-$HOME/fourarm-catchup-wt}          # where the rows land (harness defe8f18ac)
LWT=${HTTPREPS_LWT:-$HOME/fourarm-wt}                  # where the rep-1 rows are (read only, to prove rep 1 clean)
RSDIR=${HTTPREPS_RSDIR:-$HOME}                         # where the rep-state files live
HARNESS=${HTTPREPS_HARNESS_SHA:-defe8f18ac7cef45799f03d627b73150693e3d80}
PASSES=${HTTPREPS_PASSES:-"2 3"}
MP=${HTTPREPS_MULTIPASS:-0}
HOLD_MAX_S=${HTTPREPS_HOLD_MAX_S:-172800}              # seq_relaunch49.sh default POST2_HOLD_MAX_S; its clock started at the RELAUNCH HOLD line
EST_S=${HTTPREPS_ESTIMATE_S:-36000}                    # 10 h: above the upper band of PLAN.md section 6 for the seven cells with the twin run again
CANCEL=$BASE/HTTPREPS.cancel
DONE=$BASE/work/done.list
WORK=$BASE/work
TAB=$'\t'

say() { echo "[$(date -Is)] HTTPREPS $*" >> "$S"; }
refuse() { [ "$MODE" = check ] || say "REFUSED: $*"; echo "HTTPREPS REFUSED: $*" >&2; exit 2; }
stopx() {
  say "STOPPED: $*$([ -e "$BASE/.hold-taken" ] && echo ' (POST2.hold is KEPT, the comparators wait; its own deadline frees them; the parent decides)')"
  echo "HTTPREPS STOPPED: $*" >&2; exit 3
}
PROBLEMS=()
problem() { PROBLEMS+=("$*"); }

# ---------------------------------------------------------------- the python helper (plan, patch, seed, count, manifest); one place for the cell table
read -r -d '' PYCODE <<'PY'
import json, os, re, sys

PIN9 = "a3a5d1245"
CELLS = {   # label: (lane, scale, backend, workload, strict, rows file kind)
    "l1tpc/tpch1/arcadedb_server/oltp": ("l1tpc", "tpch1", "arcadedb_server", "oltp", False, "runs"),
    "l1tpc/tpch1/arcadedb_server/oltp strict": ("l1tpc", "tpch1", "arcadedb_server", "oltp", True, "runs"),
    "l1tpc/tpch1/arcadedb_server/olap": ("l1tpc", "tpch1", "arcadedb_server", "olap", False, "runs"),
    "l3d/small/arcadedb_dense_server/search": ("l3d", "small", "arcadedb_dense_server", "search", False, "runs"),
    "l3d/small/arcadedb_dense_server/search multipass": ("l3d", "small", "arcadedb_dense_server", "search", False, "mp"),
}
K = list(CELLS)
STAGES = {   # (arm, pass) -> [(old stage id, labels)]; the ids are the catch-up's generated ones (catchup/work/plan-*.txt)
    ("jvm", 2): [("qV11", K[0:3]), ("qV12", K[3:5])],
    ("jvm", 3): [("qV19", K[0:3]), ("qV20", K[3:5])],
    ("native", 2): [("qN10", [K[0], K[2]]), ("qN11", K[3:5])],     # native oltp strict is the catch-up's strict stage (rep-state ...-native-strict.tsv)
    ("native", 3): [("qN17", [K[0], K[2]]), ("qN18", K[3:5])],
}
ARMS = ("jvm", "native")


def labels_of(arm, old, mp):
    for (a, _p), lst in STAGES.items():
        for sid, labs in lst:
            if a == arm and sid == old:
                return [x for x in labs if mp or not x.endswith(" multipass")]
    sys.exit(f"no stage {arm}/{old} in the table")


def new_id(old):
    return "qH" + old[1:]


def run_ids(label, rep):
    lane, scale, be, wl, strict, _k = CELLS[label]
    suf = "_dstrict" if strict else ""
    base = f"{lane}_{be}_{wl}"
    return f"{base}_{scale}_r{rep}{suf}", f"{base}_clientlean_{scale}_r{rep}{suf}"


def rows(path):
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def clean(rs, rid):
    return any(r.get("run_id") == rid and r.get("rc") == 0 and not r.get("error") and r.get("engine_commit") == PIN9 for r in rs)


def rows_path(resdir, kind):
    return os.path.join(resdir, f"runs_page_{PIN9}_2611.jsonl" if kind == "runs" else f"mp_rows_small_{PIN9}_2611.jsonl")


def check_rep(resdir, label, rep):
    """(ok, text): headline and lean row of the cell at this rep, both clean (rc 0, no error, engine_commit = the pin)."""
    rs = rows(rows_path(resdir, CELLS[label][5]))
    head, lean = run_ids(label, rep)
    miss = [n for n, rid in (("headline", head), ("lean", lean)) if not clean(rs, rid)]
    return (not miss), f"{label} rep {rep}: " + ("headline and lean rows clean" if not miss else "NOT clean: " + ", ".join(miss))


def cmd_plan(a):
    mp = a[0] == "1"
    passes = [int(x) for x in a[1].split()]
    for p in passes:
        for arm in ARMS:
            for sid, _labs in STAGES[(arm, p)]:
                labs = labels_of(arm, sid, mp)
                if labs:
                    print("\t".join([arm, str(p), sid, new_id(sid), ";".join(labs)]))
    return 0


def once(t, anchor, new, what):
    n = t.count(anchor)
    if n != 1:
        sys.exit(f"anchor for {what} found {n}x, expected 1: {anchor[:90]!r}")
    return t.replace(anchor, new)


def cmd_patch(a):
    src, dst, arm, old, mp = a[0], a[1], a[2], a[3], a[4] == "1"
    labs = labels_of(arm, old, mp)
    cell_labs = [x for x in labs if not x.endswith(" multipass")]
    mp_labs = [x for x in labs if x.endswith(" multipass")]
    nid = new_id(old)
    t = open(src).read()
    m = re.search(r"^_w0=\$SECONDS; while ! grep -qx \"(q[VN]\d\d) ALL-DONE\" \"\$S\"[^\n]*\n", t, re.M)
    if not m:
        sys.exit("no predecessor wait line")
    pred = m.group(1)
    t = once(t, f"ID={old}\n", f"ID={nid}\n", "ID")
    t = once(t, m.group(0), "", "wait line")
    t = once(t, f'say "$ID: {pred} finished, taking the machine"\n', 'say "$ID: HTTP-reps catch-up stage (stage-catchup-reps.sh sequences it)"\n', "wait say")
    t = once(t, "REPS=5   # fixed at generation (make_2611_stages --reps)\n",
             "REPS=3   # HTTP-reps catch-up: the live chain's REPS, so the runner command line is the live one (the catch-up stages were generated at 5)\n", "REPS")
    t = once(t, f"REPSTATE=$HOME/rep-state-2026-11-$PIN-{arm}.tsv\n",
             f"REPSTATE=$HOME/rep-state-2026-11-$PIN-{arm}-httpreps.tsv   # HTTP-reps catch-up: its own file; the live and the -pgwire rep-states are not read or written\n", "REPSTATE")

    def flt(labs_):
        return "|".join('"%s"' % x for x in labs_) if labs_ else '""'

    t = once(t, "  local dur=${7:-}\n",
             "  local dur=${7:-}\n  case \"$label\" in " + flt(cell_labs) + ") ;; *) return 0 ;; esac   # HTTP-reps catch-up: only the cells this file names\n", "run_cell filter")
    t = once(t, "  local label=$1 scale=$2 cap=$3 be=$4 wl=$5 drv=$6 outdir=$7 orf=$8 oreps=$9 oenv=${10}\n",
             "  local label=$1 scale=$2 cap=$3 be=$4 wl=$5 drv=$6 outdir=$7 orf=$8 oreps=$9 oenv=${10}\n  case \"$label\" in " + flt(mp_labs) + ") ;; *) return 0 ;; esac   # HTTP-reps catch-up: overlays only when asked for\n",
             "run_overlay filter")
    open(dst + ".new", "w").write(t)
    os.chmod(dst + ".new", 0o755)
    print(f"{dst}.new: {nid}, {len(cell_labs)} cell(s), {len(mp_labs)} overlay(s); predecessor wait on {pred} removed")
    return 0


def cmd_seed(a):
    arm, mp, livedir, rsfile = a[0], a[1] == "1", a[2], a[3]
    labs = []
    for (aa, _p), lst in STAGES.items():
        if aa == arm:
            for sid, ls in lst:
                for x in labels_of(arm, sid, mp):
                    if x not in labs:
                        labs.append(x)
    dry = rsfile == "-"    # "-": only prove rep 1 clean, read and write nothing (preflight, check)
    have = open(rsfile).read() if (not dry and os.path.exists(rsfile)) else ""
    if have and not have.endswith("\n"):
        sys.exit(f"{rsfile} has no final newline")
    bad = 0
    add = ""
    for x in labs:
        ok, text = check_rep(livedir, x, 1)
        print(("  ok   " if ok else "  FAIL ") + text)
        if not ok:
            bad += 1
            continue
        line = f"{x}\t1\tok\n"
        if line not in have:
            add += line
    if bad:
        return 4
    if dry:
        return 0
    open(rsfile + ".new", "w").write(have + add)
    print(f"{rsfile}.new: {len(have.splitlines())} existing line(s) + {len(add.splitlines())} seed line(s)")
    return 0


def cmd_count(a):
    arm, p, old, mp, resdir = a[0], int(a[1]), a[2], a[3] == "1", a[4]
    bad = 0
    for x in labels_of(arm, old, mp):
        ok, text = check_rep(resdir, x, p)
        print(("CELL ok   " if ok else "CELL FAIL ") + text)
        bad += 0 if ok else 1
    return 4 if bad else 0


def cmd_manifest(a):
    import glob
    res, stamp, pin = a[0], a[1], PIN9
    new = sorted((q for q in glob.glob(res + "/manifest-*.json") if os.path.getmtime(q) > os.path.getmtime(stamp)), key=os.path.getmtime)
    if not new:
        return 9
    env = json.load(open(new[0]))["runner_env"]
    want = {"BENCH_CPU_DMA_LATENCY_US": "10", "BENCH_INSTRUMENT": "2026-11", "BENCH_GRAPH_SOURCE": "ldbc", "ARCADEDB_ENGINE_COMMIT": pin, "BENCH_CPUSET": "0-11", "BENCH_HOST": "mini"}
    bad = [f"{k}={env.get(k)!r}, want {v!r}" for k, v in want.items() if env.get(k) != v]
    for k in ("BENCH_PRECELL_GATE_MAX_C", "BENCH_PRECELL_GATE_OK", "BENCH_DATA", "ARCADEDB_WHEEL", "ARCADEDB_SERVER_IMAGE"):
        if k not in env:
            bad.append(f"{k} missing")
    if "fourarm" not in env.get("ARCADEDB_WHEEL", "fourarm"):
        bad.append("ARCADEDB_WHEEL is not under a fourarm worktree")
    print(os.path.basename(new[0]), "OK" if not bad else "MISMATCH")
    for b in bad:
        print("  ", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit({"plan": cmd_plan, "patch": cmd_patch, "seed": cmd_seed, "count": cmd_count, "manifest": cmd_manifest}[sys.argv[1]](sys.argv[2:]))
PY
py() { python3 -I -c "$PYCODE" "$@"; }

# ---------------------------------------------------------------- helpers over processes and STATUS
procs() { ps -eo pid=,args= 2> /dev/null; }
post2_procs() {   # pids of the post2 waiter, driver or a post2 stage: cmdline fields, never a pattern over the whole line
  procs | awk -v me="$$" '$1 != me && $2 == "bash" && ($3 ~ /run_post2\.sh$/ || $3 ~ /post2_after_handover\.sh$/ || $3 ~ /(^|\/)qP[VN][0-9]+\.sh$/) {print $1}'
}
timed_stages() {  # any live stage script (bash q<letters><digits>.sh), as catchup_driver.sh no_timed_job
  procs | awk '$2 == "bash" && $3 ~ /(^|\/)q[A-Za-z]+[0-9]+\.sh$/ {print $1, $3}'
}
n_lines() { grep -c . "$1" 2> /dev/null || true; }
hold_line_no() { grep -n '\] RELAUNCH HOLD: .* present, qC49 waits' "$S" 2> /dev/null | tail -1 | cut -d: -f1; }
since_hold() { local ln; ln=$(hold_line_no); [ -n "$ln" ] && tail -n +"$ln" "$S"; }
post2_finished() {  # all three signals: done.list = ORDER.txt, no post2 process, and the two STATUS lines the driver and the waiter write at the end
  local no nd; no=$(n_lines "$POST2/ORDER.txt"); nd=$(n_lines "$POST2/done.list")
  [ "${no:-0}" -gt 0 ] && [ "${nd:-0}" = "$no" ] || return 1
  [ -z "$(post2_procs)" ] || return 1
  since_hold | grep -qF '] POST2 driver finished: every stage of ORDER.txt ran' || return 1
  since_hold | grep -qF '] POST2 WAITER rerun finished rc=0' || return 1
}
comparators_started() { since_hold | grep -qE '\] (RELAUNCH HOLD (released|EXPIRED): qC49 starts|qC49 RELAUNCH)'; }

# ---------------------------------------------------------------- preconditions (collected; check prints them, run and arm refuse on any)
preflight() {
  local arm w sha n f e d
  [ -e "$GO" ] || problem "no $GO: the go is a file only the user writes"
  [ -f "$PINS" ] || problem "no pins file $PINS"
  if [ -f "$PINS" ] && [ -f "$PINS_SHA" ]; then
    [ "$(sha256sum "$PINS" | cut -d' ' -f1)" = "$(cut -d' ' -f1 "$PINS_SHA")" ] || problem "$PINS changed since install ($PINS_SHA): a re-pin is a different measurement, tell the parent"
  else problem "no $PINS_SHA"; fi
  unset NATIVE_SERVER_EQUIV_SHAS
  # shellcheck disable=SC1090
  [ -f "$PINS" ] && . "$PINS"
  local ec=${ENGINE_COMMIT:-}
  [ "${ec:0:9}" = "$PIN9" ] || problem "pins: ENGINE_COMMIT=${ec:-unset} is not the pin $PIN9"
  [ "${RELEASE:-}" = 26.11.1 ] || problem "pins: RELEASE=${RELEASE:-unset}, this draft is for 26.11.1"
  if [ -n "${NATIVE_SERVER_EQUIV_SHAS:-}" ]; then
    for e in ${NATIVE_SERVER_EQUIV_SHAS//+/ }; do
      grep -qF "RESULT: ACCEPTED $RELEASE pin=$ENGINE_COMMIT equivalent=$e " "$LIVE_BASE/fourarm/ENGINE-COMMIT-EQUIV-$RELEASE.md" 2> /dev/null || problem "pins: equivalent $e is not ACCEPTED in ENGINE-COMMIT-EQUIV-$RELEASE.md"
    done
    NATIVE_SERVER_EQUIV_SHAS=${NATIVE_SERVER_EQUIV_SHAS//+/ }; export NATIVE_SERVER_EQUIV_SHAS
  fi
  for arm in jvm native; do
    d=$CWT/$arm
    [ "$(git -C "$d" rev-parse HEAD 2> /dev/null)" = "$HARNESS" ] || problem "worktree $d is not at the harness commit $HARNESS"
    [ -z "$(git -C "$d" status --porcelain --untracked-files=no 2> /dev/null)" ] || problem "worktree $d has tracked changes"
    if [ "$arm" = jvm ]; then w=${JVM_WHEEL_NAME:-}; sha=${JVM_WHEEL_SHA256:-}; else w=${NATIVE_WHEEL_NAME:-}; sha=${NATIVE_WHEEL_SHA256:-}; fi
    n=$(ls "$d"/bindings/python/dist/*.whl 2> /dev/null | wc -l)
    [ "$n" -eq 1 ] || problem "$d/bindings/python/dist holds $n wheels, exactly one is allowed"
    [ -f "$d/bindings/python/dist/$w" ] && [ "$(sha256sum "$d/bindings/python/dist/$w" | cut -d' ' -f1)" = "$sha" ] || problem "$d/bindings/python/dist/$w is missing or is not the pinned sha256"
    [ -d "$HOME/engine-builds/fourarm-$arm" ] || problem "no $HOME/engine-builds/fourarm-$arm (C25_WORK, never the October jars)"
    for f in $(py plan "$MP" "$PASSES" | awk -F'\t' -v a="$arm" '$1 == a {print $4}'); do
      [ -f "$WORK/run/$arm/$f.sh" ] || problem "derived stage $WORK/run/$arm/$f.sh missing (run gen)"
      [ -f "$WORK/run/$arm/$f.sh" ] && { bash -n "$WORK/run/$arm/$f.sh" 2> /dev/null || problem "derived stage $f.sh fails bash -n"; }
    done
    [ -f "$RSDIR/rep-state-2026-11-$PIN9-$arm-httpreps.tsv" ] || problem "no seeded $RSDIR/rep-state-2026-11-$PIN9-$arm-httpreps.tsv (run gen)"
    py seed "$arm" "$MP" "$LWT/$arm/benchmarks/experiments/results" - > /dev/null 2>&1 || problem "rep 1 of a $arm cell is not clean in the live rows of $LWT/$arm"
  done
  docker image inspect "arcadedb-c25:$PIN9" > /dev/null 2>&1 || problem "no server image arcadedb-c25:$PIN9"
  [ -n "${NATIVE_IMAGE_DIGEST:-}" ] && { docker image inspect "arcadedata/arcadedb@${NATIVE_IMAGE_DIGEST}" > /dev/null 2>&1 || problem "no native server image arcadedata/arcadedb@${NATIVE_IMAGE_DIGEST}"; }
  [ -f "$HOME/conf/go-arcadedb-2611" ] || problem "no $HOME/conf/go-arcadedb-2611"
  [ "${SKIP_TIMED:-0}" = 1 ] || [ -z "$(timed_stages)" ] || problem "another stage is alive: $(timed_stages | tr '\n' ' ')"   # arm skips it on its first pass: post2 stages are alive then
  local ln t0
  ln=$(hold_line_no)
  if [ -n "$ln" ]; then
    t0=$(date -d "$(sed -n "${ln}p" "$S" | sed -E 's/^\[([^]]+)\].*/\1/')" +%s 2> /dev/null) || t0=""
    HOLD_DL=$(( ${t0:-0} + HOLD_MAX_S ))
    [ -n "$t0" ] && [ $(( $(date +%s) + EST_S )) -lt "$HOLD_DL" ] || problem "the relaunch hold expires at $(date -d "@$HOLD_DL" -Is 2> /dev/null) by its own deadline: not enough margin for ${EST_S} s (move it or cut the passes)"
  else problem "no RELAUNCH HOLD line in STATUS: nothing keeps the comparators waiting"; fi
}
print_problems() { local x; for x in "${PROBLEMS[@]:-}"; do [ -z "$x" ] || echo "  PROBLEM: $x"; done; }

# ---------------------------------------------------------------- gen: derived stages and seeded rep-state files (no timed work)
gen() {
  local arm p old new labs f d rs n bak
  mkdir -p "$WORK/run/jvm" "$WORK/run/native" || { echo "cannot create $WORK" >&2; exit 2; }
  py plan "$MP" "$PASSES" > "$WORK/plan.tsv.new" && mv "$WORK/plan.tsv.new" "$WORK/plan.tsv" || { echo "plan failed" >&2; exit 2; }
  while IFS=$'\t' read -r arm p old new labs; do
    f=$SRC/$arm/$old.sh; d=$WORK/run/$arm/$new.sh
    [ -f "$f" ] || { echo "no source stage $f" >&2; exit 2; }
    [ "$(grep -c "^PASS=$p " "$f")" = 1 ] || { echo "$f is not pass $p" >&2; exit 2; }
    py patch "$f" "$d" "$arm" "$old" "$MP" || { rm -f "$d.new"; echo "patch of $f failed (anchors)" >&2; exit 2; }
    bash -n "$d.new" || { rm -f "$d.new"; echo "bash -n failed on $d.new" >&2; exit 2; }
    [ "$(grep -c "^ID=$new\$" "$d.new")" = 1 ] && [ "$(grep -c -- "-$arm-httpreps.tsv" "$d.new")" = 1 ] && [ "$(grep -c '^REPS=3 ' "$d.new")" = 1 ] || { rm -f "$d.new"; echo "post-patch check failed on $d.new" >&2; exit 2; }
    mv "$d.new" "$d"
  done < "$WORK/plan.tsv"
  for arm in jvm native; do
    rs=$RSDIR/rep-state-2026-11-$PIN9-$arm-httpreps.tsv
    py seed "$arm" "$MP" "$LWT/$arm/benchmarks/experiments/results" "$rs" || { rm -f "$rs.new"; echo "seed of $arm refused: rep 1 is not clean in the live rows" >&2; exit 4; }
    if [ -f "$rs" ]; then bak=$rs.bak-$(date +%Y%m%d); [ -e "$bak" ] || cp -p "$rs" "$bak" || exit 2; fi
    n=$(wc -l < "$rs.new"); [ "$n" -ge 1 ] || { echo "empty $rs.new" >&2; exit 2; }
    mv "$rs.new" "$rs"
  done
  say "gen: derived stages in $WORK/run, rep-state files seeded (multipass=$MP, passes $PASSES)"
  echo "gen done: $(wc -l < "$WORK/plan.tsv") stage(s), see $WORK/plan.tsv"
}

# ---------------------------------------------------------------- run: the stages, rep-major (pass 2 jvm, native; pass 3 jvm, native)
run_stage() {  # <arm> <pass> <old id> <new id>
  local arm=$1 p=$2 old=$3 new=$4 f off stamp lines res rc
  f=$WORK/run/$arm/$new.sh; res=$CWT/$arm/benchmarks/experiments/results
  grep -qxF "$arm/$new" "$DONE" 2> /dev/null && { say "stage $new ($arm) already done (done.list), skipped"; return 0; }
  [ -e "$GO" ] || stopx "$GO removed before $new"
  [ ! -e "$CANCEL" ] || stopx "$CANCEL present before $new"
  [ -z "$(timed_stages)" ] || stopx "another stage is alive before $new: $(timed_stages | tr '\n' ' ')"
  say "stage $new ($arm, pass $p, from $old) start"
  off=$(wc -l < "$S"); stamp=$(mktemp "$WORK/stamp.XXXXXX")
  C25_WORK=$HOME/engine-builds/fourarm-$arm BENCH_CPU_DMA_LATENCY_US=10 bash "$f" >> "$WORK/$new.out" 2>&1 < /dev/null
  lines=$(tail -n +"$((off + 1))" "$S")
  grep -qE "\] $new (ABORT|NOSTART)" <<< "$lines" && stopx "$new aborted (see STATUS)"
  grep -qxE "(\[[^]]*\] )?$new ALL-DONE" <<< "$lines" || stopx "$new left no ALL-DONE marker"
  grep -qE "^PAIR VERIFIED $PIN9 .*repo=$CWT/$arm " <<< "$lines" || stopx "$new left no PAIR VERIFIED line for $CWT/$arm at $PIN9"
  grep -qE "\] $new: .* rep $p failed" <<< "$lines" && stopx "$new: a cell reports rep $p failed (see STATUS)"
  py manifest "$res" "$stamp" > "$WORK/manifest-$arm.txt" 2>&1; rc=$?
  if [ "$rc" = 1 ]; then stopx "runner_env of the first $arm manifest is wrong: $(tr '\n' ' ' < "$WORK/manifest-$arm.txt")"; fi
  [ "$rc" = 0 ] && say "$new: first manifest runner_env OK ($(head -1 "$WORK/manifest-$arm.txt"))"
  rm -f "$stamp"
  py count "$arm" "$p" "$old" "$MP" "$res" > "$WORK/count-$new.txt" 2>&1; rc=$?
  while IFS= read -r x; do say "count $new: $x"; done < "$WORK/count-$new.txt"
  [ "$rc" = 0 ] || stopx "$new: a planned cell has no clean headline and lean row at rep $p (rc $rc)"
  echo "$arm/$new" >> "$DONE"
  say "stage $new ($arm) done"
}

run_all() {
  local arm p old new labs
  touch "$DONE"
  while IFS=$'\t' read -r arm p old new labs; do
    run_stage "$arm" "$p" "$old" "$new"
  done < "$WORK/plan.tsv"
}

take_hold() {   # re-create POST2.hold at once; the hold-loop of seq_relaunch49.sh polls every 60 s, so a window of a fraction of a second is a ~1 percent chance
  touch "$HOLD" || return 1
  date -Is > "$BASE/.hold-taken"
  sleep 1
  comparators_started && return 2
  since_hold | grep -qF '] POST2 WAITER rerun finished rc=0' || return 3
  return 0
}

release_hold() {
  if [ -e "$BASE/.hold-taken" ]; then rm -f "$HOLD" "$BASE/.hold-taken"; say "hold released: the comparators start from qC49"
  elif [ -e "$HOLD" ]; then say "POST2.hold is present and was not created here: left in place, remove it yourself when the rows are checked"; fi
  return 0
}

# ================================================================ main
case "$MODE" in
check)
  echo "HTTPREPS check (read-only), multipass=$MP, passes $PASSES"
  preflight
  post2_finished && echo "  post2 rerun: finished" || echo "  post2 rerun: NOT finished or not provable (done.list $(n_lines "$POST2/done.list") of $(n_lines "$POST2/ORDER.txt"); processes: $(post2_procs | tr '\n' ' '))"
  comparators_started && echo "  comparators: STARTED after the hold (nothing may run beside qC49)" || echo "  comparators: not started"
  echo "plan (arm, pass, source stage, derived stage, labels):"; py plan "$MP" "$PASSES" | sed 's/^/  /'
  print_problems
  [ "${#PROBLEMS[@]}" -eq 0 ] && echo "check: no problem" || echo "check: ${#PROBLEMS[@]} problem(s)"
  exit 0 ;;
gen)
  PROBLEMS=()
  gen; exit 0 ;;
run|arm)
  [ -e "$GO" ] || refuse "no $GO: the go is a file only the user writes"
  mkdir -p "$BASE" || exit 2
  exec 9> "$BASE/.httpreps.lock"; flock -n 9 || refuse "another stage-catchup-reps.sh holds $BASE/.httpreps.lock"
  [ ! -e "$BASE/.run-started" ] || refuse "started once already ($BASE/.run-started); remove it only on purpose"
  [ -f "$WORK/plan.tsv" ] || refuse "no $WORK/plan.tsv: run gen first"
  rm -f "$CANCEL"
  if [ "$MODE" = arm ]; then
    SKIP_TIMED=1 preflight; print_problems
    [ "${#PROBLEMS[@]}" -eq 0 ] || refuse "preconditions failed (${#PROBLEMS[@]}); run check"
    say "armed: waits for the post2 rerun to end, takes POST2.hold over so the comparators wait, then runs $(wc -l < "$WORK/plan.tsv") stage(s); multipass=$MP; gives up at $(date -d "@$(( HOLD_DL - EST_S ))" -Is)"
    if ! post2_finished; then
      while :; do   # a waiter needs a deadline: the relaunch hold's own expiry minus the estimate
        [ ! -e "$CANCEL" ] || { say "CANCELLED: nothing started, nothing taken"; exit 0; }
        [ -e "$GO" ] || { say "NOSTART: $GO removed while waiting"; exit 0; }
        [ "$(date +%s)" -lt $(( HOLD_DL - EST_S )) ] || { say "EXPIRED: the post2 rerun did not end in time; nothing started, nothing taken"; exit 1; }
        [ -e "$HOLD" ] || break
        no=$(n_lines "$POST2/ORDER.txt"); nd=$(n_lines "$POST2/done.list")
        if [ "${no:-0}" -gt 0 ] && [ "${nd:-0}" -ge $(( no - 1 )) ]; then sleep 0.2   # the last post2 stage runs: the waiter removes the hold within milliseconds of its end
        else sleep 30; fi
      done
      take_hold; rc=$?
      case "$rc" in
        0) say "hold taken over after the post2 rerun" ;;
        2) rm -f "$BASE/.hold-taken"; say "LOST THE HOLD RACE: the comparators started (a qC49 line after the hold); nothing was run, the parent decides"; exit 5 ;;
        *) rm -f "$HOLD" "$BASE/.hold-taken"; say "the hold went away but the post2 waiter did not report rc=0 (cancelled, expired or failed): nothing was run, the parent decides"; exit 6 ;;
      esac
    fi
  fi
  post2_finished || refuse "the post2 rerun is not finished (done.list $(n_lines "$POST2/done.list") of $(n_lines "$POST2/ORDER.txt"), processes: $(post2_procs | tr '\n' ' '))"
  if [ ! -e "$BASE/.hold-taken" ]; then   # run mode, or arm that found post2 already finished
    comparators_started && refuse "the comparators started after the hold: nothing runs beside qC49"
    if [ ! -e "$HOLD" ]; then take_hold; rc=$?; [ "$rc" = 0 ] || { rm -f "$HOLD" "$BASE/.hold-taken"; refuse "could not take the hold (rc $rc)"; }; fi
  fi
  PROBLEMS=(); preflight
  if [ "${#PROBLEMS[@]}" -ne 0 ]; then print_problems; [ -e "$BASE/.hold-taken" ] && say "hold KEPT: preconditions failed, the parent decides (its own deadline frees it)"; refuse "preconditions failed after the post2 rerun (${#PROBLEMS[@]})"; fi
  date -Is > "$BASE/.run-started"
  unset FOURARM_CLIENTS    # the twin-only switch of the catch-up template must not reach these stages
  export BENCH_CPU_DMA_LATENCY_US=10
  say "start: $(wc -l < "$WORK/plan.tsv") stage(s) from $WORK/plan.tsv, harness $HARNESS, pin $PIN9, rows in $CWT/{jvm,native}/benchmarks/experiments/results"
  run_all
  say "finished: reps $PASSES of the HTTP series are in the catch-up rows; land them with land_stage.py (both catch-up directories)"
  release_hold
  exit 0 ;;
esac
