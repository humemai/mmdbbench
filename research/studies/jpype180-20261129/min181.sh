#!/usr/bin/env bash
# JPype 1.8.1 (the fix of jpype#1612/#1613): repro_min.py cases, repro_proxy.py, repro_conversion.py; one process each.
set -u
ulimit -c 0
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$here/logs" "$here/cwd/min181"
cd "$here/cwd/min181" || exit 1
out="$here/min181.tsv"
: > "$out"
jp=1.8.1
for py in 3.10 3.11 3.12 3.14 3.15; do
    uv run --no-project --python "$py" --with "jpype1==$jp" python -c 'import jpype' > "$here/logs/warm-min181-$py.log" 2>&1 || { printf '%s\t%s\t-\tNOENV\n' "$py" "$jp" >> "$out"; continue; }
    for c in stopiteration ctrl_c classinit raise_stmt; do
        log="$here/logs/min181-$py-$c.log"
        flock -s $BUILD_SCRATCH/laptop-timed.lock nice -n 19 taskset -c 12-15 timeout -k 10 120 uv run --offline --no-project --python "$py" --with "jpype1==$jp" python -X faulthandler "$here/repro_min.py" "$c" > "$log" 2>&1 < /dev/null
        rc=$?
        printf '%s\t%s\t%s\t%s\t%s\n' "$py" "$jp" "$c" "$rc" "$(grep -a -m1 -E '^RESULT|Fatal Python error|fatal error' "$log" | cut -c1-120)" >> "$out"
    done
    for s in repro_proxy.py repro_conversion.py; do
        log="$here/logs/min181-$py-${s%.py}.log"
        flock -s $BUILD_SCRATCH/laptop-timed.lock nice -n 19 taskset -c 12-15 timeout -k 10 120 uv run --offline --no-project --python "$py" --with "jpype1==$jp" python -X faulthandler "$here/$s" > "$log" 2>&1 < /dev/null
        rc=$?
        printf '%s\t%s\t%s\t%s\t%s\n' "$py" "$jp" "$s" "$rc" "$(grep -a -m1 -E 'StopIteration|Error|Fatal Python error|fatal error' "$log" | cut -c1-120)" >> "$out"
    done
done
echo "done: $out"
