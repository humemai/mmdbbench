#!/usr/bin/env bash
# Landing round 3 (the l3d lane): land_round2.sh plus overlays, the post reruns resolved together, and the dense arm list and build count as PARAMETERS of the landing.
# Landing round 2: the whole rehearsal of new rows in one command, on COPIES, writing only under --out.
#
#   bash land_round2.sh --dry      --out DIR --rows FILE:PIN[:SHA256] [--rows ...]     # plan, reads only, writes nothing
#   bash land_round2.sh --rehearse --out DIR --rows FILE:PIN[:SHA256] [--rows ...]     # the rehearsal
#
# The post3 landing is one --rows (the four post3 rerun cells, pin a3a5d1245). The CrateDB OLTP landing is the same command with a
# second --rows (runs_page_e85469273_2611_crateoltp.jsonl, pin e85469273). Copy a rows file from the mini first and check it by hash:
#   scp -q mini:<path>/runs_page_..._crateoltp.jsonl DIR/ ; ssh mini sha256sum <path>/...  (both sums must be equal; give it as :SHA256)
#
# What it does, in order (every step logs into OUT/logs, every output sits under OUT):
#   1  snapshot  OUT/harness = git archive of the tools (humemai/mmdbbench TOOLS_REF, layout benchmarks/experiments) + the base store
#                (round 1 results, BASE_RESULTS) in a scratch git repo with a fixed commit date; OUT/site = a clone of the site at SITE_REF
#   2  baseline  the pipeline (make_paper_tables, export_web, coverage step) on the store WITHOUT the new rows: tool drift is read from it
#   3  rows      filter_rows.py (land_stage's own screen: instrument, pin, excluded windows, lanes, max rep) and merge_campaign --from-file
#   4  gates     refresh_web_page.py --no-build --site OUT/site: regenerates the freeze, the tables and the payload, runs the seven gates
#   5  shift     shift_report.py: every cell and metric of the payload that changed against the live payload (git blob at SITE_REF)
#   6  verify    numbers-verification run_all.sh: compare_copies, verify_numbers (twice), manifest, determinism (A/B under different env)
#   7  stage     OUT/sigmod-draft (the CSV and its SHA256SUMS), OUT/SUMMARY.md, OUT/PROMOTE-PLAN.txt (commands to review, never run here)
# Exit 0 only when the gates passed, run_all.sh ended ALL STEPS PASSED and the shift report has no FINDING. Anything else is a finding:
# read OUT/SUMMARY.md and the logs; do not patch the exporter or the page to silence it.
# It never writes outside OUT, never uses ssh, never pushes, and never touches a repo checkout (git archive and git clone --local only).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
VERIFY=$(cd "$HERE/.." && pwd)/numbers-verification-20261114
TOOLS_REPO=${TOOLS_REPO:-$REPOS/humemai/dbbench}; TOOLS_REF=${TOOLS_REF:-origin/main}
SITE_REPO=${SITE_REPO:-$REPOS/humemai/humem.ai};  SITE_REF=${SITE_REF:-origin/main}
# THE BASE IS THE CORRECTED ROUND 2 RESULT (GAV-on rows, post3 rows, CrateDB OLTP rows; mmdbbench #91, the live page): its store is checked by sha256 against its manifest and its
# payload against the live page before anything is overlaid, and the landing overlays ONLY the l3d rows (ROW_LANES, default l3d).
BASE_DIR=${BASE_DIR:-$BUILD_SCRATCH/landing2-final5b-20261115}
BASE_RESULTS=${BASE_RESULTS:-$BASE_DIR/harness/benchmarks/experiments/results}; BASE_MANIFEST=${BASE_MANIFEST:-$BASE_DIR/verify/manifest.json}; ALLOW_DRIFT=0
ROW_LANES=${ROW_LANES:-l3d}
ENGINE_PIN=${ENGINE_PIN:-a3a5d1245}; COMPARATOR_PIN=${COMPARATOR_PIN:-e85469273}; LANES=${LANES:-e2,l1tpc,l2,l3d}; MAX_REP=${MAX_REP:-3}
PY=${PY:-$REPOS/humemai/arcadedb-embedded-python/.venv/bin/python}   # the harness python (what land_stage and run_all.sh use)
PAGE_PATH=src/data/dbbench-benchmarks.json
UVPY=(uv run --no-project --python 3.12 python -I)
MODE=""; OUT=""; NO_DET=0; ROWS_SPECS=(); RLANES=(); NEXT_LANES=""; EMPTY_PENDING=0; PATCHES=(); POST_FILES=(); OVERLAYS=(); OV_EXCLUDE=(); MP_ARMS=""; MP_BUILDS=3; OVDIRS=""   # --tools-patch: a change to the tool COPY for this rehearsal (never to a repo); each is listed in SUMMARY.md

