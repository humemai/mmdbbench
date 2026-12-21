#!/usr/bin/env bash
# finish_round3.sh: the l3d landing once the lean rows of the served ArcadeDB arm exist on the mini. Three modes, nothing runs by itself:
# PG+AGE sf10 OLTP rows (the two owed cells of roster_pending.json) ride in the same landing: --pgage-rows FILE:PIN:SHA256 (or env PGAGE_ROWS), refused on a sha mismatch; --run needs BOTH the PG+AGE DONE marker and the lean finished
# line (--allow-no-pgage waives only the first); with the rows, the landing branch also empties experiments/roster_pending.json and the PR body says so.
#   bash finish_round3.sh --plan      read-only: is the lean rerun done (done.list shows qLN03), do the lean directories on the mini hold what is expected, what would run
#   bash finish_round3.sh --run       scp COPIES of the three lean directories (checked by sha256 against the mini), rehearse the whole landing on copies (land_round3.sh), and, only when it ends
#                                      REHEARSAL PASSED, stage the promotion locally: the PAPER notes folder (commit in the notes repo, never pushed), the mmdbbench landing branch,
#                                      the humem.ai payload branch (local commits), and the release bundle (written, NOT uploaded)
#   bash finish_round3.sh --promote   after --run passed and the parent has read SUMMARY.md: push the two branches and open DRAFT PRs. It never creates the release (publish_results_asset.py --publish).
# THE BASE is the corrected round 2 result (mmdbbench #91: GAV-on rows, post3 and CrateDB OLTP rows; the live page), checked by sha256 against its manifest and its payload against
# the live page; the landing overlays ONLY the l3d rows (each source file is cut to the lane before the four-arm merge, so its gates never see the live and catch-up files of other lanes).
# Mini access is read-only (ssh: ls, grep, wc, sha256sum, head; scp copies). TOOLS_REF defaults to origin/main of humemai/mmdbbench: merge the open fix PRs of the l3d landing first (or set TOOLS_REF).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
MODE=${1:---plan}; [ $# -gt 0 ] && shift
# the PG+AGE sf10 OLTP rows (research/pgage-sf10-oltp-20261114 on the mini) ride in the same landing: --pgage-rows FILE:PIN:SHA256 (env PGAGE_ROWS) names the rows file (copied from the mini by scp, never read in place),
# the pin and the sha256 the parent read from `stage-pgage-sf10.sh verify` ("landing input: --rows ..."); a mismatch refuses. --allow-no-pgage lands without them (the two cells stay pending, roster_pending.json is kept).
PGAGE_SPEC=${PGAGE_ROWS:-}; ALLOW_NO_PGAGE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --pgage-rows) PGAGE_SPEC=${2:?--pgage-rows needs FILE:PIN:SHA256}; shift ;;
    --allow-no-pgage) ALLOW_NO_PGAGE=1 ;;
    *) echo "finish_round3: unknown argument $1 (usage: --plan|--run|--promote [--pgage-rows FILE:PIN:SHA256] [--allow-no-pgage])" >&2; exit 2 ;;
  esac; shift
done
B=$BUILD_SCRATCH; R=$B/l3d-landing-rehearsal-20261114; DAY=${LANDING_DAY:-$(date +%F)}; OUT=$B/landing3-final-$DAY; LEAN=$R/lean-$DAY
TOOLS_REPO=$REPOS/humemai/dbbench; TOOLS_REF=${TOOLS_REF:-origin/main}; SITE_REPO=$REPOS/humemai/humem.ai
NOTES=$REPOS/humemai/arcadedb/.notes; PAPER=${PAPER_NOTES:?set PAPER_NOTES to the private paper notes folder}; BN=$REPOS/humemai/arcadedb-embedded-python/.notes
B2=$B/landing2-final5b-20261115; BASE_RESULTS=$B2/harness/benchmarks/experiments/results; BASE_MANIFEST=$B2/verify/manifest.json
RD=$R/l3d-rows-$DAY
PGDIR='~/stages-2611c/pgagesf10'; PGRES='~/comprerun-wt/benchmarks/experiments/results'; PGNAME=runs_page_e85469273_2611_pgagesf10.jsonl; PGPIN=e85469273; PG=$R/pgage-$DAY
PG_LOCAL=""; PG_SHA=""; PGSHA_MINI=""; PGSUM=""
LANDED_PG=l3d,multimodel,durability,l2   # tables the PG+AGE rows may change besides the dense ones (l2 = the graph tables)
PIN=a3a5d1245; ARMS=fp32,arcsrv,arango,duckvss,ladybug,mongo,pgvector,qdrant,redis,sqlitevec
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
die() { echo "finish_round3: $*" >&2; exit 2; }
M() { ssh -o BatchMode=yes mini "$@"; }
LWT='~/leanov-wt'; RES='benchmarks/experiments/results'
dirs=("jvm:dense_mp5_${PIN}_2611:3" "jvm:dense_mp5_small_${PIN}_2611:3" "native:dense_mp5_small_${PIN}_2611:3")

