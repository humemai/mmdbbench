<!-- REMOVE WHEN: the indexed point-lookup regression between e5040d0339 and d9faba8ca3 is bisected, filed (or ruled out) and verified. -->
# Timed bisect of the indexed point-lookup regression (prepared 2026-10-24)

Finding: the regression watch (`../regression-sweep-d9faba8ca3-laptop-20261024/SUMMARY.md`), unit watch-lookup, JDK 25: SQL point lookup by indexed id p50 B/A 1.279 [1.196, 1.749], SQL total of 3000 1.178, Cypher total 1.148, 11 clean pairs, e5040d0339 (A) against d9faba8ca3 (B). The untimed screen (`../lookup-regression-screen-20261024`) was too noisy to localize it. The traversal regression is #10658 and is not part of this.

Driver (v2, 2026-10-24, see below; v1 used the sweep's exact setup: WatchProbe.java sha256 a765ed56c2db0adc, `lookup 200000`, JDK 25, container 3g / -Xmx2g, cores 6-7, nice 0), pair loop of `../traversal-bisect-20261023/run_ab.sh` (ABBA, round 0 dropped, `tools/ab.py --noise`, rounds 0..12 then +2 until 10 clean pairs, cap 20, `night_take` per round, `night_gate` before every run).

`chain.sh` (self-steering): step 0 re-tests e5040d0339 vs d9faba8ca3 (FLAT: stop, no bisect), then a binary search over the 12 candidates in `env.sh` (A is always e5040d0339, B the candidate). Gating figure: SQL `warm_ms` (v2; v1 was SQL p50). PRESENT = CI lower bound > 1.0 and median >= 1.10; FLAT = CI contains 1 or median < 1.05; WEAK (anything else, < 10 clean pairs, a COLLISION, a gating CI wider than 0.15 (hi - lo) since v2) = rerun once into `ab/<A>-<B>-ab2`, then stop. Every step logs `STEP <a> <b> <verdict> <ratio> [lo, hi] pairs=<n>` to `chain.log`; the end writes `BISECT-DONE <bracket or reason>`.
Not adjacent commits at the end (e.g. 0..282): the bracket is reported, CI jar builds inside it are the parent's call. If the bracket is 329..380, ad9ebddead (371) has no jar set: `../regression-sweep-d9faba8ca3-laptop-20261024/jars.sh`.

```
setsid nohup bash $PWD/chain.sh > $PWD/chain.out 2>&1 < /dev/null &     # a timed study: NOT inside quiet_build; resumable (same command)
grep -E 'STEP|BISECT' chain.log
NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=14,15 NIGHT_DRY=1 CORES=14-15 bash ../../tools/quiet_build.sh bash chain.sh   # dry run: one round, plumbing only
CHAIN_SIM=<file> bash chain.sh    # steering test with canned verdicts, no runs
```

## v2 (2026-10-24): a lower-variance probe

Why: step 0 of v1 (same WatchProbe as the sweep) came out SQL p50 B/A 1.188 [0.832, 1.579], 11 pairs, FLAT, and the chain stopped; all four lookup figures had CIs about 0.7 to 1.6. The probe does too little work per run (3000 lookups of about 20 us, one pass; run-to-run CV 20-29% of the A arm over 15 runs) to resolve a 15-20% effect. The v1 output is kept: `ab/e5040d0339-d9faba8ca3-v1/`, `ab/run-e5040d0339-d9faba8ca3-v1.log`, `chain-v1.log`, `chain-v1.out`. The sweep's own WatchProbe.java here is unchanged and stays for the record.

What changed: `LookupProbe.java` (same schema, unique index on id, same JDK 25 setup and jar sets): 200000 vertices built once per run, then for SQL and for openCypher 10 passes of 100000 lookups by id from one fixed-seed random order (same order for both languages and both arms), each pass timed as a total. Figures per language: `first pass` (ms), `warm passes median` (ms, median of passes 3-10, the SQL one gates), `warm median latency` (us, p50 over all lookups of passes 3-10); CHECK lines verify that every lookup returns its row. One run takes about 16 s. `env.sh` (PROG, PROG_ARGS, HEADKEY, MAXCI), `run_ab.sh` and `verdict.sh` point at it; the verdict rule and PRESENT / FLAT / WEAK are as before plus: a gating CI wider than 0.15 (hi - lo) is WEAK (rerun once, then stop). Steering, ABBA loop, rounds, locks and gates are unchanged.

Sizing check (untimed, e5040d0339 alone, 6 runs through quiet_build on cores 14-15, `NIGHT_DRY=1`-style, no timing claim). The first sizing (5 passes x 30000) had a SQL warm CV of 8.8%, above the 5% bar; one increase to 10 x 100000 gave 1.5%:

| figure | v1 CV (WatchProbe, 15 timed runs) | LookupProbe 5 x 30000 (6 runs) | LookupProbe 10 x 100000 (6 runs) |
|---|---|---|---|
| SQL p50 / warm median latency | 28.9% | 7.2% | 1.1% |
| SQL total of 3000 / warm_ms | 21.1% | 8.8% | 1.5% |
| SQL first pass | - | 4.3% | 6.2% |
| Cypher p50 / warm median latency | 20.4% | 14.8% | 2.9% |
| Cypher total of 3000 / warm_ms | 21.4% | 17.3% | 2.9% |
| Cypher first pass | - | 10.3% | 7.2% |
