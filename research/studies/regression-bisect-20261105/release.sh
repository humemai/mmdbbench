#!/usr/bin/env bash
# REMOVE WHEN: this folder is deleted. release.sh [OUT=dry-s072]: the release step of the dry run (queue_lines.txt, MEASURE-QUEUE line regression-bisect-dry). Checks the dry run's files and, only if every check passes,
# removes the nine skip markers skip/regression-bisect-20261105@<id> of the queue folder (SKIPDIR overrides it, tests only). Any failed check: exit 1, nothing removed. A dry run makes no timing claim; this releases on plumbing and arm identity only.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); OUTN=${1:-dry-s072}; D=$H/$OUTN; PT=s072
SKIPDIR=${SKIPDIR:-$R/laptop-night-queue-20261022/skip}; SWE=$R/regression-sweep-07c0cc742b-laptop-20261105
fail() { echo "RELEASE REFUSED: $*"; exit 1; }
ROW=$(awk -F'\t' -v p="$PT" '$1==p' "$H/points.tsv"); [ -n "$ROW" ] || fail "no point $PT"
IFS=$'\t' read -r _ _ _ A_FULL _ B_FULL _ <<< "$ROW"
grep -q '^ALLDONE' "$H/$OUTN.out" 2> /dev/null || fail "no ALLDONE line in $OUTN.out (the run did not finish)"
[ "$(wc -l < "$D/jars.sha")" = 2 ] || fail "jars.sha does not have two lines"
HA=$(awk '$2=="A"{print $1}' "$D/jars.sha"); HB=$(awk '$2=="B"{print $1}' "$D/jars.sha")
[ -n "$HA" ] && [ -n "$HB" ] && [ "$HA" != "$HB" ] || fail "arms A and B do not have two distinct engine jar hashes"
[ "$HA" = "$(awk '$2=="A"{print $1}' "$SWE/jars.sha")" ] || fail "arm A jar is not the sweep's A jar"
for spec in "watch-lookup LookupProbe.java RESULT Cypher lookup warm median latency" "watch-vector WatchProbe.java RESULT vector search top-10 p50"; do
  set -- $spec; set=$1; src=$2; shift 2; fig="$*"; sh16=$(awk -v f="$src" '$2==f{print substr($1,1,16)}' "$H/SHA256SUMS")
  for arm in old new; do
    want=$A_FULL; [ $arm = new ] && want=$B_FULL; n=0
    for f in "$D/$set-jdk25/$arm".*.txt; do [ -s "$f" ] || fail "no $arm run file in $set-jdk25"; n=$((n + 1))
      grep -q '^# exit 0' "$f" || fail "$f did not exit 0"
      head -1 "$f" | grep -q "buildNumber = $want" || fail "$f header does not name the arm's commit $want"
      head -1 "$f" | grep -q "source: $src sha256 $sh16" || fail "$f header names another probe source than SHA256SUMS"
      grep -q "^$fig" "$f" || fail "$f has no '$fig' line"
    done
    [ "$n" -ge 2 ] || fail "$set-jdk25 $arm has $n run file(s), expected rounds 0 and 1"
  done
done
for id in $(awk -F'\t' 'NR>2 && $1!="id"{print $1}' "$H/points.tsv"); do rm -f "$SKIPDIR/regression-bisect-20261105@$id"; done
echo "RELEASED: dry run $OUTN passed every check; skip markers of regression-bisect-20261105 removed"
