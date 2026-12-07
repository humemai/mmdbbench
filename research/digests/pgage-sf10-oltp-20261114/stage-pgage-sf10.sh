#!/usr/bin/env bash
# stage-pgage-sf10.sh (2026-11-14, DRAFT, NOT INSTALLED, NOT RUN ON THE MINI). Pattern and code of repros/comparator-reruns-20261113/stage-comparator-reruns.sh (copied, adapted; that kit is not changed).
# Prepares the PG+AGE sf10 OLTP rerun: l2/sf10/pgage_graph/oltp (cap 8685 s) and l2/sf10/pgage_graph/oltp strict (cap 9031 s), pin e85469273, rep 1 first, then reps 2 and 3 of a cell only after its own rep 1 is clean.
#
# MODES (a session never runs `install`; nothing here kills a process or edits a file in place; every write is FILE.new, bash -n or compile, cmp, mv):
#   check     read-only: sources unchanged, anchors and caps (against the source stage lines AND cap_rule_2610.json), worktree at RERUN_SHA and idle, wheel, free disk, the go and the guard file; writes nothing.
#   gen       writes ONLY $GEN (default ./generated): qPG01 qPG02 qPG03, pgage_helper.py, ORDER.txt, plan.tsv, SOURCES.sha256, HOURS.txt, one .diff per stage.
#   static    parse-only, runs nothing: the derived stages against their sources (every removed or added line is an allowed edit, run_cell lines and caps equal), bash -n on every shell file, compile and the README hours block.
#   install   ON THE MINI. Copies the generated files, pgage_driver.sh and after_lean_then_pgage.sh as NEW files into $DEST (refuses when one exists), writes SHA256SUMS and HARNESS_SHA. Starts nothing; arming the waiter is a separate command.
#   verify    read-only, after the run: DONE marker, done.list, harness HEAD lines, clean or capped rows at every rep with their stamps and config, the rows file name and sha256 for the landing.
#   hours     the cap hours by script.
set -u
export PATH="$HOME/.local/bin:$PATH"
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
usage() { echo "usage: stage-pgage-sf10.sh check | gen | static | install | verify | hours" >&2; exit 64; }
MODE=${1:-}; [ $# -gt 0 ] && shift; [ $# -eq 0 ] || usage
case "$MODE" in check|gen|static|install|verify|hours) ;; *) usage ;; esac

RERUN_SHA=${RERUN_SHA:-9559b02953631cdf0e983f32513d37e882ba3304}   # the harness commit of ~/comprerun-wt (the sf1 rerun's, PR 596 cherry-picked onto the comparators' 4272386cfa)
STAGES=${PGAGE_STAGES:-$HOME/stages-2611c}
DEST=${PGAGE_DEST:-$STAGES/pgagesf10}
BAKED=${PGAGE_BAKED_DIR:-\$HOME/stages-2611c/pgagesf10}   # where the derived stages find pgage_helper.py at run time (literal $HOME, expanded on the mini)
WT=${PGAGE_WT:-$HOME/comprerun-wt}
LIVE_REPO=${PGAGE_LIVE_REPO:-$HOME/repos/humemai/arcadedb-embedded-python}
CAPRULE=${PGAGE_CAP_RULE:-$WT/benchmarks/experiments/cap_rule_2610.json}
GEN=${PGAGE_GEN:-$HERE/generated}
GOF=${PGAGE_GO:-$HOME/PGAGESF10.go}
GUARD=${PGAGE_GUARD:-$HOME/studies/native-update-bisect-20261114/kit/lanes.py}
REPSTATE=${PGAGE_REPSTATE:-$HOME/rep-state-2026-11-e85469273-pgagesf10.tsv}
S=${PGAGE_STATUS:-$HOME/STATUS.txt}
SF1ROWS=${PGAGE_SF1_ROWS:-$WT/benchmarks/experiments/results/runs_page_e85469273_2611.jsonl}   # the sf1 rerun rows: the config reference
PS_CMD=${PGAGE_PS_CMD:-ps -eo pid=,args=}
PYRUN=${PGAGE_PY:-python3 -I}   # the laptop sets PGAGE_PY to `uv run --no-project --python 3.12 python -I`
PYF=$HERE/pgage_sf10.py
RESDIR=$WT/benchmarks/experiments/results
ROWSNAME=runs_page_e85469273_2611_pgagesf10.jsonl
IDS="qPG01 qPG02 qPG03"
FILES_TOP="pgage_helper.py ORDER.txt pgage_driver.sh after_lean_then_pgage.sh"
declare -A SRCID=([qPG01]=qC01 [qPG02]=qC09 [qPG03]=qC17)
py() { $PYRUN "$PYF" "$@"; }
say() { echo "[$(date -Is)] PGAGE KIT $*" >> "$S"; }
PROBLEMS=(); NOTES=()
problem() { PROBLEMS+=("$*"); }
note() { NOTES+=("$*"); }
print_report() { local x; for x in "${NOTES[@]:-}"; do [ -z "$x" ] || echo "  ok/info: $x"; done; for x in "${PROBLEMS[@]:-}"; do [ -z "$x" ] || echo "  PROBLEM: $x"; done; }
shaof() { sha256sum "$1" | cut -d' ' -f1; }

