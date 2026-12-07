#!/usr/bin/env python3
"""mkstudy.py: writes the two A/B study folders for the upstream fixes of 2026-10-25 (env.sh, build.sh, pairs.txt, run_ab.sh, summ.py) from one template.
Run once; the README.md and the Java program of each study are written by hand beside it."""
import os, stat, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUDIES = {
  "10704-fix-ab-laptop-20261025": dict(issue="10704", prog="VecDefaultBeam.java", args="100000 300", jdk="25", xmx="2g", mem="3g", jvmflags="", datadir="$HOME/bench-data/dense1m",
      head=r"default beam", nrounds="12", maxr="20", what="LSM_VECTOR default search beam (SIFT 100k)"),
  "10661-fix-ab-laptop-20261025": dict(issue="10661", prog="PendingInsertGC.java", args="600000 10000", jdk="21", xmx="3g", mem="4g",
      jvmflags="-XX:+UseSerialGC -Xmn48m", datadir="", head=r"young GC pauses", nrounds="14", maxr="30", what="pending-insert young-GC copy work"),
}
ENV = '''# sourced by build.sh, run_ab.sh. REMOVE WHEN: the upstream PR for #{issue} is merged or withdrawn (README in this folder).
REPO=$HOME/repos/humemai/arcadedb-embedded-python
SW=$H/../regression-sweep-66e6cadca0-20261021            # the laptop sweeps' own run1.sh (docker, javac + java, cores from $CORES) and ab_jsonl.py (A = "old", B = "new")
RUN1=$SW/run1.sh; AJ=$SW/ab_jsonl.py
PROG=$H/{prog}; PROG_ARGS="{args}"
TEMPLATE_LIB=${{TEMPLATE_LIB:-$HOME/build-scratch/jars-66e6cadca0/arcadedb-lib}}   # a built library = this lib with its engine jar replaced by the one built here (same lineage, 26.11.1-SNAPSHOT)
LIBROOT=$HOME/build-scratch/uf-lib
NOISE=$HOME/build-scratch/laptop_noise.jsonl
libdir() {{ local d; for d in "$LIBROOT/$1/arcadedb-lib" "$HOME/build-scratch/jars-$1/arcadedb-lib"; do [ -d "$d" ] && {{ echo "$d"; return 0; }}; done; return 1; }}
pair_shas() {{ awk -F'\\t' -v p="$1" '$1==p {{print $2, $3}}' "$H/pairs.txt"; }}
'''
BUILD = '''#!/usr/bin/env bash
# REMOVE WHEN: the upstream PR for #{issue} is merged or withdrawn.
# build.sh SHA10: engine jar of one commit, then a library dir for run1.sh. Run it ONLY through tools/quiet_build.sh (one build per job):
#   NEED_GB=7 JOB_MEM_GB=8 HEAVY_CPUS=8-13 bash ../../tools/quiet_build.sh bash build.sh c5dc1111cc
# NEED_GB 7 = the Maven container's own cap (-m 6g, MAVEN_OPTS -Xmx3g, off cores 6-7 and the P-cores: --cpuset-cpus 8-13) plus 1 GB for git and the docker client.
# Output: worktree ~/build-scratch/wt-uf-SHA, log ~/build-scratch/uf-build-SHA.log, library ~/build-scratch/uf-lib/SHA/arcadedb-lib (hard links to the template, only the engine jar is new).
# Same recipe as traversal-bisect-20261023/build.sh (docker maven:3.9-eclipse-temurin-21, ./mvnw -pl engine -am package -DskipTests). Nothing here times anything.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
S=${{1:?sha10}}; W=$HOME/build-scratch/wt-uf-$S; LOG=$HOME/build-scratch/uf-build-$S.log; L=$LIBROOT/$S/arcadedb-lib
[ -d "$L" ] && {{ echo "uf-lib $S exists: $(sha256sum "$L"/arcadedb-engine-*.jar | cut -c1-16)"; exit 0; }}
FULL=$(git -C "$REPO" rev-parse --verify "$S^{{commit}}")
[ -d "$W" ] || git -C "$REPO" worktree add --detach "$W" "$FULL" >/dev/null
[ "$(git -C "$W" rev-parse HEAD)" = "$FULL" ] || {{ echo "worktree $W is not at $FULL"; exit 1; }}
G=$(git -C "$W" rev-parse --path-format=absolute --git-common-dir)
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 8-13 -m 6g --memory-swap 6g -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" \\
  -v "$HOME/.m2:/tmp/h/.m2" -v "$W:$W" -v "$G:$G" -w "$W" maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > "$LOG" 2>&1 || {{ echo "BUILD FAILED $S"; tail -8 "$LOG"; exit 1; }}
J=$(ls "$W"/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1); [ -n "$J" ] || {{ echo "no engine jar for $S"; exit 1; }}
BN=$(unzip -p "$J" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true); case "$BN" in *"$FULL"*) ;; *) echo "engine jar stamp '$BN' does not name $FULL"; exit 1;; esac
[ -d "$TEMPLATE_LIB" ] || {{ echo "no template lib $TEMPLATE_LIB"; exit 1; }}
T=$LIBROOT/$S.tmp; rm -rf "$T"; mkdir -p "$T/arcadedb-lib"; cp -al "$TEMPLATE_LIB/." "$T/arcadedb-lib/"
E1=$(ls "$T"/arcadedb-lib/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1); rm -f "$E1"; cp "$J" "$(dirname "$E1")/$(basename "$E1")"
echo "commit $FULL; template $TEMPLATE_LIB; engine jar sha256 $(sha256sum "$J" | cut -c1-64)" > "$T/BUILD-INFO.txt"; mv "$T" "$LIBROOT/$S"
echo "BUILT $S ($BN) $(cat "$LIBROOT/$S/BUILD-INFO.txt")"
'''
RUN = '''#!/usr/bin/env bash
# REMOVE WHEN: the upstream PR for #{issue} is merged or withdrawn. Study: {what}; A = upstream main, B = main + the fix (pairs.txt), rule in README.md (written before any run).
# Queue study (laptop-night-queue-20261022): `{name} OUT=ab`. Resumable (finished runs are skipped), deadline-aware (NIGHT_DEADLINE, set by the queue runner; exit 75 = paused, the next runner start resumes), exit 0 = ALLDONE,
# 1 = a pinned jar changed or a round failed 3 times, 2 = a library is missing and its build failed. Missing libraries are built here through tools/quiet_build.sh (build.sh, about 5-10 min each).
# Protocol of the laptop studies (traversal-bisect-20261023/run_ab.sh): ABBA (even rounds A,B; odd rounds B,A), round 0 dropped by ab.py, cores 6-7 nice 0, container -m {mem} / -Xmx{xmx}, rounds 0..NROUNDS (default {nrounds}),
# then +2 until the headline figure (grep -E '{head}') has >= 10 clean pairs, at most MAXR (default {maxr}); every figure goes through tools/ab.py --noise. Each ROUND holds the shared timed lock
# (night_take / night_release) and each ARM runs behind night_arm_gate (cools the second arm to within 2 C of the first, DECISIONS #214).
# Env: OUT (default ab), NROUNDS, MAXR, CORES (default 6-7; dry runs only), NIGHT_DRY=1 (no gates, dry runs: no timing claim), NIGHT_LOCK (dry runs: a scratch lock), PAIR (default fix), JDK (default {jdk}).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
PAIR=${{PAIR:-fix}}; JDK=${{JDK:-{jdk}}}; N=${{NROUNDS:-{nrounds}}}; MAX=${{MAXR:-{maxr}}}; CORES=${{CORES:-6-7}}; T0=${{CORES%-*}}; T1=${{CORES#*-}}; TOOLS=$H/../../tools
OUT=${{OUT:-ab}}; case $OUT in /*) ;; *) OUT=$H/$OUT;; esac; O=$OUT; mkdir -p "$O"
export NIGHT_DEADLINE=${{NIGHT_DEADLINE:-$(( $(date +%s) + 8 * 3600 ))}}
set -- $(pair_shas "$PAIR"); SA=${{1:-}}; SB=${{2:-}}; [ -n "$SB" ] || {{ echo "unknown pair $PAIR"; exit 2; }}
ensure() {{ libdir "$1" > /dev/null || NEED_GB=7 JOB_MEM_GB=8 HEAVY_CPUS=8-13 bash "$TOOLS/quiet_build.sh" bash "$H/build.sh" "$1" > "$H/build-$1.log" 2>&1; libdir "$1"; }}
LA=$(ensure "$SA") || {{ echo "no library for A $SA (see build-$SA.log)"; exit 2; }}
LB=$(ensure "$SB") || {{ echo "no library for B $SB (see build-$SB.log)"; exit 2; }}
EA=$(ls "$LA"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1); EB=$(ls "$LB"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
PIN="$(sha256sum "$EA" | cut -c1-64) A $SA
$(sha256sum "$EB" | cut -c1-64) B $SB
$(sha256sum "$PROG" | cut -c1-64) {prog}"
if [ -s "$O/jars.sha" ]; then [ "$(cat "$O/jars.sha")" = "$PIN" ] || {{ echo "pinned jar changed since the first round: stop (jars.sha)"; exit 1; }}; else echo "$PIN" > "$O/jars.sha"; fi
printf 'pair %s: A %s (%s) B %s (%s)\\njdk %s image eclipse-temurin:%s-jdk, args %s, flags {jvmflags}, heap -Xmx{xmx} in {mem}, cores %s nice 0\\n%s; %s\\n' "$PAIR" "$SA" "$LA" "$SB" "$LB" "$JDK" "$JDK" "$PROG_ARGS" "$CORES" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" > "$O/arms.info"
thr() {{ echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }}
temp() {{ echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }}
EMPTY=0
one() {{ local arm=$1 k=$2 lib f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  if [ "$arm" = old ]; then lib=$LA; else lib=$LB; fi
  night_arm_gate || return 1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  # shellcheck disable=SC2086
  ( export CORES NICE=0 XMX={xmx} MEM={mem} TMO=1800 GATE_WAIT=${{GATE_WAIT:-1800}} JVMFLAGS="{jvmflags}"{datadir_env}
    "$RUN1" "$PROG" "$lib" "$JDK" "$f" $PROG_ARGS > /dev/null 2>&1 )
  echo "{{\\"t0\\": $t0, \\"t1\\": $(date +%s.%N), \\"pkg_c\\": $p0, \\"throttle_ms\\": $(( $(thr) - m0 ))}}" > "$f.meta"
  grep -q '^# exit 0' "$f.txt" 2>/dev/null || {{ rm -f "$f".txt "$f".meta "$f".raw "$f".stderr; return 1; }}   # SKIPPED (memory gate), a crash, a timeout: the round is redone
  if ! grep -q '^RESULT' "$f.txt"; then EMPTY=$((EMPTY + 1)); rm -f "$f".meta; mv "$f.txt" "$f.empty.$EMPTY" 2> /dev/null
    [ "$EMPTY" -ge 3 ] && {{ echo "$(date +%T) 3 runs in a row without a RESULT line: stop (empty-run guard)"; exit 4; }}; return 1; fi
  EMPTY=0; echo "$(date +%T) $PAIR jdk$JDK $arm round $k done"; }}
analyse() {{ rm -rf "$O/jsonl"; env -u AB_COLS python3 "$AJ" "$O" > /dev/null 2>&1; : > "$O/ab-verdicts.log"
  [ -s "$O/jsonl/keys.txt" ] || return 0
  while IFS=$'\\t' read -r i key; do echo "== $key" >> "$O/ab-verdicts.log"; python3 "$TOOLS/ab.py" "$O/jsonl/$i.jsonl" --noise "$NOISE" >> "$O/ab-verdicts.log" 2>&1; done < "$O/jsonl/keys.txt"; }}
head_clean() {{ awk '/^== /{{p=($0 ~ /{head}/)}} p && /clean pairs/{{c=$3; gsub(",","",c)}} END{{print c+0}}' "$O/ab-verdicts.log"; }}
pair() {{ local k=$1 tries=0
  while :; do
    night_take || {{ echo "$(date +%T) deadline: round $k not started"; analyse; exit 75; }}
    if [ $((k % 2)) = 0 ]; then one old "$k" && one new "$k"; else one new "$k" && one old "$k"; fi && {{ night_release; return 0; }}
    night_release; rm -f "$O"/old.$k.* "$O"/new.$k.*; tries=$((tries + 1))
    [ "$tries" -ge 3 ] && {{ echo "$(date +%T) round $k failed 3 times: stop"; analyse; exit 1; }}
    [ "$(night_now)" -ge $(( NIGHT_DEADLINE + 1800 )) ] && {{ echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }}
    echo "$(date +%T) round $k failed (try $tries), redo in 60 s"; sleep 60
  done; }}
for k in $(seq 0 "$N"); do pair "$k"; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do [ "$(head_clean)" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; python3 "$H/summ.py" "$O" > "$O/summary.txt" 2>&1
{{ cat "$O/summary.txt"; grep -E "^==|clean pairs|median ratio|VERDICT|COLLISION" "$O/ab-verdicts.log"; }} > "$O/ab.txt"; cat "$O/ab.txt"; echo ALLDONE
'''
SUMM = '''#!/usr/bin/env python3
"""summ.py DIR: the RESULT lines of the arms, round 0 dropped, A (old) against B (new): per line the median of A, the median of B and the median of the per-round ratios B/A.
Lines without a time unit (counts, MB, recall) are not figures for ab.py; this shows them, so the PR table can quote them. Reads DIR/old.K.txt and DIR/new.K.txt."""
import glob, os, re, statistics, sys
D = sys.argv[1]; num = re.compile(r"\\d[\\d,]*(?:\\.\\d+)?"); runs = {}
for f in sorted(glob.glob(os.path.join(D, "*.txt"))):
    b = os.path.basename(f)
    m = re.match(r"(old|new)\\.(\\d+)\\.txt$", b)
    if not m or int(m.group(2)) == 0: continue
    for l in open(f, errors="replace"):
        if not l.startswith("RESULT"): continue
        nums = [float(x.replace(",", "")) for x in num.findall(l)]
        key = num.sub("<N>", l).strip()
        runs.setdefault(key, {}).setdefault(int(m.group(2)), {})[m.group(1)] = nums
print("%-70s %12s %12s %8s %s" % ("RESULT line (numbers masked)", "A median", "B median", "B/A", "pairs"))
for key, rounds in runs.items():
    pairs = [(r["old"], r["new"]) for r in rounds.values() if "old" in r and "new" in r and r["old"] and r["new"] and len(r["old"]) == len(r["new"])]
    if not pairs: continue
    for i in range(len(pairs[0][0])):
        a = [p[0][i] for p in pairs]; b = [p[1][i] for p in pairs]; q = [y / x for x, y in zip(a, b) if x]
        print("%-70s %12.4g %12.4g %8.3f %d  (number %d)" % (key[:70], statistics.median(a), statistics.median(b), statistics.median(q) if q else float("nan"), len(pairs), i + 1))
'''
for name, s in STUDIES.items():
    d = os.path.join(R, name); os.makedirs(d, exist_ok=True)
    s["name"] = name
    s["datadir_env"] = (' DATADIR="%s"' % s["datadir"]) if s["datadir"] else ""
    for fn, tpl, ex in (("env.sh", ENV, 0), ("build.sh", BUILD, 1), ("run_ab.sh", RUN, 1), ("summ.py", SUMM, 1)):
        open(os.path.join(d, fn), "w").write(tpl.format(**s) if fn != "summ.py" else tpl)
        if ex: os.chmod(os.path.join(d, fn), 0o755)
    print("wrote", d)
