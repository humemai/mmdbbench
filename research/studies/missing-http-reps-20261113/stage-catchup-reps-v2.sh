#!/usr/bin/env bash
# stage-catchup-reps-v2.sh (2026-11-13, OPEN-ITEMS row 158)  DRAFT.  NOT INSTALLED.  NOT RUN ANYWHERE.  Only `bash -n` and laptop smokes were done.
# v2 of stage-catchup-reps.sh: the new stages run INSIDE the post2 driver (run_post2.sh), as APPENDED lines of post2/ORDER.txt and NEW stage files post2/<arm>/<id>.sh,
# instead of `arm` re-creating POST2.hold after the post2 waiter removed it (that was a race with seq_relaunch49.sh). Nothing about the hold is touched here: the waiter
# (post2_after_handover.sh) removes POST2.hold only when the driver ends with rc 0, so the comparators start only after the last appended item. v1 is unchanged.
#
# WHY THE APPEND WORKS (PLAN.md section 9): run_post2.sh is `while IFS=$'\t' read -r item pass mode n ... done < "$HERE/ORDER.txt"` and the stage runs as `bash "$HERE/$item.sh"`.
# bash 5.3.9 (the mini) reads the redirected regular file line by line and leaves the offset right after the line it took (read from /proc/<driver>/fdinfo/0: pos 345
# = the 14 lines of qPV00..qPV13, nothing read ahead), so a line appended while a stage runs is read after that stage, also when it is appended during the LAST stage.
# A line appended after the loop reached EOF is never read (the driver has already written `POST2 driver finished` and the waiter removes the hold): `append` therefore
# refuses unless a post2 stage is running right now. The driver needs from an item: the file post2/<build>/<id>.sh, a `] <id> finished` line in the last 200 STATUS lines,
# then it writes `<build>/<id>` to done.list; a missing line stops the driver at that item (rc 4, `POST2 STOPPED`), the waiter KEEPS the hold and the parent decides.
#
# WHAT CHANGES IN THE DERIVED STAGE (v1 had the same, plus): its header and ID are the new id (the Tower collector reads `# <id>. ` and wants it to name the file), `exec < /dev/null`
# (the driver gives every stage ORDER.txt as stdin: a stage that read it would eat the next items), C25_WORK and, for native, NATIVE_SERVER_EQUIV_SHAS exported by the stage
# itself (the post2 driver's environment has neither; the catch-up driver exported them), a NOSTART guard on ~/HTTPREPS.go, and a row check before `finished`: when a planned cell has
# no clean headline and lean row at its rep the stage ABORTs without a `finished` line, so the driver stops and the hold stays (the driver alone accepts a stage whose cells failed).
#
# NEEDS FROM THE USER'S GO (a session never writes any of these):
#   1. the FILE ~/HTTPREPS.go (append refuses without it; each derived stage starts only while it exists; removing it stops the driver at the next item, hold kept);
#   2. an explicit yes to APPEND to post2/ORDER.txt (the post2 go, ~/POST2.go, covered the 44 items, not these), and the decisions of PLAN.md sections 2 and 7 (the PG-wire twin
#      duplicates with `--clients all`, HTTPREPS_MULTIPASS=0 or 1, the harness defe8f18ac for reps 2 and 3).
#
# ORDER THE OWNER WOULD RUN IT (on the mini, after copying this file to ~/stages-2611c/httpreps/; nothing here is started by a session):
#   1. bash stage-catchup-reps-v2.sh check    read-only; prints every precondition and the plan; writes nothing, not even STATUS lines.
#   2. bash stage-catchup-reps-v2.sh gen      writes ONLY $BASE/work (derived stages, httpreps_helper.py, plan), the two -httpreps rep-state files (a .bak-<date> first when one
#                                             exists) and one STATUS line; it proves rep 1 clean in the live rows first. Read the derived stages (diff against the sources).
#   3. the user writes ~/HTTPREPS.go
#   4. bash stage-catchup-reps-v2.sh append   WHILE a post2 stage runs: copies the derived stages to post2/<arm>/ as NEW files (refuses when one exists), then ONE `printf >>` of
#                                             eight lines to ORDER.txt (append only, never an in-place edit), then re-reads ORDER.txt. Items: <arm>/qHV11 TAB 2 TAB http-reps TAB n.
#   5. bash stage-catchup-reps-v2.sh verify   read-only, after the driver has finished: done.list has the items and the catch-up rows hold the clean headline and lean rows.
#   6. land the rows (land_stage.py with both catch-up directories); not this script's job.
#
# REFUSALS (append): no ~/HTTPREPS.go; no post2 driver or no running post2 stage in ps (the EOF race above); the post2 run already finished; ORDER.txt not newline-terminated; an item or a
# stage file of ours already exists; the live pins changed since install; a worktree not at the harness commit or with tracked changes; not exactly the pinned wheel in dist/; a missing
# image; a derived stage failing bash -n; a missing seed line; the relaunch hold's own 48 h deadline too close for the 10 h estimate. It never edits a file in place (FILE.new, a check, mv;
# ORDER.txt is only appended to) and never kills a process.
set -u
export PATH="$HOME/.local/bin:$PATH"

