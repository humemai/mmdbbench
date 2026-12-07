#!/usr/bin/env bash
# Runs repro_min.py for every Python, JPype release, and case; one process each; records the exit code.
set -u
ulimit -c 0
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$here/logs" "$here/cwd/min"
cd "$here/cwd/min" || exit 1
out="$here/min.tsv"
: > "$out"
for py in 3.11 3.12 3.13 3.14 3.15; do
    for jp in 1.7.1 1.8.0; do
        [ "$py" = 3.15 ] && [ "$jp" = 1.7.1 ] && continue
        uv run --no-project --python "$py" --with "jpype1==$jp" python -c 'import jpype' > "$here/logs/warm-min-$py-$jp.log" 2>&1 || { printf '%s\t%s\t-\tNOENV\n' "$py" "$jp" >> "$out"; continue; }
        for c in stopiteration ctrl_c classinit raise_stmt; do
            log="$here/logs/min-$py-$jp-$c.log"
            flock -s $BUILD_SCRATCH/laptop-timed.lock nice timeout -k 10 120 uv run --offline --no-project --python "$py" --with "jpype1==$jp" python -X faulthandler "$here/repro_min.py" "$c" > "$log" 2>&1 < /dev/null
            rc=$?
            printf '%s\t%s\t%s\t%s\t%s\n' "$py" "$jp" "$c" "$rc" "$(grep -a -m1 -E '^RESULT|Fatal Python error|fatal error' "$log" | cut -c1-120)" >> "$out"
        done
    done
done
cat "$out"
