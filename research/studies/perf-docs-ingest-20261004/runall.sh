#!/usr/bin/env bash
# The balanced-profile measurement set (2026-10-04, after the 06:19Z switch). One container or one Python
# process at a time, cores 4-5. Every output starts with the profile; a run that sees anything but
# "balanced" stops the script.
cd "$(dirname "$0")"
PY=$REPOS/humemai/arcadedb-embedded-python/.venv/bin/python
DB=~/build-scratch/perf-docs/py
chk() { p=$(powerprofilesctl get); [ "$p" = balanced ] || { echo "PROFILE $p, stopping"; exit 3; }; }
stamp() { echo "# $(date -u +%FT%TZ) powerprofile=$(powerprofilesctl get)"; }
J() { chk; local out=$1; shift; ERRLINES=30 timeout 3000 ./run.sh "$@" > "out/$out" 2>&1; echo "[$(date -u +%TZ)] $out rc=$?"; }

ALL=typed,schemaless,nowal,tx1k,tx100k,buildonly,json,async,typedidx
PIN=typed,schemaless,nowal,buildonly,json,typedidx
# 1-2. the pin against newest main, both JDKs
J cost-oct-jdk25.txt  src/DocIngestCost.java oct 25 1000000 3 $PIN
J cost-ce10-jdk25.txt src/DocIngestCost.java ce10 25 1000000 3 $ALL
J cost-oct-jdk21.txt  src/DocIngestCost.java oct 21 1000000 3 $PIN
J cost-ce10-jdk21.txt src/DocIngestCost.java ce10 21 1000000 3 $ALL
# 3. the commit that moved it: 62124466c9 (in #8677) against its parent aeb3a745f6
J bisect-aeb3a745f6-jdk25.txt src/DocIngestCost.java ~/build-scratch/perf-docs/lib-aeb3a745f6 25 1000000 3 typed,json
J bisect-62124466c9-jdk25.txt src/DocIngestCost.java ~/build-scratch/perf-docs/lib-62124466c9 25 1000000 3 typed,json
J bisect-aeb3a745f6-jdk21.txt src/DocIngestCost.java ~/build-scratch/perf-docs/lib-aeb3a745f6 21 1000000 3 typed,json
J bisect-62124466c9-jdk21.txt src/DocIngestCost.java ~/build-scratch/perf-docs/lib-62124466c9 21 1000000 3 typed,json
# 4. JFR of the timed loop, newest main and the pin, typed and json arms (last rep recorded)
JOPTS=-Djfr.name=ce10-typed-jdk25 J jfr-ce10-typed-jdk25.txt src/DocIngestCost.java ce10 25 1000000 1 typed typed
JOPTS=-Djfr.name=ce10-json-jdk25  J jfr-ce10-json-jdk25.txt  src/DocIngestCost.java ce10 25 1000000 1 json json
JOPTS=-Djfr.name=oct-typed-jdk25  J jfr-oct-typed-jdk25.txt  src/DocIngestCost.java oct 25 1000000 1 typed typed
# 5. the comparator under the same Java harness
J sqlite-jdk25.txt src/DocIngestSqlite.java ~/build-scratch/perf-docs/lib-ce10-sqlite 25 1000000 3
J sqlite-jdk21.txt src/DocIngestSqlite.java ~/build-scratch/perf-docs/lib-ce10-sqlite 21 1000000 3
# 6. the lane's Python path, pin engine against a fixed engine, interleaved (one rep per process)
{ stamp; for r in 1 2 3; do
  for pp in ~/build-scratch/perf-docs/pyoct ""; do chk
    ARMS=harness PYTHONPATH=$pp timeout 1800 taskset -c 4-5 $PY src/py_split.py 2000000 1 $DB 2>&1 | grep -a -o -E "engine build [0-9a-f]+|RESULT.*"
  done; done; stamp; } > out/py_lane_pin_vs_fixed.txt; echo "[$(date -u +%TZ)] py_lane rc=$?"
# 7. where the fixed path's time goes, through Python
{ stamp; chk; ARMS=feed,dumps,parse,harness timeout 3000 taskset -c 4-5 $PY src/py_split.py 2000000 3 $DB 2>&1 | grep -a -o -E "engine build.*|RESULT.*"; stamp; } > out/py_split-b22b5e9954.txt; echo "[$(date -u +%TZ)] py_split rc=$?"
# 8. feeds per engine style, the lane's SQLite path, and the cheaper ArcadeDB feeds (columnar prototype included)
{ stamp; chk; PYTHONPATH=~/build-scratch/perf-docs/pycol timeout 3000 taskset -c 4-5 $PY src/py_feed.py 2000000 3 $DB \
    tuples,tuples+dict,records+dict,frames,frame_json,load_today,load_zip,load_json,load_cols,load_sqlite 2>&1 | grep -a -o -E "engine build.*|RESULT.*"; stamp; } > out/py_feed-b22b5e9954.txt; echo "[$(date -u +%TZ)] py_feed rc=$?"
echo ALL-DONE
