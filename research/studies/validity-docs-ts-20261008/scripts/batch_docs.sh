#!/usr/bin/env bash
# batch_docs.sh: the documents differential over sizes and flavors, both builds, JDK 25. One JVM at a time on cores 6-7.
cd $REPOS/humemai/arcadedb-embedded-python
for n in 0 1 2 50000; do
  for fl in tpch nulls edge skew; do
    [ "$n" -le 2 ] && [ $fl = skew ] && continue
    uv run --no-config --with duckdb --with numpy python -W ignore .notes/bench/repros/validity-docs-ts-20261006/scripts/docs_scn.py $n $fl 1 main,off 25 2>&1 | grep -v "^  sql"
  done
done