base_check() {
  echo "== base of the landing: the corrected round 2 result (mmdbbench #91: GAV-on, post3 and CrateDB OLTP rows), against its manifest and the live page"
  [ -f "$BASE_RESULTS/runs.jsonl" ] && [ -f "$BASE_MANIFEST" ] || { echo "NO BASE: $BASE_RESULTS/runs.jsonl or $BASE_MANIFEST is missing"; return 1; }
  git -C "$SITE_REPO" fetch -q --no-tags origin 2> /dev/null || true
  uv run --no-project python -I - "$BASE_RESULTS/runs.jsonl" "$BASE_MANIFEST" "$SITE_REPO" "$B2" << 'PY'
import hashlib, json, subprocess, sys
rows, man, site, b2 = sys.argv[1:5]
f = json.load(open(man))["files"]
sha = hashlib.sha256(open(rows, "rb").read()).hexdigest()
live = hashlib.sha256(subprocess.run(["git", "-C", site, "show", "origin/main:src/data/dbbench-benchmarks.json"], capture_output=True).stdout).hexdigest()
n = sum(1 for _ in open(rows))
ok = sha == f["rows"]["sha256"] and f["payload"]["sha256"] == live
print(f"  base {b2}: runs.jsonl {n} rows, sha256 {sha[:12]} {'= its manifest' if sha == f['rows']['sha256'] else 'DIFFERS FROM ITS MANIFEST ' + f['rows']['sha256'][:12]}")
print(f"  base payload (manifest) {f['payload']['sha256'][:12]} {'= the live page' if f['payload']['sha256'] == live else 'DIFFERS FROM THE LIVE PAGE ' + live[:12]} (humem.ai origin/main)")
sys.exit(0 if ok else 1)
PY
}

pgage_parse() {  # --pgage-rows FILE:PIN:SHA256 -> PGSUM; the file is always pulled by its name from the kit's results directory
  local f pin sum
  IFS=: read -r f pin sum <<< "$PGAGE_SPEC"
  [ "$(basename "${f:-}")" = "$PGNAME" ] && [ "${pin:-}" = "$PGPIN" ] && [[ "${sum:-}" =~ ^[0-9a-f]{64}$ ]] || { echo "  --pgage-rows must be $PGNAME:$PGPIN:<64 hex sha256> (got: $PGAGE_SPEC)"; return 1; }
  PGSUM=$sum
}

pgage_state() {  # read-only (ssh cat, grep, sha256sum)
  echo "== PG+AGE sf10 OLTP rerun on the mini (read-only): the landing waits for its DONE marker"
  local dl n sha
  dl=$(M "cat $PGDIR/DONE 2> /dev/null")
  if [ -z "$dl" ]; then echo "  NOT YET: no $PGDIR/DONE (the kit's waiter writes it once, when the driver and everything it started has ended); last STATUS: $(M 'grep -a "qPG0" ~/STATUS.txt | tail -n 1' | cut -c1-170)"; return 1; fi
  echo "  DONE: $dl"
  case "$dl" in *" finished "*) ;; *) echo "  NOT FINISHED: the outcome is not 'finished' (read STATUS and run stage-pgage-sf10.sh verify on the mini)"; return 1 ;; esac
  n=$(M "grep -c . $PGRES/$PGNAME 2> /dev/null"); sha=$(M "sha256sum $PGRES/$PGNAME 2> /dev/null | cut -d' ' -f1")
  echo "  rows file $PGNAME: ${n:-0} row(s) (wanted 6: 2 cells x 3 reps, a censored cell is a row too), sha256 ${sha:-none}"
  [ "${n:-0}" -eq 6 ] && [[ "${sha:-}" =~ ^[0-9a-f]{64}$ ]] || { echo "  NOT COMPLETE: the rows file does not hold 6 rows"; return 1; }
  PGSHA_MINI=$sha
  if [ -n "$PGAGE_SPEC" ]; then
    pgage_parse || return 1
    [ "$PGSUM" = "$sha" ] && echo "  sha256 equals the one given by --pgage-rows" || { echo "  SHA MISMATCH: --pgage-rows says ${PGSUM:0:12}, the mini's file is ${sha:0:12}"; return 1; }
  else echo "  no --pgage-rows given: --run would land the mini's file as it is; pin it with: --pgage-rows $PGNAME:$PGPIN:$sha"; fi
  return 0
}