preflight() {
  local id src out
  [[ "$RERUN_SHA" =~ ^[0-9a-f]{40}$ ]] || problem "RERUN_SHA '$RERUN_SHA' is not 40 hex"
  for id in $IDS; do
    src=$STAGES/${SRCID[$id]}.sh
    [ -f "$src" ] || { problem "no source stage $src"; continue; }
    out=$(py patch "$src" - "${id#qPG}" "$BAKED" "$RERUN_SHA" "$CAPRULE" 2>&1) && note "anchors+caps ok: $out" || problem "patch of $src: $out"
  done
  if [ -d "$WT" ]; then
    [ "$(git -C "$WT" rev-parse HEAD 2> /dev/null)" = "$RERUN_SHA" ] || problem "worktree $WT is not at RERUN_SHA $RERUN_SHA (HEAD: $(git -C "$WT" rev-parse HEAD 2> /dev/null))"
    [ -z "$(git -C "$WT" status --porcelain --untracked-files=no 2> /dev/null)" ] || problem "worktree $WT has tracked changes"
    [ -z "$($PS_CMD 2> /dev/null | grep -F 'comprerun-wt' | grep -v grep)" ] || problem "a process uses $WT right now (not idle)"
  else problem "no worktree $WT"; fi
  local wname wsha
  wname=$(sed -n 's#^W="\$REPO/bindings/python/dist/\(.*\)"$#\1#p' "$STAGES/qC01.sh" 2> /dev/null | head -1)
  wsha=$(grep 'sha256sum "\$W"' "$STAGES/qC01.sh" 2> /dev/null | grep -o '[0-9a-f]\{64\}' | head -1)
  if [ -n "$wname" ] && [ -n "$wsha" ]; then
    [ -f "$LIVE_REPO/bindings/python/dist/$wname" ] && [ "$(shaof "$LIVE_REPO/bindings/python/dist/$wname")" = "$wsha" ] || problem "pinned wheel $LIVE_REPO/bindings/python/dist/$wname is missing or not sha256 $wsha"
  else problem "cannot read the pinned wheel name and sha256 from $STAGES/qC01.sh"; fi
  [ ! -e "$REPSTATE" ] && note "rep-state $REPSTATE does not exist (expected: rep 1 really runs)" || note "rep-state $REPSTATE exists ($(grep -c . "$REPSTATE") line(s)): a restart, its ok lines are honoured"
  [ ! -e "$RESDIR/$ROWSNAME" ] && note "rows file $ROWSNAME does not exist yet (expected)" || note "rows file $ROWSNAME exists ($(grep -c . "$RESDIR/$ROWSNAME") row(s)): a restart"
  [ ! -e "$DEST" ] && note "$DEST does not exist (install creates it)" || problem "$DEST exists already (install refuses; remove it only on purpose)"
  [ -e "$GOF" ] && note "$GOF exists (the owner's go)" || note "no $GOF yet: the owner writes it; the waiter and every stage refuse without it"
  [ -f "$GUARD" ] && note "guard file $GUARD present" || problem "no guard file $GUARD"
  [ -f "$SF1ROWS" ] && note "sf1 rerun rows present ($(grep -c . "$SF1ROWS") row(s)): the config reference of verify" || problem "no sf1 rerun rows $SF1ROWS"
  note "free disk on \$HOME: $(df -Pk "$HOME" | awk 'NR==2 {printf "%.0f GB", $4/1048576}')"
  note "LDBC data dir (informational): $(ls "$HOME/bench-data/ldbc" 2> /dev/null | head -n 8 | tr '\n' ' ')"
  note "last lean driver line: $(grep -a '\] LEANOV driver:' "$S" 2> /dev/null | tail -n 1 | cut -c1-160)"
}

