# Regression watch full sweep (ab-jdk25): e5040d0339 (A) against f9d9942762 (B)

Scored 2026-11-02 15:22:20. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

10 figures: 1 REGRESSION, 2 IMPROVED, 7 FLAT, 0 WEAK.

## Regressions
- traversecost jdk25: ('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms') ratio 1.294 [1.263, 1.363] (10 clean pairs)

## Improved
- gavlsqbshape jdk25: ('TIME gav+msg knows<N> nogav <N> ms view <N> ms ratio <N> #0', 1, 'ms') ratio 0.944 [0.920, 0.978] (12 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg replyknows nogav <N> ms view <N> ms ratio <N> #0', 1, 'ms') ratio 0.945 [0.849, 0.972] (12 clean pairs)

## Weak (rerun)
- none

## Flat
7 figures: CI inside 1 or ratio under 1.05.

## Trigger
verify-11007 (not a regression-watch trigger): ArcadeData/arcadedb#11007 (Cypher 4-hop replyknows about 7 percent slower on main than on 26.10.2) closed by lvca via #11103, merged as f9d9942762; lvca asked to reopen with numbers if our lane still shows a gap on 26.11.1.
A = 26.10.2 e5040d0339, B = the #11103 merge f9d9942762; sets gavlsqbshape (knows, replyknows) and traversecost (Cypher [*1..4], SQL MATCH); JDK 25 (OUT=ab-jdk25) and JDK 21 (OUT=ab-jdk21, JDKS_OVERRIDE=21); NROUNDS=12 MAXR=22 (a claim under 1.3x needs >= 10 clean pairs on both JDKs).
STATE_DIR is this folder's state/, so the watcher's last swept SHA never moves; OUT is not 'ab', so score.py queues no top-up and raises only a tagged inbox event.
