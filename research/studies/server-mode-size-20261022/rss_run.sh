#!/usr/bin/env bash
# rss_run.sh WORKDIR OUT.jsonl: 5 fresh processes per configuration, on cores 4-7 (nice), one at a time
W=$1; OUTF=$2; R=$(dirname "$0"); : > "$OUTF"
for cfg in "pkg-core db" "pkg-full db" "pkg-full http" "pkg-full plugins"; do set -- $cfg
  for i in 1 2 3 4 5; do taskset -c 4-7 nice -n 10 uv run --no-project --python 3.12 --with jpype1 python -I "$R/rss_probe.py" "$W/$1" "$2" 2>>"$W/rss.err" | tail -1 >> "$OUTF"; done
done
