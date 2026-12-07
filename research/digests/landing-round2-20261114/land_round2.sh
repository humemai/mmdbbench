#!/usr/bin/env bash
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
BASE_RESULTS=${BASE_RESULTS:-$BUILD_SCRATCH/landing-live-20261114/benchmarks/experiments/results}
ENGINE_PIN=${ENGINE_PIN:-a3a5d1245}; COMPARATOR_PIN=${COMPARATOR_PIN:-e85469273}; LANES=${LANES:-e2,l1tpc,l2}; MAX_REP=${MAX_REP:-3}
PY=${PY:-$REPOS/humemai/arcadedb-embedded-python/.venv/bin/python}   # the harness python (what land_stage and run_all.sh use)
PAGE_PATH=src/data/dbbench-benchmarks.json
UVPY=(uv run --no-project --python 3.12 python -I)
MODE=""; OUT=""; NO_DET=0; ROWS_SPECS=(); PATCHES=()   # --tools-patch: a change to the tool COPY for this rehearsal (never to a repo); each is listed in SUMMARY.md

die() { echo "land_round2: $*" >&2; exit 2; }
say() { printf '== %s\n' "$*"; }
usage() { sed -n '2,/^set -u/p' "$0" | sed '$d' | cut -c3-; }
in_out() { local p; p=$(realpath -m -- "$1") || return 1; case "$p" in "$OUT"/*) return 0 ;; esac; return 1; }
need_out() { in_out "$1" || die "refusing to write outside --out: $1"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --dry) MODE=dry ;; --rehearse) MODE=rehearse ;;
    --out) OUT=${2:?--out needs a directory}; shift ;;
    --rows) ROWS_SPECS+=("${2:?--rows needs FILE:PIN[:SHA256]}"); shift ;;
    --lanes) LANES=${2:?}; shift ;; --engine-pin) ENGINE_PIN=${2:?}; shift ;; --comparator-pin) COMPARATOR_PIN=${2:?}; shift ;;
    --tools-repo) TOOLS_REPO=${2:?}; shift ;; --tools-ref) TOOLS_REF=${2:?}; shift ;;
    --site-repo) SITE_REPO=${2:?}; shift ;; --site-ref) SITE_REF=${2:?}; shift ;;
    --base-results) BASE_RESULTS=${2:?}; shift ;; --max-rep) MAX_REP=${2:?}; shift ;;
    --tools-patch) PATCHES+=("${2:?--tools-patch needs a patch file (git apply -p1, paths benchmarks/experiments/...)}"); shift ;;
    --no-determinism) NO_DET=1 ;;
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
echo "base : $BASE_RESULTS runs.jsonl sha256 $(sha256sum -- "$BASE_RESULTS/runs.jsonl" | cut -d' ' -f1)"
echo "pins : engine $ENGINE_PIN, comparators $COMPARATOR_PIN; lanes $LANES; max rep $MAX_REP; out $OUT"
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
cp -- "$OUT/baseline/results/web_benchmarks.json" "$SHIFT/payload-baseline.json" || die "no baseline payload"
if cmp -s "$SHIFT/payload-baseline.json" "$SHIFT/payload-live.json"; then echo "  baseline payload is byte-identical to the live payload"; else echo "  baseline payload differs from the live payload (tool drift; see the shift report)"; fi

# ---- 3 rows ---------------------------------------------------------------------------------------------------------------------------
say "3. screen, filter and merge the rows"
SUMMARIES=(); i=0
for idx in "${!RFILES[@]}"; do
  i=$((i + 1)); fil=$OUT/filtered/rows_$i.jsonl; sm=$OUT/filtered/summary_$i.json
  "${UVPY[@]}" "$HERE/filter_rows.py" --rows "${RFILES[$idx]}" --pin "${RPINS[$idx]}" --lanes "$LANES" --max-rep "$MAX_REP" --exp-dir "$X" --out "$fil" --summary "$sm" \
    || die "the landing tool's screen refused ${RFILES[$idx]}"
  SUMMARIES+=("$sm")
  if [ "$(wc -l < "$fil")" -eq 0 ]; then echo "  nothing of ${RFILES[$idx]} belongs to the landing lanes; not merged"; continue; fi
  ( cd "$X" && BENCH_RESULTS_DIR=$X/results "$PY" "$X/merge_campaign.py" --from-file "$fil" --apply ) > "$LOGS/merge_$i.log" 2>&1 || die "merge_campaign failed ($LOGS/merge_$i.log)"
  tail -n 3 "$LOGS/merge_$i.log" | cut -c1-200
done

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

# ---- 6 verify -----------------------------------------------------------------------------------------------------------------------
say "6. numbers verification (run_all.sh)"
SIGCSV=$DRAFT/runs_paper_$(echo "$LANES" | tr ',' '_')_v2_draft.csv
cp -- "$X/results/runs_paper.csv" "$SIGCSV" && ( cd "$DRAFT" && sha256sum -- "$(basename "$SIGCSV")" > SHA256SUMS ) || die "cannot stage the CSV"
env OUT="$VOUT" HARNESS="$H" LANDING_BRANCH="rehearsal on tools $TOOLS_SHA" FREEZE="$X/results/runs_paper.csv" SIGMOD_CSV="$SIGCSV" SIGMOD_SUMS="$DRAFT/SHA256SUMS" \
  ROWS="$X/results/runs.jsonl" ENGINE_PIN="$ENGINE_PIN" COMPARATOR_PIN="$COMPARATOR_PIN" LANES="$LANES" PY="$PY" SITE="$S" SITE_REF=rehearsal SCRATCH="$OUT/determinism" NO_DETERMINISM="$NO_DET" \
  nice -n 10 bash "$VERIFY/run_all.sh" > "$LOGS/run_all.log" 2>&1; VERIFY_RC=$?
grep -E '^==|ALL STEPS|AT LEAST|DIFF|UNMAPPED|identical|DIFFERS|untouched|exit ' "$LOGS/run_all.log" | cut -c1-200 | head -40
echo "  run_all rc $VERIFY_RC (log $LOGS/run_all.log)"

# ---- 7 stage the outputs and write the summary ----------------------------------------------------------------------------------------
say "7. summary and promote plan"
{
  echo "# Landing round 2 rehearsal: $(basename "$OUT")"; echo
  echo "Tools: mmdbbench $TOOLS_SHA ($TOOLS_REF). Site: $SITE_SHA ($SITE_REF), live payload blob $LIVE_BLOB. Pins: engine $ENGINE_PIN, comparators $COMPARATOR_PIN. Lanes: $LANES."; echo
  echo "| result | value |"; echo "|---|---|"
  echo "| gates (refresh_web_page rc) | $GATES_RC |"; echo "| shift report FINDING exit | $SHIFT_RC |"; echo "| run_all.sh rc | $VERIFY_RC |"
  echo "| run_all.sh last line | $(tail -n 1 "$LOGS/run_all.log") |"; echo "| tools patches applied to the copy (rehearsal only) | ${PATCHNOTE:-none} |"; echo
  echo "## Inputs and outputs by sha256"; echo '```'
  for f in "${RFILES[@]}"; do sha256sum -- "$f"; done
  ( cd "$OUT" && sha256sum -- baseline/results/web_benchmarks.json shift/payload-live.json shift/payload-new.json harness/benchmarks/experiments/results/runs.jsonl \
      harness/benchmarks/experiments/results/runs_paper.csv sigmod-draft/*.csv shift/shift_report.tsv shift/shift_report.json filtered/rows_*.jsonl verify/manifest.json 2> /dev/null )
  echo '```'; echo; "${UVPY[@]}" "$HERE/accounting.py" "$OUT"; echo; echo "## Shift report (first lines)"; echo; sed -n '1,12p' "$SHIFT/shift_report.md"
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