ready_gate() {  # both markers, or --allow-no-pgage for the PG+AGE one; the lean rows are always required
  local rc=0
  precheck || rc=1
  echo
  if [ "$ALLOW_NO_PGAGE" = 1 ]; then
    echo "== PG+AGE: --allow-no-pgage declared: the two PG+AGE sf10 cells stay pending, roster_pending.json is kept, no PG+AGE row is landed"
    [ -z "$PGAGE_SPEC" ] || { echo "  --allow-no-pgage and --pgage-rows contradict each other"; rc=1; }
  else pgage_state || rc=1; fi
  return $rc
}

pgage_pull() {
  [ "$ALLOW_NO_PGAGE" = 1 ] && return 0
  echo "== scp copy of the PG+AGE sf10 rows into $PG, checked against sha256sum on the mini$([ -n "$PGAGE_SPEC" ] && echo ' and against --pgage-rows')"
  mkdir -p "$PG" && scp -q "mini:$PGRES/$PGNAME" "$PG/$PGNAME" || die "scp of $PGNAME failed"
  local got; got=$(sha256sum "$PG/$PGNAME" | cut -d' ' -f1)
  [ "$got" = "$PGSHA_MINI" ] || die "sha256 of the copy ($got) differs from the mini's file ($PGSHA_MINI)"
  [ -z "$PGAGE_SPEC" ] || [ "$got" = "$PGSUM" ] || die "sha256 of the copy ($got) is not the one given by --pgage-rows ($PGSUM)"
  uv run --no-project python -I - "$PG/$PGNAME" << 'PY' || die "the PG+AGE rows file is not the six cells expected"
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
want = {f"l2_pgage_graph_oltp_sf10_r{i}{s}" for i in (1, 2, 3) for s in ("", "_dstrict")}
ids = [r.get("run_id") for r in rows]
bad = [r.get("run_id") for r in rows if r.get("lane") != "l2" or r.get("scale") != "sf10" or r.get("workload") != "oltp" or not str(r.get("engine_commit", "")).startswith("e85469273")]
if sorted(ids) != sorted(want) or bad:
    print(f"  run_ids {sorted(ids)}; not the expected six, or rows of another lane/scale/pin: {bad}"); sys.exit(1)
print(f"  {len(rows)} rows, lane l2, scale sf10, pin e85469273, the six run_ids of 2 cells x 3 reps (clean or censored)")
PY
  PG_LOCAL=$PG/$PGNAME; PG_SHA=$got
  echo "  $PG_LOCAL sha256 $PG_SHA, equal on both sides"
}

rows_prepare() {  # $1: output directory. The l3d rows only, merged with the CURRENT merge tool (its gates see only the lane being landed)
  local d=$1 t s srcs=() rc
  mkdir -p "$d/tools" || return 1
  git -C "$TOOLS_REPO" archive "$TOOLS_REF" experiments | tar -x -C "$d/tools" || return 1
  t=$d/tools/experiments/tools/merge_fourarm_rows.py
  uv run --no-project python -I "$HERE/l3d_rows.py" --out "$d/cmp_l3d.jsonl" "$R/raw/cmp.jsonl" 2>&1 | tail -n 1
  : > "$d/superseded_errors.tsv"
  uv run --no-project python -I "$HERE/l3d_rows.py" --out "$d/fourarm_l3d_cut.jsonl" --supersede-errors "$d/superseded_errors.tsv" \
    "$R/raw/fourarm-jvm.jsonl" "$R/raw/fourarm-nat.jsonl" "$R/raw/catchup-jvm.jsonl" "$R/raw/catchup-nat.jsonl" 2>&1 | tail -n 2
  srcs=("$d/fourarm_l3d_cut.jsonl")
  uv run --no-project python -I "$t" --out "$d/fourarm_l3d.jsonl" "${srcs[@]}" > "$d/merge.log" 2>&1; rc=$?
  tail -n 2 "$d/merge.log" | cut -c1-220
  [ $rc -eq 0 ] || { echo "THE FOUR-ARM MERGE REFUSED the l3d rows (see $d/merge.log)"; return 1; }
}

