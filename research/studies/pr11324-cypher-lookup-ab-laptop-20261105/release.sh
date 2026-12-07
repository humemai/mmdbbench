#!/usr/bin/env bash
# REMOVE WHEN: this folder is deleted. release.sh: the release step of the dry run (dry.sh, MEASURE-QUEUE line pr11324-dry). Checks the files of the two dry runs dry-ab and dry-aa (cores 14,15, rounds 0..1, both JDKs) and, only if every check passes,
# removes the two skip markers skip/pr11324-cypher-lookup-ab-laptop-20261105@aa and @ab of the queue folder (SKIPDIR overrides it, tests only). Any failed check: exit 1, nothing removed. A dry run makes no timing claim; this releases on plumbing, arm identity and JDK only.
# Markers are read ANYWHERE on a line (grep -F / -oE without ^ anchors): the lesson of dry run r1 of pr11319 (an unterminated log line ran into the marker line).
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); SKIPDIR=${SKIPDIR:-$R/laptop-night-queue-20261022/skip}; ID=pr11324-cypher-lookup-ab-laptop-20261105
fail() { echo "RELEASE REFUSED: $*"; exit 1; }
sh16=$(awk '$2=="LookupProbe.java"{print substr($1,1,16)}' "$H/SHA256SUMS"); [ -n "$sh16" ] || fail "no LookupProbe.java line in SHA256SUMS"
for PT in ab aa; do
  D=$H/dry-$PT; ROW=$(awk -F'\t' -v p="$PT" '$1==p' "$H/points.tsv"); [ -n "$ROW" ] || fail "no point $PT"
  IFS=$'\t' read -r _ _ _ A_FULL _ B_FULL _ <<< "$ROW"
  grep -qF 'ALLDONE' "$H/dry-$PT.out" 2> /dev/null || fail "no ALLDONE in dry-$PT.out (the run did not finish)"
  [ "$(wc -l < "$D/jars.sha")" = 2 ] || fail "dry-$PT/jars.sha does not have two lines"
  HA=$(awk '$2=="A"{print $1}' "$D/jars.sha"); HB=$(awk '$2=="B"{print $1}' "$D/jars.sha"); [ -n "$HA" ] && [ -n "$HB" ] || fail "dry-$PT/jars.sha is incomplete"
  if [ "$PT" = ab ]; then [ "$HA" != "$HB" ] || fail "ab: arms A and B have the same engine jar hash"; else [ "$HA" = "$HB" ] || fail "aa: arms A and B have different engine jar hashes"; fi
  grep -qF "$(sha256sum "$(ls "$HOME"/build-scratch/jars-"$(echo "$A_FULL" | cut -c1-10)"/arcadedb-lib/arcadedb-engine-*.jar | head -1)" | cut -c1-64)" "$D/jars.sha" || fail "dry-$PT: arm A is not the engine jar of $A_FULL"
  for J in 25 21; do
    O=$D/watch-lookup-jdk$J
    for arm in old new; do
      want=$A_FULL; [ "$arm" = new ] && want=$B_FULL; n=0
      for f in "$O/$arm".*.txt; do [ -s "$f" ] || fail "no $arm run file in dry-$PT jdk$J"; n=$((n + 1))
        grep -qF '# exit 0' "$f" || fail "$f did not exit 0"
        head -1 "$f" | grep -qF "buildNumber = $want" || fail "$f header does not name the arm's commit $want"
        head -1 "$f" | grep -qF "source: LookupProbe.java sha256 $sh16" || fail "$f header names another probe source than SHA256SUMS"
        head -1 "$f" | grep -qF "image: eclipse-temurin:$J-jdk" || fail "$f did not run on the JDK $J image"
        if [ "$J" = 25 ]; then head -1 "$f" | grep -qF 'UseCompactObjectHeaders' || fail "$f: JDK 25 run without compact object headers"; else ! head -1 "$f" | grep -qF 'UseCompactObjectHeaders' || fail "$f: JDK 21 run with compact object headers"; fi
        grep -qF 'RESULT Cypher lookup warm median latency' "$f" || fail "$f has no Cypher gating figure line"
        grep -qF 'RESULT SQL lookup warm median latency' "$f" || fail "$f has no SQL control figure line"
        grep -qF 'CHECK ok Cypher point lookup' "$f" && grep -qF 'CHECK ok SQL point lookup' "$f" || fail "$f: a lookup check is missing"
        ! grep -qF 'CHECK BAD' "$f" || fail "$f has a CHECK BAD line"
      done
      [ "$n" -ge 2 ] || fail "dry-$PT jdk$J $arm has $n run file(s), expected rounds 0 and 1"
    done
  done
done
for id in aa ab; do rm -f "$SKIPDIR/$ID@$id"; done
echo "RELEASED: both dry runs passed every check; skip markers of $ID (aa, ab) removed"
