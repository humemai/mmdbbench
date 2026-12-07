#!/usr/bin/env bash
# One process at a time, each at nice 19, databases on disk under $D/work (removed at the end). Raw JSON lines go to $D/raw.
set -u
D=$BUILD_SCRATCH/native-mem-370
RAW=$D/raw
W=$D/work
mkdir -p "$RAW" "$W" || exit 2
: > "$RAW/memcmp.jsonl"
: > "$RAW/smaps.jsonl"
run() { # label wheelspec script args... (wheelspec empty for the bare interpreter)
  local label=$1 whl=$2 script=$3; shift 3
  local with=()
  [ -n "$whl" ] && with=(--with "$whl")
  local d="$W/$label-$RANDOM"; mkdir -p "$d"
  nice -n 19 uv run --no-project --python 3.12 ${with[@]+"${with[@]}"} python -I "$script" "$@" "$d" 2> "$RAW/err-$label.txt" || echo "FAILED $label rc=$?" >> "$RAW/failed.txt"
}
# arms: label|wheel
ARMS=("python|" "arcadedb-native-26.11.1.post2|arcadedb==26.11.1.post2" "arcadedb-native-26.11.1|arcadedb==26.11.1" "arcadedb-native-26.12.1.dev2|arcadedb==26.12.1.dev2" "arcadedb-jvm-26.11.1.post2|arcadedb-jvm==26.11.1.post2")
for i in w0 r1 r2 r3; do
  for arm in "${ARMS[@]}"; do
    label=${arm%%|*}; whl=${arm#*|}
    line=$(run "$label" "$whl" "$D/memcmp.py" "$label") || true
    # memcmp.py takes (engine, dir): the helper appended the dir last, so the label sits before it
    printf '%s\n' "$line" | sed "s/^{/{\"run\": \"$i\", /" >> "$RAW/memcmp.jsonl"
  done
done
for i in 1 2 3; do
  for mode in cum delta; do
    line=$(run "smaps-$mode" "arcadedb==26.11.1.post2" "$D/smapsprobe.py" "$mode") || true
    printf '%s\n' "$line" | sed "s/^{/{\"run\": \"$i\", /" >> "$RAW/smaps.jsonl"
  done
done
run "jvmprobe" "arcadedb-jvm==26.11.1.post2" "$D/jvmprobe.py" > "$RAW/jvmprobe.json"
[ "$W" = "$D/work" ] && rm -rf -- "$W"
echo done