precheck() {
  echo "== lean rerun state on the mini (read-only)"
  M 'tail -n 3 ~/STATUS.txt | cut -c1-160; echo "done.list:"; cat ~/stages-2611c/leanov/done.list 2>&1 | head -n 12' 2>&1 | head -n 18
  # the lean driver writes no done.list (checked 2026-11-15): its last STATUS line says 'finished: every stage of ORDER.txt ran' when qLN03 is done; done.list is still accepted
  M 'grep -qx qLN03 ~/stages-2611c/leanov/done.list 2> /dev/null || { grep -a "LEANOV driver:" ~/STATUS.txt | tail -n 1 | grep -q "finished: every stage"; }' 2> /dev/null || { echo "NOT YET: qLN03 is not in done.list and the lean driver's last STATUS line is not 'finished: every stage'"; return 1; }
  local spec chain d n
  for spec in "${dirs[@]}"; do
    IFS=: read -r chain d n <<< "$spec"
    have=$(M "ls $LWT/$chain/$RES/$d 2>/dev/null | grep -c '^mp_arcsrv.*_b[0-9]*\.json$'")
    echo "  $chain/$d: $have arcsrv overlay file(s) (wanted $n)"; [ "${have:-0}" -eq "$n" ] || { echo "NOT COMPLETE: $chain/$d"; return 1; }
    nl=$(M "grep -L lean_http $LWT/$chain/$RES/$d/mp_arcsrv*_b*.json 2>/dev/null | wc -l"); echo "  $chain/$d: $nl file(s) not naming the lean client (wanted 0)"; [ "${nl:-1}" -eq 0 ] || { echo "NOT LEAN: $chain/$d"; return 1; }
  done
  echo "lean rows ready"
}

pull() {
  echo "== scp copies of the lean directories into $LEAN, checked against sha256sum on the mini"
  mkdir -p "$LEAN/jvm" "$LEAN/native" || die "cannot create $LEAN"
  local spec chain d n
  for spec in "${dirs[@]}"; do
    IFS=: read -r chain d n <<< "$spec"
    mkdir -p "$LEAN/$chain/$d" && scp -q "mini:$LWT/$chain/$RES/$d/mp_*.json" "$LEAN/$chain/$d/" || die "scp of $chain/$d failed"
    want=$(M "cd $LWT/$chain/$RES/$d && sha256sum mp_*.json | sort -k2")
    got=$(cd "$LEAN/$chain/$d" && sha256sum mp_*.json | sort -k2)
    [ "$want" = "$got" ] || die "sha256 of the copy of $chain/$d differs from the mini's files"
    echo "  $chain/$d: $(echo "$got" | wc -l) files, sha256 equal on both sides"
  done
}

rehearse() {
  [ ! -e "$OUT" ] || die "$OUT exists"
  local P2=$R/remote/runs_page_${PIN}_2611_post2.jsonl P3=$R/remote/runs_page_${PIN}_2611_post3.jsonl
  local PGARGS=() LT=l3d,multimodel
  [ -z "$PG_LOCAL" ] || { PGARGS=(--rows-lanes l2 --rows "$PG_LOCAL:$PGPIN:$PG_SHA" --empty-roster-pending); LT=$LANDED_PG; }
  ( cd "$HERE" && ROW_LANES=l3d LANDED_TABLES="$LT" bash land_round3.sh --rehearse --out "$OUT" --tools-ref "$TOOLS_REF" --base-results "$BASE_RESULTS" --base-manifest "$BASE_MANIFEST" \
      --rows "$RD/cmp_l3d.jsonl:e85469273" --rows "$RD/fourarm_l3d.jsonl:$PIN" "${PGARGS[@]}" --post-rows "$P2" --post-rows "$P3" \
      --overlay "comparators:e85469273:$R/src/cmp" --overlay "live-jvm:$PIN:$R/src/fa-jvm" --overlay "live-native:$PIN:$R/src/fa-nat" \
      --overlay "catchup-jvm:$PIN:$R/src/cu-jvm" --overlay "catchup-native:$PIN:$R/src/cu-nat" \
      --overlay "lean-jvm:$PIN:$LEAN/jvm" --overlay "lean-native:$PIN:$LEAN/native" \
      --mp-arms "$ARMS" --mp-builds 3 ) > "$B/landing3-final-$DAY.log" 2>&1
  tail -n 4 "$B/landing3-final-$DAY.log"
  grep -q '^REHEARSAL PASSED' "$B/landing3-final-$DAY.log" || die "the rehearsal has findings: read $OUT/SUMMARY.md and $OUT/logs; nothing is staged"
}