die() { echo "land_round2: $*" >&2; exit 2; }
say() { printf '== %s\n' "$*"; }
usage() { sed -n '2,/^set -u/p' "$0" | sed '$d' | cut -c3-; }
in_out() { local p; p=$(realpath -m -- "$1") || return 1; case "$p" in "$OUT"/*) return 0 ;; esac; return 1; }
need_out() { in_out "$1" || die "refusing to write outside --out: $1"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --dry) MODE=dry ;; --rehearse) MODE=rehearse ;;
    --out) OUT=${2:?--out needs a directory}; shift ;;
    --rows) ROWS_SPECS+=("${2:?--rows needs FILE:PIN[:SHA256]}"); RLANES+=("$NEXT_LANES"); NEXT_LANES=""; shift ;;
    --rows-lanes) NEXT_LANES=${2:?--rows-lanes needs a comma list of lanes (applies to the NEXT --rows only; default ROW_LANES)}; shift ;;
    --empty-roster-pending) EMPTY_PENDING=1 ;;
    --lanes) LANES=${2:?}; shift ;; --engine-pin) ENGINE_PIN=${2:?}; shift ;; --comparator-pin) COMPARATOR_PIN=${2:?}; shift ;;
    --tools-repo) TOOLS_REPO=${2:?}; shift ;; --tools-ref) TOOLS_REF=${2:?}; shift ;;
    --site-repo) SITE_REPO=${2:?}; shift ;; --site-ref) SITE_REF=${2:?}; shift ;;
    --base-manifest) BASE_MANIFEST=${2:?}; shift ;; --allow-base-drift) ALLOW_DRIFT=1 ;;
    --base-results) BASE_RESULTS=${2:?}; shift ;; --max-rep) MAX_REP=${2:?}; shift ;;
    --tools-patch) PATCHES+=("${2:?--tools-patch needs a patch file (git apply -p1, paths benchmarks/experiments/...)}"); shift ;;
    --no-determinism) NO_DET=1 ;;
    --post-rows) POST_FILES+=("${2:?--post-rows needs a rerun rows file (post2, post3)}"); shift ;;
    --overlay) OVERLAYS+=("${2:?--overlay needs LABEL:PIN:DIR}"); shift ;; --overlay-exclude) OV_EXCLUDE+=("${2:?}"); shift ;;
    --mp-arms) MP_ARMS=${2:?--mp-arms needs a comma list of the arms the dense overlay holds}; shift ;; --mp-builds) MP_BUILDS=${2:?}; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument $1 (see --help)" ;;
  esac
  shift
done
[ -n "$MODE" ] || die "choose --dry or --rehearse (see --help)"
[ -n "$OUT" ] || die "--out is required"
case "$OUT" in /*) ;; *) die "--out must be an absolute path" ;; esac
OUT=$(realpath -m -- "$OUT")
case "$OUT" in $BUILD_SCRATCH/?*|/tmp/claude-1000/?*) ;; *) die "--out must be under $BUILD_SCRATCH/ (disk) or the session scratchpad, not $OUT" ;; esac
[ "${#ROWS_SPECS[@]}" -gt 0 ] || die "at least one --rows FILE:PIN[:SHA256]"
anc=$OUT; while [ ! -d "$anc" ]; do anc=$(dirname "$anc"); done
git -C "$anc" rev-parse --show-toplevel > /dev/null 2>&1 && die "--out sits inside a git work tree ($anc); use a plain directory"
if [ -e "$OUT" ] && [ -n "$(ls -A "$OUT" 2> /dev/null)" ]; then die "--out exists and is not empty: $OUT"; fi

# ---- read-only checks and the plan -------------------------------------------------------------------------------------------------
TOOLS_SHA=$(git -C "$TOOLS_REPO" rev-parse --verify -q "$TOOLS_REF^{commit}") || die "tools ref $TOOLS_REF not found in $TOOLS_REPO"
SITE_SHA=$(git -C "$SITE_REPO" rev-parse --verify -q "$SITE_REF^{commit}") || die "site ref $SITE_REF not found in $SITE_REPO"
LIVE_BLOB=$(git -C "$SITE_REPO" rev-parse --verify -q "$SITE_SHA:$PAGE_PATH") || die "$PAGE_PATH not in $SITE_REF"
[ -f "$BASE_RESULTS/runs.jsonl" ] || die "no base store: $BASE_RESULTS/runs.jsonl"
[ -f "$BASE_MANIFEST" ] || die "no base manifest: $BASE_MANIFEST"
BASE_ROWS_SHA=$(sha256sum -- "$BASE_RESULTS/runs.jsonl" | cut -d' ' -f1)
read -r MAN_ROWS_SHA MAN_PAY_SHA <<< "$("${UVPY[@]}" -c "import json,sys; f=json.load(open(sys.argv[1]))['files']; print(f['rows']['sha256'], f['payload']['sha256'])" "$BASE_MANIFEST")"
[ "$BASE_ROWS_SHA" = "$MAN_ROWS_SHA" ] || die "the base store (sha256 $BASE_ROWS_SHA) is not the one its manifest names ($MAN_ROWS_SHA)"
LIVE_PAY_SHA=$(git -C "$SITE_REPO" show "$SITE_SHA:$PAGE_PATH" | sha256sum | cut -d' ' -f1)
if [ "$MAN_PAY_SHA" != "$LIVE_PAY_SHA" ]; then
  [ "$ALLOW_DRIFT" = 1 ] || die "the base manifest's payload ($MAN_PAY_SHA) is not the live page ($LIVE_PAY_SHA at $SITE_REF): the base is not the corrected round 2 result"
  echo "NOTE: the base payload is not the live page (allowed by --allow-base-drift)"
fi
RFILES=(); RPINS=()
for spec in "${ROWS_SPECS[@]}"; do
  IFS=: read -r f pin sum <<< "$spec"
  [ -f "$f" ] || die "rows file not found: $f"; [ -n "$pin" ] || die "rows spec without a pin: $spec"
  actual=$(sha256sum -- "$f" | cut -d' ' -f1)
  if [ -n "${sum:-}" ] && [ "$sum" != "$actual" ]; then die "sha256 of $f is $actual, expected $sum"; fi
  RFILES+=("$f"); RPINS+=("$pin"); echo "rows: $f pin $pin sha256 $actual $([ -n "${sum:-}" ] && echo '(checked)' || echo '(not given: NOT checked)') lines $(wc -l < "$f")"
done
echo "tools: $TOOLS_REPO@$TOOLS_SHA ($TOOLS_REF)"
echo "site : $SITE_REPO@$SITE_SHA ($SITE_REF), live payload blob $LIVE_BLOB"
echo "base : $BASE_RESULTS runs.jsonl sha256 $BASE_ROWS_SHA ($(wc -l < "$BASE_RESULTS/runs.jsonl") rows), equal to its manifest; manifest payload ${MAN_PAY_SHA:0:12} = the live page $([ "$MAN_PAY_SHA" = "$LIVE_PAY_SHA" ] && echo yes || echo NO)"
echo "pins : engine $ENGINE_PIN, comparators $COMPARATOR_PIN; lanes $LANES; max rep $MAX_REP; out $OUT"
echo "dense: arms ${MP_ARMS:-<the 13 of the plan>}, builds per arm $MP_BUILDS, overlay sources ${#OVERLAYS[@]}, excluded arms ${OV_EXCLUDE[*]:-none}, post reruns ${#POST_FILES[@]}"
export BENCH_MP_BUILDS=$MP_BUILDS; if [ -n "$MP_ARMS" ]; then export BENCH_MP_ARMS=$MP_ARMS; else unset BENCH_MP_ARMS; fi
if [ "$MODE" = dry ]; then
  echo "plan : 1 snapshot, 2 baseline, 3 filter+merge ${#RFILES[@]} file(s), 4 gates, 5 shift report, 6 run_all.sh $([ $NO_DET = 1 ] && echo '(no determinism)' || echo '(with determinism)'), 7 stage; DRY: nothing written"
  exit 0
fi

# ---- 1 snapshot ---------------------------------------------------------------------------------------------------------------------
H=$OUT/harness; X=$H/benchmarks/experiments; S=$OUT/site; LOGS=$OUT/logs; SHIFT=$OUT/shift; VOUT=$OUT/verify; DRAFT=$OUT/sigmod-draft
for d in "$H/benchmarks" "$S" "$LOGS" "$SHIFT" "$VOUT" "$DRAFT" "$OUT/baseline" "$OUT/filtered"; do need_out "$d/x" && mkdir -p "$d"; done
export PYTHONDONTWRITEBYTECODE=1
GITID=(-c user.name=rehearsal -c user.email=rehearsal@invalid)
GITDATE=2000-01-01T00:00:00Z
say "1. snapshot of the tools and the base store"
git -C "$TOOLS_REPO" archive --prefix=benchmarks/ "$TOOLS_SHA" experiments | tar -x -C "$H" || die "git archive of the tools failed"
mkdir -p "$X/results" && cp -a "$BASE_RESULTS/." "$X/results/" && rm -rf "${X:?}/results/generated" "${X:?}/results/web_benchmarks.json" "${X:?}/results/runs_paper.csv" || die "copy of the base store failed"
git -C "$H" init -q && git -C "$H" add -A && GIT_AUTHOR_DATE=$GITDATE GIT_COMMITTER_DATE=$GITDATE git -C "$H" "${GITID[@]}" commit -q -m "snapshot of mmdbbench $TOOLS_SHA with the round 1 store" || die "scratch repo of the harness copy failed"
PATCHNOTE=""
for p in "${PATCHES[@]}"; do
  [ -f "$p" ] || die "tools patch not found: $p"
  mkdir -p "$OUT/patches" && cp -- "$p" "$OUT/patches/" && git -C "$H" apply --check -p1 "$p" && git -C "$H" apply -p1 "$p" \
    && GIT_AUTHOR_DATE=$GITDATE GIT_COMMITTER_DATE=$GITDATE git -C "$H" "${GITID[@]}" commit -q -am "tools patch (rehearsal only): $(basename "$p")" || die "tools patch $p does not apply"
  PATCHNOTE="$PATCHNOTE $(basename "$p") sha256 $(sha256sum -- "$p" | cut -d' ' -f1);"; echo "  tools patch applied to the COPY: $(basename "$p")"
done
git clone -q --local --no-checkout "$SITE_REPO" "$S" && git -C "$S" remote remove origin && git -C "$S" checkout -q -B base "$SITE_SHA" || die "site clone failed"
[ "$(git -C "$S" rev-parse "HEAD:$PAGE_PATH")" = "$LIVE_BLOB" ] || die "site copy does not carry the live payload blob"
git -C "$S" show "$SITE_SHA:$PAGE_PATH" > "$SHIFT/payload-live.json" || die "cannot read the live payload"

pipeline() {   # $1 results dir, $2 log name: the generation pipeline exactly as run_determinism.sh runs it
  ( cd "$H" || exit 2
    export BENCH_SITE_DIR=$S BENCH_RESULTS_DIR=$1 BENCH_ENGINE_COMMIT=$ENGINE_PIN BENCH_COMPARATOR_PIN=$COMPARATOR_PIN BENCH_ONLY_LANES=$LANES
    nice -n 10 "$PY" "$X/make_paper_tables.py" > "$LOGS/$2.make_paper_tables.log" 2>&1 || { echo "make_paper_tables failed ($LOGS/$2.make_paper_tables.log)"; exit 2; }
    nice -n 10 "$PY" "$X/export_web.py" > "$LOGS/$2.export_web.log" 2>&1 || { echo "export_web failed ($LOGS/$2.export_web.log)"; exit 2; }
    "$PY" - "$X" "$S" "$1/web_benchmarks.json" "$LANES" > "$LOGS/$2.coverage.log" 2>&1 << 'PY' || { echo "coverage step failed ($LOGS/$2.coverage.log)"; exit 2; }
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import refresh_web_page as m
sys.exit(m.check_table_coverage(Path(sys.argv[3]), Path(sys.argv[2]) / m.PAGE_SOURCE, {x for x in sys.argv[4].split(",") if x}))
PY
  )
}

# ---- 2 baseline ---------------------------------------------------------------------------------------------------------------------
say "2. baseline: the pipeline on the base store, no new rows"
cp -a "$X/results" "$OUT/baseline/results" && rm -rf "${OUT:?}/baseline/results/generated" "${OUT:?}/baseline/results/runs_paper.csv" "${OUT:?}/baseline/results/web_benchmarks.json" || die "baseline copy failed"
pipeline "$OUT/baseline/results" baseline || die "baseline pipeline failed"
if [ "$EMPTY_PENDING" = 1 ]; then   # the owed cells of roster_pending.json have rows or a declared censoring in this landing: the gate refuses a STALE entry, so the COPY'S file is emptied (the branch's file is emptied by finish_round3.sh)
  printf '[]\n' > "$X/roster_pending.json" && git -C "$H" add benchmarks/experiments/roster_pending.json && GIT_AUTHOR_DATE=$GITDATE GIT_COMMITTER_DATE=$GITDATE git -C "$H" "${GITID[@]}" commit -q -m "roster_pending.json emptied (rehearsal copy): its cells have rows in this landing" \
    || die "could not empty roster_pending.json in the tools copy"
  PATCHNOTE="$PATCHNOTE roster_pending.json emptied (2 owed PG+AGE sf10 cells have rows in this landing);"; echo "  roster_pending.json emptied in the COPY"
fi
cp -- "$OUT/baseline/results/web_benchmarks.json" "$SHIFT/payload-baseline.json" || die "no baseline payload"
if cmp -s "$SHIFT/payload-baseline.json" "$SHIFT/payload-live.json"; then echo "  baseline payload is byte-identical to the live payload"
elif [ "$ALLOW_DRIFT" = 1 ]; then echo "  baseline payload differs from the live payload (tool drift; allowed by --allow-base-drift)"
else die "the tools and the base store do not reproduce the live page (the baseline payload differs from the live one): the shift report would mix tool drift into the l3d landing; read $SHIFT and use --allow-base-drift only knowingly"; fi

# ---- 3 rows ---------------------------------------------------------------------------------------------------------------------------
say "3. screen, filter and merge the rows"
SUMMARIES=(); i=0
for idx in "${!RFILES[@]}"; do
  i=$((i + 1)); fil=$OUT/filtered/rows_$i.jsonl; sm=$OUT/filtered/summary_$i.json
  if [ "${RPINS[$idx]}" = "$ENGINE_PIN" ] && [ "${#POST_FILES[@]}" -gt 0 ]; then
    PA=(); for pf in "${POST_FILES[@]}"; do PA+=(--post "$pf"); done
    "$PY" "$HERE/resolve_post.py" --exp-dir "$X" --rows "${RFILES[$idx]}" "${PA[@]}" --lane l3d --reps "$MAX_REP" --out "$OUT/filtered/resolved_$i.jsonl" | tee "$LOGS/resolve_post_$i.log" \
      || die "the post reruns do not resolve to one wheel per cell ($LOGS/resolve_post_$i.log)"
    # the resolved l3d rows replace the l3d rows of this file; the other lanes of the file are as they were
    grep -v '"lane": "l3d"' "${RFILES[$idx]}" > "$OUT/filtered/nol3d_$i.jsonl"; cat "$OUT/filtered/resolved_$i.jsonl" >> "$OUT/filtered/nol3d_$i.jsonl"; RFILES[$idx]=$OUT/filtered/nol3d_$i.jsonl
  fi
  "${UVPY[@]}" "$HERE/filter_rows.py" --rows "${RFILES[$idx]}" --pin "${RPINS[$idx]}" --lanes "${RLANES[$idx]:-${ROW_LANES:-$LANES}}" --max-rep "$MAX_REP" --exp-dir "$X" --out "$fil" --summary "$sm" \
    || die "the landing tool's screen refused ${RFILES[$idx]}"
  SUMMARIES+=("$sm")
  if [ "$(wc -l < "$fil")" -eq 0 ]; then echo "  nothing of ${RFILES[$idx]} belongs to the landing lanes; not merged"; continue; fi
  ( cd "$X" && BENCH_RESULTS_DIR=$X/results "$PY" "$X/merge_campaign.py" --from-file "$fil" --apply ) > "$LOGS/merge_$i.log" 2>&1 || die "merge_campaign failed ($LOGS/merge_$i.log)"
  tail -n 3 "$LOGS/merge_$i.log" | cut -c1-200
done

if [ "${#OVERLAYS[@]}" -gt 0 ]; then
  say "3b. dense overlay directories from labelled sources"
  OVDIRS="$X/results/dense_mp5_$ENGINE_PIN $X/results/dense_mp5_small_$ENGINE_PIN"
  OA=(); for o in "${OVERLAYS[@]}"; do OA+=(--overlay "$o"); done; for e in "${OV_EXCLUDE[@]}"; do OA+=(--exclude "$e"); done
  ( cd "$X" && "$PY" "$HERE/overlay_build.py" --exp-dir "$X" --pin "$ENGINE_PIN" "${OA[@]}" ) 2>&1 | tee "$LOGS/overlay.log" || die "overlay merge refused ($LOGS/overlay.log)"
fi

# ---- 4 gates ------------------------------------------------------------------------------------------------------------------------
say "4. refresh_web_page: freeze, tables, payload, seven gates"
( cd "$H/benchmarks" && export BENCH_SITE_DIR=$S BENCH_ENGINE_COMMIT=$ENGINE_PIN BENCH_COMPARATOR_PIN=$COMPARATOR_PIN BENCH_ONLY_LANES=$LANES && unset BENCH_PAPER_DIR \
  && nice -n 10 "$PY" "$X/refresh_web_page.py" --no-build --site "$S" ) > "$LOGS/refresh.log" 2>&1; GATES_RC=$?
grep -E '_check |STALE|LOST|UNFLAGGED|REFUSING|REFUSED|Traceback| FAIL ' "$LOGS/refresh.log" | cut -c1-200 | head -40
echo "  refresh rc $GATES_RC (log $LOGS/refresh.log)"
[ -f "$X/results/web_benchmarks.json" ] || die "no payload was written; read $LOGS/refresh.log"
cmp -s "$X/results/web_benchmarks.json" "$S/$PAGE_PATH" && echo "  results payload equals the site copy" || echo "  NOTE: results payload differs from the site copy (a refused publish does not sync)"
cp -- "$X/results/web_benchmarks.json" "$SHIFT/payload-new.json"
git -C "$S" checkout -q -B rehearsal && cp -- "$X/results/web_benchmarks.json" "$S/$PAGE_PATH" && git -C "$S" add -- "$PAGE_PATH" \
  && GIT_AUTHOR_DATE=$GITDATE GIT_COMMITTER_DATE=$GITDATE git -C "$S" "${GITID[@]}" commit -q --allow-empty -m "rehearsal payload" || die "site rehearsal commit failed"

# ---- 5 shift report -----------------------------------------------------------------------------------------------------------------
say "5. shift report against the live payload"
EXP=(); for sm in "${SUMMARIES[@]}"; do EXP+=(--expected "$sm"); done
"${UVPY[@]}" "$HERE/shift_report.py" --old "$SHIFT/payload-live.json" --new "$SHIFT/payload-new.json" --baseline "$SHIFT/payload-baseline.json" "${EXP[@]}" \
  --out-md "$SHIFT/shift_report.md" --out-json "$SHIFT/shift_report.json" --out-tsv "$SHIFT/shift_report.tsv" | tee "$LOGS/shift.log"; SHIFT_RC=${PIPESTATUS[0]}
# THE LANDING MAY CHANGE ONLY WHAT IT BRINGS: the dense table and the multimodel coverage column it feeds. A change in any other table is a finding (LANDED_TABLES).
BADTABLES=$("${UVPY[@]}" -c "import json,sys; ok=set(sys.argv[2].split(',')); print(' '.join(sorted({c['table'] for c in json.load(open(sys.argv[1]))['changes']} - ok)))" "$SHIFT/shift_report.json" "${LANDED_TABLES:-l3d,multimodel}")
if [ -n "$BADTABLES" ]; then echo "  FINDING: the landing changed table(s) it does not bring: $BADTABLES"; SHIFT_RC=1; else echo "  the landing changes only: ${LANDED_TABLES:-l3d,multimodel}"; fi

# ---- 6 verify -----------------------------------------------------------------------------------------------------------------------
say "6. numbers verification (run_all.sh)"
SIGCSV=$DRAFT/runs_paper_$(echo "$LANES" | tr ',' '_')_v2_draft.csv
cp -- "$X/results/runs_paper.csv" "$SIGCSV" && ( cd "$DRAFT" && sha256sum -- "$(basename "$SIGCSV")" > SHA256SUMS ) || die "cannot stage the CSV"
env OUT="$VOUT" HARNESS="$H" LANDING_BRANCH="rehearsal on tools $TOOLS_SHA" FREEZE="$X/results/runs_paper.csv" SIGMOD_CSV="$SIGCSV" SIGMOD_SUMS="$DRAFT/SHA256SUMS" \
  ROWS="$X/results/runs.jsonl" ENGINE_PIN="$ENGINE_PIN" COMPARATOR_PIN="$COMPARATOR_PIN" LANES="$LANES" MP_ARMS="$MP_ARMS" MP_BUILDS="$MP_BUILDS" OVERLAY_DIRS="$OVDIRS" PY="$PY" SITE="$S" SITE_REF=rehearsal SCRATCH="$OUT/determinism" NO_DETERMINISM="$NO_DET" \
  nice -n 10 bash "$VERIFY/run_all.sh" > "$LOGS/run_all.log" 2>&1; VERIFY_RC=$?
grep -E '^==|ALL STEPS|AT LEAST|DIFF|UNMAPPED|identical|DIFFERS|untouched|exit ' "$LOGS/run_all.log" | cut -c1-200 | head -40
echo "  run_all rc $VERIFY_RC (log $LOGS/run_all.log)"

# ---- 7 stage the outputs and write the summary ----------------------------------------------------------------------------------------
say "7. summary and promote plan"
{
  echo "# Landing round 3 (l3d) rehearsal: $(basename "$OUT")"; echo
  echo "Dense overlay: arms ${MP_ARMS:-default}, builds $MP_BUILDS, excluded ${OV_EXCLUDE[*]:-none}. Tools: mmdbbench $TOOLS_SHA ($TOOLS_REF). Site: $SITE_SHA ($SITE_REF), live payload blob $LIVE_BLOB. Pins: engine $ENGINE_PIN, comparators $COMPARATOR_PIN. Lanes: $LANES."; echo
  echo "| result | value |"; echo "|---|---|"
  echo "| base store | $BASE_RESULTS, sha256 $BASE_ROWS_SHA, equal to its manifest; base payload = the live page |"; echo "| gates (refresh_web_page rc) | $GATES_RC |"; echo "| shift report FINDING exit | $SHIFT_RC |"; echo "| run_all.sh rc | $VERIFY_RC |"
  echo "| run_all.sh last line | $(tail -n 1 "$LOGS/run_all.log") |"; echo "| tools patches applied to the copy (rehearsal only) | ${PATCHNOTE:-none} |"; echo
  echo "## Inputs and outputs by sha256"; echo '```'
  for f in "${RFILES[@]}"; do sha256sum -- "$f"; done
  ( cd "$OUT" && sha256sum -- baseline/results/web_benchmarks.json shift/payload-live.json shift/payload-new.json harness/benchmarks/experiments/results/runs.jsonl \
      harness/benchmarks/experiments/results/runs_paper.csv sigmod-draft/*.csv shift/shift_report.tsv shift/shift_report.json filtered/rows_*.jsonl verify/manifest.json 2> /dev/null )
  echo '```'; echo; "${UVPY[@]}" "$HERE/../landing-round2-20261114/accounting.py" "$OUT"; echo; echo "## Shift report (first lines)"; echo; sed -n '1,12p' "$SHIFT/shift_report.md"
} > "$OUT/SUMMARY.md"
{
  echo "# PROMOTE PLAN: review, then run by hand. land_round2.sh never runs these."
  echo "# 1. mmdbbench landing branch (PR): copy from $X/results/ the files runs_paper.csv, web_benchmarks.json, generated/, and PAGE-SPEC.md from $X/"
  echo "# 2. humem.ai branch (PR): cp $S/$PAGE_PATH <site checkout>/$PAGE_PATH   # sha256 $(sha256sum -- "$S/$PAGE_PATH" | cut -d' ' -f1)"
  echo "# 3. SIGMOD notes: cp $SIGCSV and $DRAFT/SHA256SUMS into numbers-n3-v2-draft-<date>/; manifest $VOUT/manifest.json"
  echo "# 4. raw rows asset: tag bench-2026-11-<landing day> on humemai/mmdbbench (publish_results_asset.py after its repo fix, mmdbbench issue)"
  echo "# The payload to merge is the rehearsed one: the real landing is the same command, then the PR carries these exact bytes."
} > "$OUT/PROMOTE-PLAN.txt"
echo "  $OUT/SUMMARY.md, $OUT/PROMOTE-PLAN.txt"
if [ "$GATES_RC" -eq 0 ] && [ "$VERIFY_RC" -eq 0 ] && [ "$SHIFT_RC" -eq 0 ]; then echo "REHEARSAL PASSED"; exit 0; fi
echo "REHEARSAL HAS FINDINGS: gates rc $GATES_RC, shift rc $SHIFT_RC, verify rc $VERIFY_RC; read $OUT/SUMMARY.md"; exit 1