MODE=${1:-}
case "$MODE" in check|gen|append|verify) ;; *) echo "usage: stage-catchup-reps-v2.sh check|gen|append|verify" >&2; exit 64 ;; esac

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
ORDER=$POST2/ORDER.txt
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
    src, dst, arm, old, mp, base, equiv = a[0], a[1], a[2], a[3], a[4] == "1", a[5], a[6]
    labs = labels_of(arm, old, mp)
    cell_labs = [x for x in labs if not x.endswith(" multipass")]
    mp_labs = [x for x in labs if x.endswith(" multipass")]
    nid = new_id(old)
    t = open(src).read()
    m = re.search(r"^_w0=\$SECONDS; while ! grep -qx \"(q[VN]\d\d) ALL-DONE\" \"\$S\"[^\n]*\n", t, re.M)
    if not m:
        sys.exit("no predecessor wait line")
    pred = m.group(1)
    extra = ("exec < /dev/null   # HTTP-reps (v2): the post2 driver gives every stage ORDER.txt as stdin; a read here would eat the next items\n"
             f"export C25_WORK=$HOME/engine-builds/fourarm-{arm}   # the post2 driver's environment lacks it; never the default (the October pair's jars)\n")
    if arm == "native":
        if not re.fullmatch(r"[0-9a-f]{40}( [0-9a-f]{40})*", equiv):
            sys.exit("native stage: no NATIVE_SERVER_EQUIV_SHAS (40-hex, space separated): verify_native_server_image.sh needs it and the post2 driver does not export it")
        extra += f'export NATIVE_SERVER_EQUIV_SHAS="{equiv}"   # from the live pins (equivalence doc ACCEPTED), as catchup_driver.sh exported it\n'
    t = once(t, f"# {old}. ", f"# {nid}. ", "header id")
    t = once(t, f"ID={old}\n", f"ID={nid}\n" + extra, "ID")
    t = once(t, m.group(0), "", "wait line")
    t = once(t, f'say "$ID: {pred} finished, taking the machine"\n',
             '[ -e "$HOME/HTTPREPS.go" ] || { say "$ID NOSTART: no $HOME/HTTPREPS.go (the user\'s go for the HTTP reps)"; exit 0; }\n'
             'say "$ID: HTTP-reps stage, run by the post2 driver"\n', "wait say")
    t = once(t, 'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n',
             f'python3 -I "{base}/work/httpreps_helper.py" count {arm} "$PASS" {old} {"1" if mp else "0"} "$R/results" >> "$S" 2>&1 || '
             '{ say "$ID ABORT: a planned cell has no clean headline and lean row at rep $PASS (no finished line: the driver stops, the hold stays)"; exit 1; }\n'
             'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n', "row check before finished")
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
    print(f"{dst}.new: {nid}, {len(cell_labs)} cell(s), {len(mp_labs)} overlay(s); predecessor wait on {pred} replaced by the go guard")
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
  unset NATIVE_SERVER_EQUIV_SHAS
  # shellcheck disable=SC1090
  [ -f "$PINS" ] && . "$PINS"
  EQ=${HTTPREPS_EQUIV_SHAS:-${NATIVE_SERVER_EQUIV_SHAS:-}}; EQ=${EQ//+/ }
  printf '%s\n' "$PYCODE" > "$WORK/httpreps_helper.py.new" && python3 -I -c 'import sys; compile(open(sys.argv[1]).read(), "httpreps_helper", "exec")' "$WORK/httpreps_helper.py.new" \
    && mv "$WORK/httpreps_helper.py.new" "$WORK/httpreps_helper.py" || { echo "helper write failed" >&2; exit 2; }
  py plan "$MP" "$PASSES" > "$WORK/plan.tsv.new" && mv "$WORK/plan.tsv.new" "$WORK/plan.tsv" || { echo "plan failed" >&2; exit 2; }
  while IFS=$'\t' read -r arm p old new labs; do
    f=$SRC/$arm/$old.sh; d=$WORK/run/$arm/$new.sh
    [ -f "$f" ] || { echo "no source stage $f" >&2; exit 2; }
    [ "$(grep -c "^PASS=$p " "$f")" = 1 ] || { echo "$f is not pass $p" >&2; exit 2; }
    py patch "$f" "$d" "$arm" "$old" "$MP" "$BASE" "$EQ" || { rm -f "$d.new"; echo "patch of $f failed (anchors)" >&2; exit 2; }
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

# ---------------------------------------------------------------- append: new stage files and ONE appended block of ORDER.txt
do_append() {
  local arm p old new labs k block f d
  [ -f "$WORK/httpreps_helper.py" ] || refuse "no $WORK/httpreps_helper.py: run gen first"
  [ -n "$(procs | awk '$2 == "bash" && $3 ~ /run_post2\.sh$/ {print $1}')" ] || refuse "no post2 driver (bash .../run_post2.sh) is alive: nothing to append to"
  [ -n "$(procs | awk '$2 == "bash" && $3 ~ /(^|\/)qP[VN][0-9]+\.sh$/ {print $1}')" ] || refuse "no post2 stage is running now: the driver may reach EOF of ORDER.txt within milliseconds, and a line appended after that is never read"
  post2_finished && refuse "the post2 rerun has finished"
  [ "$(tail -c 1 "$ORDER" | od -An -c | tr -d ' ')" = '\n' ] || refuse "$ORDER does not end with a newline: an appended line would glue to the last one"
  block=""
  while IFS=$'\t' read -r arm p old new labs; do
    k=$(awk -F';' '{print NF}' <<< "$labs")
    grep -qxF "$arm/$new" "$POST2/done.list" 2> /dev/null && refuse "$arm/$new is already in done.list"
    cut -f1 "$ORDER" | grep -qxF "$arm/$new" && refuse "$arm/$new is already in $ORDER"
    [ ! -e "$POST2/$arm/$new.sh" ] || refuse "$POST2/$arm/$new.sh exists already (a new file or nothing)"
    [ -f "$WORK/run/$arm/$new.sh" ] || refuse "no derived stage $WORK/run/$arm/$new.sh"
    block+="$arm/$new${TAB}$p${TAB}http-reps${TAB}$k"$'\n'
  done < "$WORK/plan.tsv"
  while IFS=$'\t' read -r arm p old new labs; do   # all or nothing: every .new is made and checked before one is moved into place
    f=$WORK/run/$arm/$new.sh; d=$POST2/$arm/$new.sh
    [ -d "$POST2/$arm" ] || { rm -f "$POST2"/*/qH*.sh.new; refuse "no directory $POST2/$arm"; }
    cp "$f" "$d.new" && chmod 755 "$d.new" && bash -n "$d.new" && cmp -s "$f" "$d.new" || { rm -f "$POST2"/*/qH*.sh.new; refuse "could not prepare $d.new (nothing installed, nothing appended)"; }
  done < "$WORK/plan.tsv"
  while IFS=$'\t' read -r arm p old new labs; do mv "$POST2/$arm/$new.sh.new" "$POST2/$arm/$new.sh" || stopx "mv of $new.sh failed midway: remove the qH* files it listed before a new try"; done < "$WORK/plan.tsv"
  printf '%s' "$block" >> "$ORDER" || stopx "append to $ORDER failed"           # ONE write of a few hundred bytes, O_APPEND: a reader sees none of it or all of it
  [ "$(tail -c "${#block}" "$ORDER")" = "${block%$'\n'}" ] || say "WARNING: the tail of $ORDER is not the appended block (someone else wrote to it?)"
  date -Is > "$BASE/.appended"
  say "appended $(wc -l < "$WORK/plan.tsv") item(s) to $ORDER; the post2 driver runs them after its last item; the waiter removes POST2.hold only when the driver ends rc 0; ~/HTTPREPS.go must exist until then"
  echo "append done: $(wc -l < "$WORK/plan.tsv") item(s); watch STATUS for 'POST2 driver: <arm>/qH...'"
}

do_verify() {
  local arm p old new labs bad=0 res
  while IFS=$'\t' read -r arm p old new labs; do
    res=$CWT/$arm/benchmarks/experiments/results
    grep -qxF "$arm/$new" "$POST2/done.list" 2> /dev/null && echo "done.list: $arm/$new" || { echo "NOT in done.list: $arm/$new"; bad=1; }
    py count "$arm" "$p" "$old" "$MP" "$res" || bad=1
  done < "$WORK/plan.tsv"
  [ "$bad" = 0 ] && echo "verify: every item is in done.list and every planned cell has its clean headline and lean row" || echo "verify: PROBLEM (see above)"
  return "$bad"
}

# ================================================================ main
case "$MODE" in
check)
  echo "HTTPREPS v2 check (read-only), multipass=$MP, passes $PASSES"
  SKIP_TIMED=1 preflight
  post2_finished && echo "  post2 rerun: finished" || echo "  post2 rerun: not finished (done.list $(n_lines "$POST2/done.list") of $(n_lines "$ORDER"); post2 pids: $(post2_procs | tr '\n' ' '))"
  echo "  a post2 stage runs now (append needs one): $([ -n "$(procs | awk '$2 == "bash" && $3 ~ /(^|\/)qP[VN][0-9]+\.sh$/ {print $1}')" ] && echo yes || echo NO)"
  echo "plan (arm, pass, source stage, derived stage, labels):"; py plan "$MP" "$PASSES" | sed 's/^/  /'
  print_problems
  [ "${#PROBLEMS[@]}" -eq 0 ] && echo "check: no problem" || echo "check: ${#PROBLEMS[@]} problem(s)"
  exit 0 ;;
gen)
  PROBLEMS=()
  gen; exit 0 ;;
append)
  [ -e "$GO" ] || refuse "no $GO: the go is a file only the user writes"
  mkdir -p "$BASE" || exit 2
  exec 9> "$BASE/.httpreps.lock"; flock -n 9 || refuse "another stage-catchup-reps-v2.sh holds $BASE/.httpreps.lock"
  [ ! -e "$BASE/.appended" ] || refuse "appended once already ($BASE/.appended); remove it only on purpose"
  [ -f "$WORK/plan.tsv" ] || refuse "no $WORK/plan.tsv: run gen first"
  if [ "${HTTPREPS_TEST_NO_PREFLIGHT:-}" = 1 ]; then say "TEST HOOK: preflight skipped (laptop tests only, never set on the mini)"
  else SKIP_TIMED=1 preflight; print_problems
    [ "${#PROBLEMS[@]}" -eq 0 ] || refuse "preconditions failed (${#PROBLEMS[@]}); run check"
  fi
  do_append
  exit 0 ;;
verify)
  [ -f "$WORK/plan.tsv" ] || { echo "no $WORK/plan.tsv" >&2; exit 2; }
  do_verify; exit $? ;;
esac