stage() {
  echo "== staging the promotion locally (no push)"
  local X=$OUT/harness/benchmarks/experiments n PGNOTE=()
  [ -z "$PG_LOCAL" ] || PGNOTE=(--note "The two PG+AGE sf10 OLTP cells (relaxed and strict, n=3, rows file $PGNAME, sha256 ${PG_SHA:0:12}) ride in the same landing; their owed entries in roster_pending.json are emptied.")
  n=$(ls "$PAPER" | sed -n 's/^numbers-n3-v\([0-9]*\).*/\1/p' | sort -n | tail -n 1); n=$((n + 1))
  local DEST=$PAPER/numbers-n3-v$n-draft-$DAY
  [ ! -e "$DEST" ] || die "$DEST exists"
  uv run --no-project python -I "$HERE/../landing-round2-20261114/make_draft_files.py" --out "$OUT" --dest "$DEST" --issue-md "$OUT/ISSUE.md" \
    --note "The l3d landing: the dense vector lane of the n=3 campaign, the comparators at their pin and the ArcadeDB arms at theirs, the lean-client rerun of the served arm's overlay files, the post3 rows of l3d small native." \
    --note "Gates, the verifier chain (with the l3d table recomputed from the overlay files) and the determinism step are in the manifest and in OUT/SUMMARY.md of the rehearsal." \
    --missing "Sparse vectors (l3s), time series (l4), lifecycle and e4 are not in this landing." "${PGNOTE[@]}" || die "make_draft_files failed"
  ( cd "$PAPER" && git -C "$NOTES" add -- "${PAPER#$NOTES/}/$(basename "$DEST")" && git -C "$NOTES" commit -q -m "$(basename "$DEST"): the n=3 table with the vector lane (l3d), shift report and manifest (local, not pushed)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" ) || die "notes commit failed"
  # mmdbbench landing branch: the same files as the round 2 landing PR
  local W=$B/landing-r3-mmdb-$DAY S=$B/landing-r3-site-$DAY BR=landing/round3-l3d-$DAY
  git -C "$TOOLS_REPO" fetch -q origin --no-tags && git -C "$TOOLS_REPO" worktree add -q -b "$BR" "$W" origin/main || die "worktree of mmdbbench failed"
  cp -- "$X/results/runs_paper.csv" "$X/results/web_benchmarks.json" "$W/experiments/results/" && rm -rf "$W/experiments/results/generated" && cp -a "$X/results/generated" "$W/experiments/results/generated" \
    && { cmp -s "$X/PAGE-SPEC.md" "$W/experiments/PAGE-SPEC.md" || cp -- "$X/PAGE-SPEC.md" "$W/experiments/PAGE-SPEC.md"; } || die "copy into the mmdbbench branch failed"
  git -C "$W" add -A experiments/results experiments/PAGE-SPEC.md && git -C "$W" commit -q -m "Landing round 3: the vector lane (l3d) of the n=3 rows, the page payload and its generated files (refs #52)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || die "commit in the mmdbbench branch failed"
  if [ -n "$PG_LOCAL" ]; then   # the two owed cells have rows (or a declared censoring) now: the roster gate refuses a STALE pending entry
    printf '[]\n' > "$W/experiments/roster_pending.json" && git -C "$W" add experiments/roster_pending.json && git -C "$W" commit -q -m "roster_pending.json: emptied, its two PG+AGE sf10 OLTP cells have rows in this landing ($PGNAME, sha256 ${PG_SHA:0:12})

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || die "commit of the emptied roster_pending.json failed"
    printf '%s %s\n' "$PG_SHA" "$PGNAME" > "$OUT/PGAGE.txt"
  fi
  git -C "$SITE_REPO" fetch -q origin --no-tags && git -C "$SITE_REPO" worktree add -q -b "$BR" "$S" origin/main || die "worktree of the site failed"
  cp -- "$X/results/web_benchmarks.json" "$S/src/data/dbbench-benchmarks.json" && git -C "$S" add src/data/dbbench-benchmarks.json && git -C "$S" commit -q -m "MMDBBench page: the vector lane (l3d), n=3 (refs mmdbbench#52)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || die "commit in the site branch failed"
  # the release bundle is written and its gh commands printed; --publish is never passed here
  ( cd "$W/experiments" && uv run --no-project python publish_results_asset.py --tag "bench-2026-11-$(date -d "$DAY" +%d)" --rows "$X/results/runs.jsonl" --out "$OUT/release-bundle" ) > "$OUT/release-bundle.log" 2>&1
  tail -n 8 "$OUT/release-bundle.log"
  echo "staged: notes $DEST; branches $BR in $W and $S (local); release bundle $OUT/release-bundle (NOT uploaded)"
}