gen() {
  local id src d n
  mkdir -p "$GEN" || { echo "cannot create $GEN" >&2; exit 2; }
  $PYRUN -c 'import sys; compile(open(sys.argv[1]).read(), "pgage_sf10", "exec")' "$PYF" || { echo "helper does not compile" >&2; exit 2; }
  cp "$PYF" "$GEN/pgage_helper.py.new" && cmp -s "$PYF" "$GEN/pgage_helper.py.new" && mv "$GEN/pgage_helper.py.new" "$GEN/pgage_helper.py" || { echo "helper copy failed" >&2; exit 2; }
  : > "$GEN/SOURCES.sha256.new"; : > "$GEN/plan.tsv.new"; : > "$GEN/ORDER.txt.new"
  for id in $IDS; do
    src=$STAGES/${SRCID[$id]}.sh; d=$GEN/$id.sh
    [ -f "$src" ] || { echo "no source stage $src" >&2; exit 2; }
    py patch "$src" "$d" "${id#qPG}" "$BAKED" "$RERUN_SHA" "$CAPRULE" || { rm -f "$d.new"; echo "patch of $src failed (anchors, caps)" >&2; exit 2; }
    bash -n "$d.new" || { rm -f "$d.new"; echo "bash -n failed on $d.new" >&2; exit 2; }
    [ "$(grep -c "^ID=$id\$" "$d.new")" = 1 ] && [ "$(grep -c '^REPS=3 ' "$d.new")" = 1 ] && [ "$(grep -c -- '-pgagesf10.tsv' "$d.new")" = 1 ] || { rm -f "$d.new"; echo "post-patch check failed on $d.new" >&2; exit 2; }
    diff -u "$src" "$d.new" | sed -e "1s#.*#--- ${SRCID[$id]}.sh (the source stage, as read)#" -e "2s#.*#+++ $id.sh (derived)#" > "$GEN/$id.diff.new"
    mv "$d.new" "$d" && mv "$GEN/$id.diff.new" "$GEN/$id.diff"
    printf '%s  %s\n' "$(shaof "$src")" "${SRCID[$id]}.sh" >> "$GEN/SOURCES.sha256.new"
    printf '%s\t%s\t%s\n' "${id#qPG}" "${SRCID[$id]}" "$id" >> "$GEN/plan.tsv.new"
    printf '%s\n' "$id" >> "$GEN/ORDER.txt.new"
  done
  mv "$GEN/SOURCES.sha256.new" "$GEN/SOURCES.sha256" && mv "$GEN/plan.tsv.new" "$GEN/plan.tsv" && mv "$GEN/ORDER.txt.new" "$GEN/ORDER.txt" || { echo "move failed" >&2; exit 2; }
  py hours > "$GEN/HOURS.txt.new" && mv "$GEN/HOURS.txt.new" "$GEN/HOURS.txt"
  echo "gen done: 3 stage(s) in $GEN (RERUN_SHA $RERUN_SHA), see plan.tsv, ORDER.txt, HOURS.txt and the .diff files"
}

