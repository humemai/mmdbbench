#!/usr/bin/env bash
# Extra runs: the section breakdown for the previous native release, and one run with the isolate's GC log on. One process at a time, nice 19.
set -u
D=$BUILD_SCRATCH/native-mem-370
RAW=$D/raw
W=$D/work
mkdir -p "$W" || exit 2
: > "$RAW/smaps-26.11.1.jsonl"
for i in 1 2 3; do
  d="$W/prev-$i"; mkdir -p "$d"
  nice -n 19 uv run --no-project --python 3.12 --with arcadedb==26.11.1 python -I "$D/smapsprobe.py" cum "$d" 2>> "$RAW/err-extra.txt" | sed "s/^{/{\"run\": \"$i\", /" >> "$RAW/smaps-26.11.1.jsonl"
done
d="$W/gc"; mkdir -p "$d"
ARCADEDB_NATIVE_ISOLATE_ARGS="-XX:+PrintGC" nice -n 19 uv run --no-project --python 3.12 --with arcadedb==26.11.1.post2 python -I "$D/memcmp.py" arcadedb-native-printgc "$d" > "$RAW/printgc.txt" 2>> "$RAW/err-extra.txt"
ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx64m -XX:+PrintGC" nice -n 19 uv run --no-project --python 3.12 --with arcadedb==26.11.1.post2 python -I "$D/memcmp.py" arcadedb-native-printgc-xmx64m "$d-b" > "$RAW/printgc-xmx64m.txt" 2>> "$RAW/err-extra.txt"
[ "$W" = "$D/work" ] && rm -rf -- "$W"
echo done