promote() {
  local W=$B/landing-r3-mmdb-$DAY S=$B/landing-r3-site-$DAY BR=landing/round3-l3d-$DAY
  [ -d "$W" ] && [ -d "$S" ] || die "run --run first"
  local BODY="The l3d lane of the n=3 rows landed through land_round3.sh on copies; the rehearsal ended REHEARSAL PASSED and the verifier chain ALL STEPS PASSED (logs in the rehearsal directory $OUT, hashes in its manifest.json). Refs #52."
  if [ -f "$OUT/PGAGE.txt" ]; then BODY="$BODY

This landing also carries the two PG+AGE sf10 OLTP cells (relaxed and strict, n=3, rows file $(cut -d' ' -f2 "$OUT/PGAGE.txt"), sha256 $(cut -d' ' -f1 "$OUT/PGAGE.txt" | cut -c1-12)). It empties experiments/roster_pending.json: its only two entries were exactly those cells (l2/sf10/oltp/pgage_graph/relaxed and strict, owed since the PG+AGE sf1 fix), and the roster gate refuses a stale entry once a cell has a row or a declared censoring."; fi
  BODY="$BODY

🤖 Generated with [Claude Code](https://claude.com/claude-code)"
  git -C "$W" push -q -u origin "$BR" && git -C "$S" push -q -u origin "$BR" || die "push failed"
  gh pr create -R humemai/mmdbbench --draft --base main --head "$BR" --title "Landing round 3: the vector lane (l3d) of the n=3 rows" --label enhancement --assignee tae898 \
    --body "$BODY" || die "mmdbbench PR failed"
  gh pr create -R humemai/humem.ai --draft --base main --head "$BR" --title "MMDBBench page: the vector lane (l3d), n=3" --assignee tae898 \
    --body "The payload of the l3d landing (mmdbbench landing PR of the same branch name); the page text is generated.

🤖 Generated with [Claude Code](https://claude.com/claude-code)" || die "site PR failed"
}

plan() {
  base_check; echo
  echo "== WHAT --run WAITS FOR (both must exist; --allow-no-pgage waives only the first)"
  echo "  1. the PG+AGE sf10 DONE marker $PGDIR/DONE on the mini (outcome finished) and its rows file runs_page_e85469273_2611_pgagesf10.jsonl with 6 rows"
  echo "  2. the lean rerun's finished line (the lean driver's last STATUS line 'finished: every stage', or qLN03 in leanov/done.list) and the three lean directories"
  echo
  local lean=NO pg=NO
  precheck && lean=yes; echo
  if [ "$ALLOW_NO_PGAGE" = 1 ]; then echo "== PG+AGE: --allow-no-pgage declared (the cells stay pending, roster_pending.json kept)"; pg=waived; [ -z "$PGAGE_SPEC" ] || { echo "  --allow-no-pgage and --pgage-rows contradict each other"; pg=NO; }; else pgage_state && pg=yes; fi
  echo; echo "== the l3d rows the landing overlays (scratch copy, current merge tool)"
  ( cd "$R/raw" && sha256sum -c --quiet ../out/pulled.sha256 > /dev/null 2>&1 && echo "  local row copies equal their recorded sha256" || echo "  LOCAL ROW COPIES DIFFER from out/pulled.sha256" )
  rows_prepare "$R/plan-rows-$DAY"
  echo "(plan only: nothing was copied from the mini or run; scratch under $R/plan-rows-$DAY)"
  echo "== VERDICT: lean rows $lean, PG+AGE rows $pg: --run $([ "$lean" = yes ] && { [ "$pg" = yes ] || [ "$pg" = waived ]; } && echo 'would start' || echo 'would REFUSE')"
}

case "$MODE" in
  --plan) plan ;;
  --run) base_check || exit 1; ready_gate || { echo "finish_round3: --run refused: a marker is missing (see above)"; exit 1; }; pull; pgage_pull; rows_prepare "$RD" || exit 1; rehearse; stage ;;
  --promote) promote ;;
  *) die "usage: --plan | --run | --promote [--pgage-rows FILE:PIN:SHA256] [--allow-no-pgage]" ;;
esac
