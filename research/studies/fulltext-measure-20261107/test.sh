#!/usr/bin/env bash
# REMOVE WHEN: the fulltext-measure-20261107 study is reported or dropped. WRITTEN 2026-11-07, NOT RUN. Quick mode of the dev loop, run by the queue line ftm-test after build.sh. NO DATASET NEEDED: it generates a 300-document BEIR-shaped mini corpus.
# Steps (each logged, the exit status is 1 when any step failed, every step still runs): metric self test; compile() check of the two Python files and score.py; FTS5 availability; mini smoke of every Java class and both Python baselines
# (arcade and lucene relevance and latency, fts5 and tantivy, freshness 20 reps, churn seed 1 n 40, hybrid 2000 docs, dialect build and run with embedded SQL and Cypher); score.py on the smoke output.
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
CP=$(cp_of):$BASE/classes25; J=$(jdkdir 25)/bin/java; JF=$(jflags_of 25 1g)
T=$BASE/test; rm -rf "$T"; mkdir -p "$T/data/mini/qrels" "$T/out" "$T/work"; rc=0
step() { echo "=== $* ($(date -u +%FT%TZ)) ==="; "$@"; local s=$?; echo "=== exit $s ==="; [ $s = 0 ] || rc=1; return 0; }
jv() { # jv CLASS ARGS...
  # shellcheck disable=SC2086
  timeout 600 taskset -c "$CPUS" "$J" $JF -Dftm.engine.build="$ENGINE_BUILD" -cp "$CP" "$@"
}
step jv Common selftest
for f in py_baselines.py pg_client.py score.py; do step uv run --no-project python -I -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec"); print("compile ok", sys.argv[1])' "$H/$f"; done
step uv run --no-project python -I "$H/py_baselines.py" check
uv run --no-project python -I - "$T/data/mini" << 'EOF'
import json, random, sys
d = sys.argv[1]; r = random.Random(5); voc = [f"w{i}" for i in range(400)]
docs = []
with open(d + "/corpus.jsonl", "w") as f:
    for i in range(300):
        words = r.sample(voc, 25); docs.append(words)
        f.write(json.dumps({"_id": f"d{i}", "title": f"title {words[0]}", "text": " ".join(words)}) + "\n")
with open(d + "/queries.jsonl", "w") as f, open(d + "/qrels/test.tsv", "w") as q:
    q.write("query-id\tcorpus-id\tscore\n")
    for i in range(20):
        src = docs[i * 7]; f.write(json.dumps({"_id": f"q{i}", "text": " ".join(src[1:4]) + " what's this?"}) + "\n")
        q.write(f"q{i}\td{i * 7}\t1\n"); q.write(f"q{i}\td{(i * 7 + 1) % 300}\t0\n")
EOF
M=$T/data/mini
for e in arcade lucene; do for an in std en; do step jv Rel a $e $an "$M" mini "$T/out/a" 100,full 2 0 0 "$T/work"; done; done
for e in fts5 tantivy; do for an in std en; do step taskset -c "$CPUS" uv run --no-project --with tantivy==$TANTIVY_PIN python -I "$H/py_baselines.py" a $e $an "$M" mini "$T/out/a" full 2 0 0 "$T/work"; done; done
step jv Rel mem arcade std "$M" mini "$T/out/e" after 0 "$T/work"
step jv Correct fresh "$T/work" "$T/out/c" 20 500
step jv Correct churn "$T/work" "$T/out/d" 1 40
step jv Hybrid "$T/work" "$T/out/f" 2000 10 20 1
step jv Dialect build "$T/work" "$M" mini 0
step jv Dialect run "$T/work" "$M" mini "$T/out/g" 20
step uv run --no-project python -I "$H/score.py" --out "$T/out" --data "$T/data" --smoke
echo "test.sh: rc=$rc"; exit $rc
