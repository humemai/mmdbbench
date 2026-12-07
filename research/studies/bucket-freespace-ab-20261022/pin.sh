#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study (README in this folder) is finished and its figures are in the report. pin.sh: assemble ./pin (or $PIN_DIR) from the two engine jars and the wheel, with PIN.txt and SHA256SUMS. Run on the laptop before mini_launch.sh.
#   JAR_A: the merge base 564fcc964f (jars-564fcc964f, as built for the hunts); JAR_B: the PR head 733686c048 (freespace-733686c048/after-lib, built by ../bucket-freespace-20261022/engine-build.sh from `git archive` of the head).
set -eu; H=$(cd "$(dirname "$0")" && pwd); P=${PIN_DIR:-$H/pin}
JAR_A=${JAR_A:-$HOME/build-scratch/jars-564fcc964f/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar}
JAR_B=${JAR_B:-$HOME/build-scratch/freespace-733686c048/after-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar}
WHEEL=${WHEEL:-$HOME/build-scratch/sync-7f65a6e642/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl}   # same wheel as the savepoint-ab pin
for f in "$JAR_A" "$JAR_B" "$WHEEL"; do [ -f "$f" ] || { echo "not found: $f"; exit 1; }; done
has() { python3 -I -c 'import sys,zipfile; print(b"packedScanEnd" in zipfile.ZipFile(sys.argv[1]).read("com/arcadedb/engine/MutablePage.class"))' "$1"; }
hA=$(has "$JAR_A"); hB=$(has "$JAR_B"); [ "$hA" = False ] && [ "$hB" = True ] || { echo "marker packedScanEnd in MutablePage: A=$hA (want False) B=$hB (want True)"; exit 1; }
rm -rf "$P"; mkdir -p "$P/wheel" "$P/engine-A" "$P/engine-B"; cp "$WHEEL" "$P/wheel/"; cp "$JAR_A" "$P/engine-A/"; cp "$JAR_B" "$P/engine-B/"
{ echo "ArcadeData/arcadedb#10577: A = merge base 564fcc964f, B = PR head 733686c048 (the same wheel, only the engine jar differs)"
  echo "engine A: $JAR_A  sha256 $(sha256sum "$JAR_A" | cut -d' ' -f1) bytes $(stat -c %s "$JAR_A")  packedScanEnd in MutablePage: $hA"
  echo "engine B: $JAR_B  sha256 $(sha256sum "$JAR_B" | cut -d' ' -f1) bytes $(stat -c %s "$JAR_B")  packedScanEnd in MutablePage: $hB"
  echo "wheel: $WHEEL  sha256 $(sha256sum "$WHEEL" | cut -d' ' -f1)"; echo "pinned $(date -Is)"; } > "$P/PIN.txt"
( cd "$P" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS ); cat "$P/PIN.txt"
