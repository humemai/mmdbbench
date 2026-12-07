# sourced by run_ab.sh, chain.sh, verdict.sh. REMOVE WHEN: the indexed point-lookup regression between e5040d0339 and d9faba8ca3 is bisected, filed (or ruled out) and verified (README in this folder).
SW=$H/../regression-sweep-66e6cadca0-20261021            # the sweeps' run1.sh (docker, javac + java, cores from $CORES) and ab_jsonl.py (A = "old", B = "new")
RUN1=${RW_RUN1:-$SW/run1.sh}; AJ=$SW/ab_jsonl.py          # RW_RUN1: dry runs inside quiet_build only (run1-nowait.sh = run1.sh without the quiet-flag wait)
PROG=$H/LookupProbe.java                                   # v2 (2026-10-24): lower-variance probe; v1 used WatchProbe.java (sha256 a765ed56c2db0adc, the regression sweep's probe), its step 0 is in ab/*-v1
PROG_ARGS="200000"                                        # rows (passes 10 x 100000 lookups are the probe's defaults); JDK 25, -Xmx2g in a 3g container, TMO 600
NOISE=$HOME/build-scratch/laptop_noise.jsonl
libdir() { local d="$HOME/build-scratch/jars-$1/arcadedb-lib"; [ -d "$d" ] && { echo "$d"; return 0; }; return 1; }
# candidates in topological order of e5040d0339..d9faba8ca3 (position in the range; jar sets on disk): lookup-regression-screen-20261024/shas.txt
CAND=(e5040d0339 7691ae7571 046db7b20e 564fcc964f 990b2127b1 93a5781ed5 4ffa8ca240 98263fb1ad e382db4fbc d8ea9ec589 3ff2a7ce14 d9faba8ca3)
MAXCI=0.15                                                # a gating CI wider than this (hi - lo) makes a step WEAK
POS=(0 282 289 305 319 320 321 322 325 327 329 380)
HEADKEY='SQL lookup warm passes median'                    # the gating figure: SQL warm_ms (the key of ab.py's section header); the other five figures (first pass, warm median latency; SQL and Cypher) are recorded in ab-verdicts.log
