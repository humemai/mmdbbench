#!/usr/bin/env bash
# REMOVE WHEN: this folder is deleted. split.sh LO HI [N=7]: the second (third ...) round of the bisect. Prints N evenly spaced states strictly between state LO (last point that is not slow)
# and state HI (first slow point), with their jar status read live and the build-engine-jars command for the missing ones. Nothing is dispatched or queued here.
set -eu
H=$(cd "$(dirname "$0")" && pwd); LO=${1:?LO state}; HI=${2:?HI state}; N=${3:-7}; B=$HOME/build-scratch
n=$(( HI - LO - 1 )); [ "$n" -ge 1 ] || { echo "no state between $LO and $HI: the culprit is state $HI (or the merge it is, see states.tsv)"; exit 0; }
[ "$N" -gt "$n" ] && N=$n
printf 'states %s..%s hold %s candidates between them; %s points:\n' "$LO" "$HI" "$n" "$N"
for i in $(seq 1 "$N"); do
  s=$(( LO + (i * (HI - LO) + (N + 1) / 2) / (N + 1) )); [ "$s" -le "$LO" ] && s=$(( LO + 1 )); [ "$s" -ge "$HI" ] && s=$(( HI - 1 ))
  awk -F'\t' -v s="$s" -v b="$B" 'BEGIN{OFS="\t"} $1==s && $1!="state" { j="no"; if (system("[ -d " b "/jars-" $3 "/arcadedb-lib ] || [ -d " b "/tb-lib/" $3 "/arcadedb-lib ]")==0) j="yes";
    printf "s%03d\tsha10 %s\t%s\tcy%s vec%s ix%s\tjars %s\t%s\n", $1, $3, $5, $7, $8, $10, j, substr($12,1,90);
    if (j=="no") printf "   gh workflow run build-engine-jars.yml -R humemai/arcadedb-embedded-python -f repository=ArcadeData/arcadedb -f ref=%s -f exclude-ha-raft-shaded=true\n", $4 }' "$H/states.tsv"
done