static_check() {
  local bad=0 id f
  [ -f "$GEN/plan.tsv" ] || { echo "no $GEN/plan.tsv (run gen)" >&2; return 2; }
  py static "$GEN" "$STAGES" "$RERUN_SHA" || bad=1
  for id in $IDS; do bash -n "$GEN/$id.sh" && echo "bash -n OK  $id" || { echo "bash -n FAIL $id"; bad=1; }; done
  for f in stage-pgage-sf10.sh pgage_driver.sh after_lean_then_pgage.sh; do bash -n "$HERE/$f" && echo "bash -n OK  $f" || { echo "bash -n FAIL $f"; bad=1; }; done
  $PYRUN -c 'import sys; compile(open(sys.argv[1]).read(), "pgage_sf10", "exec"); print("compile OK  pgage_sf10.py")' "$PYF" || bad=1
  cmp -s "$PYF" "$GEN/pgage_helper.py" && echo "helper copy equal to pgage_sf10.py" || { echo "generated pgage_helper.py differs from pgage_sf10.py (run gen)"; bad=1; }
  if [ -f "$HERE/README.md" ]; then   # numbers by script: the README hours block must equal what `hours` prints now
    py hours --markdown > "$HERE/.hours.check" 2>&1
    awk '/<!-- HOURS BEGIN -->/{f=1;next} /<!-- HOURS END -->/{f=0} f' "$HERE/README.md" | cmp -s - "$HERE/.hours.check" && echo "README hours block equals the script's output" || { echo "README hours block differs from the script's output"; bad=1; }
    rm -f "$HERE/.hours.check"
  fi
  [ "$bad" = 0 ] && echo "static: OK" || echo "static: PROBLEM (see above)"
  return "$bad"
}

