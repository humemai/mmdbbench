#!/usr/bin/env bash
# Mini. Drop the older snakeyaml (2.4, pulled by the gremlin module's dependency graph) from the four MongoDB class paths, so each has one.
set -euo pipefail
V="$HOME/build-scratch/arcadedb-13096/v3"
for t in 11373-before-jdk25 11373-before-jdk21 11373-cur-jdk25 11373-cur-jdk21; do
  f="$V/jars/$t/snakeyaml-2.4.jar"
  [ -f "$f" ] && rm -- "$f"
  echo "$t: $(ls "$V/jars/$t" | grep -c '^snakeyaml') snakeyaml left: $(ls "$V/jars/$t" | grep '^snakeyaml')"
done
