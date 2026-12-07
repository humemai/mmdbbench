# T21 rerun of sift128 c2t500-warm: result (generated)

Written 2026-11-08 13:01 KST (from date). The table is the output of `own-vector-t21-warm-control-20261108.py` (section "T21 rerun"), read with the rules T21a to T21d of repros/own-vector-20261107/PREREGISTRATION.md, written before the run.

### T21 rerun of sift128 c2t500-warm (10 rows tagged own-vector-20261107-fix6w-c2t500-rerun; cutoff at 10 runs: 8 on one side, a PROPOSAL, see t21-rerun/README.md)
| runs | valid | ratio per run | median ratio | runs above 2.0x | status at the cutoff | slow in first 10% of turns |
|---|---|---|---|---|---|---|
| first 5 runs (fix6w) | 5 of 5 | 1.89 2.59 1.75 5.26 5.58 | 2.59 | 3 | short | 0% (5 runs) |
| rerun, fresh JVMs | 10 of 10 | 1.45 9.51 1.70 4.39 9.15 6.79 1.68 11.21 1.90 3.14 | 3.77 | 6 | split | 0% (10 runs) |
| pooled, first 5 plus rerun | 15 of 15 | 1.89 2.59 1.75 5.26 5.58 1.45 9.51 1.70 4.39 9.15 6.79 1.68 11.21 1.90 3.14 | 3.14 | 9 | split | 0% (15 runs) |
- void runs in the rerun: none; c2t2000-warm (first 5 runs, unchanged): conditions met
- verdict by the rule with the rerun alone (the rule does not say whether the first five count; the pooled row is description only): refuted, still weak (rerun status split, condition (1) NOT met, condition (2) met)

Reading by the pre-registered rules. T21b: `above` needs 8 of 10 runs above 2.0x and `below` needs 8 of 10 at or below it; the rerun has 6 above, so it is `split`. T21c: `split` again means still refuted, weak, and the finding reads "partly warm-up"; T10 treats the p99 reading as unresolved. T21d: one rerun only, there is no second rerun of this arm. dbpedia768 was not rerun (the rule did not apply there).

What the table also shows, without a rule behind it: the ratio per run is not clustered around one value. Four of the ten fresh JVMs are at 1.45 to 1.90 and the other six are between 3.14 and 11.21, so the in-merge excess differs a lot between JVMs of the same build and the same workload. A warm-up effect would shift all runs together; this looks like something that happens in some runs and not in others (merge timing against queries, GC, or the like). It is a lead for a diagnostic, not a finding: nothing here says which.