do_install() {
  local f id t
  static_check > /dev/null 2>&1 || { echo "INSTALL REFUSED: static check fails (run static)" >&2; exit 2; }
  preflight
  [ "${#PROBLEMS[@]}" -eq 0 ] || { print_report; echo "INSTALL REFUSED: ${#PROBLEMS[@]} problem(s); run check" >&2; exit 2; }
  mkdir -p "$DEST" || exit 2
  for f in $IDS $FILES_TOP; do
    t=$f; case "$f" in qPG*) t=$f.sh ;; esac
    [ ! -e "$DEST/$t" ] || { echo "INSTALL REFUSED: $DEST/$t exists already" >&2; exit 2; }
  done
  for f in $IDS $FILES_TOP; do   # all or nothing: every .new is made and checked before one is moved into place
    case "$f" in qPG*) cp "$GEN/$f.sh" "$DEST/$f.sh.new" && bash -n "$DEST/$f.sh.new" && cmp -s "$GEN/$f.sh" "$DEST/$f.sh.new" ;;
      pgage_helper.py|ORDER.txt) cp "$GEN/$f" "$DEST/$f.new" && cmp -s "$GEN/$f" "$DEST/$f.new" ;;
      *) cp "$HERE/$f" "$DEST/$f.new" && bash -n "$DEST/$f.new" && cmp -s "$HERE/$f" "$DEST/$f.new" ;; esac \
      || { rm -f "$DEST"/*.new; echo "could not prepare $f (nothing installed)" >&2; exit 2; }
  done
  for f in $IDS $FILES_TOP; do
    case "$f" in qPG*) mv "$DEST/$f.sh.new" "$DEST/$f.sh" && chmod 755 "$DEST/$f.sh" ;; *.sh) mv "$DEST/$f.new" "$DEST/$f" && chmod 755 "$DEST/$f" ;; *) mv "$DEST/$f.new" "$DEST/$f" ;; esac \
      || { say "STOPPED: mv of $f failed midway: remove $DEST before a new try"; exit 3; }
  done
  printf '%s\n' "$RERUN_SHA" > "$DEST/HARNESS_SHA.new" && mv "$DEST/HARNESS_SHA.new" "$DEST/HARNESS_SHA"
  ( cd "$DEST" && sha256sum qPG01.sh qPG02.sh qPG03.sh pgage_helper.py ORDER.txt pgage_driver.sh HARNESS_SHA > SHA256SUMS.new && mv SHA256SUMS.new SHA256SUMS )
  say "installed qPG01 qPG02 qPG03, helper, driver and waiter into $DEST (RERUN_SHA $RERUN_SHA); nothing started; the go is $GOF (owner), the waiter is armed by hand"
  echo "install done in $DEST. Next (owner's word): touch $GOF, then arm: cd $DEST && setsid nohup bash $DEST/after_lean_then_pgage.sh > waiter.out 2>&1 < /dev/null & echo \$! > waiter.pid"
}

do_verify() {
  local bad=0 id rows=$RESDIR/$ROWSNAME
  [ -f "$DEST/ORDER.txt" ] || { echo "no $DEST/ORDER.txt (not installed here)" >&2; exit 2; }
  if [ -f "$DEST/DONE" ]; then echo "DONE marker: $(cat "$DEST/DONE")"; else echo "NO DONE marker in $DEST (the job is pending, running or was killed: ARMED $(cat "$DEST/ARMED" 2> /dev/null))"; bad=1; fi
  for id in $IDS; do
    grep -qxF "$id" "$DEST/done.list" 2> /dev/null && echo "done.list: $id" || { echo "NOT in done.list: $id"; bad=1; }
    grep -qF "] $id: harness HEAD $RERUN_SHA " "$S" 2> /dev/null && echo "STATUS: $id harness HEAD $RERUN_SHA" || echo "  note: no 'harness HEAD $RERUN_SHA' line for $id (expected for a stage the rep gate skipped)"
  done
  [ "$(git -C "$WT" rev-parse HEAD 2> /dev/null)" = "$RERUN_SHA" ] && echo "worktree $WT still at $RERUN_SHA" || { echo "worktree $WT is not at $RERUN_SHA"; bad=1; }
  [ -f "$REPSTATE" ] && { echo "rep-state ($REPSTATE):"; sed 's/^/  /' "$REPSTATE"; } || echo "no rep-state file $REPSTATE"
  py verify "$RESDIR" "$SF1ROWS" "$REPSTATE" || bad=1
  if [ -f "$rows" ]; then echo "landing input: --rows $ROWSNAME:e85469273:$(shaof "$rows")   ($(grep -c . "$rows") row(s); copy it with scp, compare this sha256 with the copy)"; else echo "no rows file $rows"; bad=1; fi
  [ "$bad" = 0 ] && echo "verify: every stage ran or was skipped by the gate, every cell has its clean or capped row, the env matches" || echo "verify: PROBLEM (see above)"
  return "$bad"
}

case "$MODE" in
  check) echo "PGAGE check (read-only), RERUN_SHA $RERUN_SHA, stages $STAGES, worktree $WT"; preflight
         if [ -f "$GEN/plan.tsv" ]; then for id in $IDS; do [ -f "$GEN/$id.sh" ] && bash -n "$GEN/$id.sh" 2> /dev/null && [ "$(grep -c "^RERUN_SHA=$RERUN_SHA\$" "$GEN/$id.sh")" = 1 ] || problem "generated stage $GEN/$id.sh missing, fails bash -n or has another RERUN_SHA (run gen)"; done
         else note "nothing generated yet in $GEN (run gen)"; fi
         print_report; [ "${#PROBLEMS[@]}" -eq 0 ] && echo "check: no problem" || echo "check: ${#PROBLEMS[@]} problem(s)"; exit 0 ;;
  gen) gen ;;
  static) static_check; exit $? ;;
  install) do_install ;;
  verify) do_verify; exit $? ;;
  hours) py hours; exit 0 ;;
esac
