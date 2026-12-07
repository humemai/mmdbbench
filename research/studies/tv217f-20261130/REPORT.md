## Second measurement: the fold removes the search cost after the merge, but the rules still give opt-in

The question is whether #217 should be on by default or sit behind a setting that is off by default (opt-in). I measured `main` (`e068d5b`) against #217 with a fold of the segments sealed beside a long merge (draft #234, `6d1e580`) under [the rules posted before the first timed run](https://github.com/humemai/tiervec/issues/216#issuecomment-7262047228): 5 pairs in each of 4 cells, all 20 counted. The rules give **opt-in** again. Both failed bounds are in the compaction on sift128 (`defdel`): the median search was 17.6% slower over all searches during the writes, and 10.2% slower during the long merge, against a bound of 10%. With the fold build no add waited for room in any run. Neither #217 nor #234 is merged.

| | on by default, with the fold | opt-in, setting off (same as `main`) |
| --- | --- | --- |
| Longest delay of one add, long rebuild (cell medians) | 2.2 ms to 3.5 ms | 10.7 s to 14.6 s |
| Back-pressure waits, long rebuild (cell medians) | 0 | 42,693 to 98,150 |
| Median search during the writes, against `main` | -8.4% to +17.6% by cell | unchanged |
| Code still needed | #234 on top of #217 | a new setting in `Config` |

### What the fold changed (`defdel`, against `main` of the same set of runs)

| Searches | #217 as built, first measurement | with the fold, this one |
| --- | ---: | ---: |
| after the long merge: p50 | +9.1% | -3.7% |
| after the long merge: segments, build / `main` | 6.44 / 5.24 | 5.28 / 5.25 |
| all searches during the writes: p50 (rule P2a) | +22.5% | +17.6% |
| searches that overlap the long merge: p50 (rule P2b) | +10.0% | +10.2% |
| searches that overlap the long merge: p99 (rule P2b) | +24.5% | +23.3% |

The two columns come from separate sets of runs and two versions of `main`, so the comparison between them is information only. The split into during and after was chosen after the figures in the first measurement and declared in advance in this one.

What is left is during the merge. There the fold build searches the segments sealed beside it (2.25 segments on average against 1.00), and the fold cannot change that, because it runs after the merge. The figure over all searches is larger than the one for either period: the searches fall in two groups of similar size, about 0.8 ms during the merge and 2.3 ms after it on `main`, so the median over all of them sits between the groups and moves more than either (my reading, after the figures).

### Rules

| Rule | `cand` | `def` | `defdel` | `dbdel` |
| --- | --- | --- | --- | --- |
| P1, the wait (longest delay at most 0.25, waits at most 0.10 of `main`'s) | PASS | | PASS | PASS |
| P2a, all searches (p50 ≤ +10%, p99 ≤ +25%, recall ≥ -0.005) | PASS | PASS | **FAIL** | PASS |
| P2b, searches during long merges (same bounds) | PASS |  | **FAIL** | PASS |
| P3, ordinary default use | | PASS | | |

P2b in `defdel` fails only just: its p50 ratio is 1.1020 against a bound of 1.10 (pairs from 1.066 to 1.116). In the first measurement the same figure was 1.0998 and passed.

### Delay of one add

From the time an add was due to its return, `main` / fold build, medians of 5 runs.

| Cell | p50 | p99 | longest | back-pressure waits | longest merge |
| --- | ---: | ---: | ---: | ---: | ---: |
| `cand` (candidate policy, sift128) | 0.08 ms / 0.08 ms | 13.1 s / 0.14 ms | 14.6 s / 3.5 ms | 98,150 / 0 | 34.5 s / 35.1 s |
| `def` (control, sift128) | 0.08 ms / 0.07 ms | 0.14 ms / 0.15 ms | 3.9 ms / 4.0 ms | 0 / 0 | 0.2 s / 0.2 s |
| `defdel` (compaction, sift128) | 0.09 ms / 0.08 ms | 10.8 s / 0.14 ms | 11.3 s / 2.2 ms | 45,017 / 0 | 27.3 s / 28.0 s |
| `dbdel` (compaction, dbpedia768) | 0.08 ms / 0.08 ms | 10.4 s / 0.13 ms | 10.7 s / 3.0 ms | 42,693 / 0 | 26.7 s / 31.3 s |

In every long-rebuild run on `main` one add stayed inside `add` for 10 s, which is the bound on that wait. The longest delay of any add with the fold build, in any run, was 13.4 ms, in a run of `def`.

### Search while writing

Fold build against `main`, median of the 5 paired ratios (latency) and differences (recall@10 at `ef` 100). Segments are the mean and the maximum that searches saw during long merges.

| Cell | all: p50 | all: p99 | all: recall | long merge: p50 | long merge: p99 | long merge: recall | segments, `main` / fold |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `cand` (candidate policy, sift128) | -8.4% | -0.2% | -0.0002 | -10.9% | -8.2% | -0.0004 | 3.0 (max 3) / 4.1 (max 6) |
| `def` (control, sift128) | -0.2% | -1.7% | -0.0000 | none | none | none | |
| `defdel` (compaction, sift128) | +17.6% | -3.9% | +0.0002 | +10.2% | +23.3% | +0.0002 | 1.0 (max 1) / 2.2 (max 4) |
| `dbdel` (compaction, dbpedia768) | -0.9% | -38.9% | +0.0005 | +3.4% | +17.9% | +0.0007 | 1.0 (max 1) / 2.2 (max 4) |

| Cell, period (declared in advance, information only) | searches, `main` / fold | p50 | p99 | recall | segments, `main` / fold |
| --- | ---: | ---: | ---: | ---: | ---: |
| `cand`, before | 5,511 / 5,510 | -1.0% | +0.1% | +0.0001 | 1.98 / 1.98 |
| `cand`, during | 6,439 / 6,563 | -10.8% | -8.1% | -0.0004 | 3.00 / 4.14 |
| `cand`, between | 3,035 / 2,929 | -0.1% | +0.3% | -0.0002 | 2.13 / 2.15 |
| `defdel`, during | 2,730 / 2,803 | +10.2% | +23.3% | +0.0002 | 1.00 / 2.25 |
| `defdel`, after | 2,269 / 2,193 | -3.7% | -3.7% | +0.0002 | 5.25 / 5.28 |
| `dbdel`, during | 2,667 / 3,131 | +3.3% | +17.9% | +0.0007 | 1.00 / 2.25 |
| `dbdel`, after (4 pairs) | 530 / 75 | -34.9% | -46.0% | +0.0001 | 2.37 / 4.46 |

### Cost of the fold

- One more merge after the compaction: it built 12,010 rows in 0.42 s on sift128, and 12,013 rows in 2.27 s on dbpedia768 (medians over the pairs in which it started during the writes). Rows built by merges during the writes, against `main`: +5.8% and +17.4%.
- A folded segment of about 12,000 rows was there at the end of every fold-build run of the two compaction cells (12,004 to 12,052 rows). In 1 of the 5 `dbdel` pairs the fold started after the writes had ended. On dbpedia768 the merges needed 2.0 s after the last write to finish, against 0.2 s on `main`.
- The compaction itself took longer than on `main`, as with #217 as built, because one of its 4 threads seals: +2.6% (sift128) and +17.3% (dbpedia768).
- Peak `bytesHeld` during the writes, sampled once a second, fold build against `main`: `cand` -0.0%, `def` +0.0%, `defdel` +0.8%, `dbdel` +3.1%. The memory of a build in progress is not in that number.

### Recommendation

I recommend opt-in, because that is what the rules I fixed in advance give.

My reading after the figures, partly across the two sets of runs and not part of the rules: the fold does what it was added for, so if on by default is wanted, it should be #217 with the fold and not #217 as built. The price that is left is about 10% on the median search while a compaction runs on sift128, against an add that waits about 11 s on `main`. If that trade is acceptable, on by default with the fold is the better choice.

<details>
<summary>Method and limits</summary>

Method and validity: as in the rules comment. 40 timed runs in 20 pairs on 2026-11-30 from 05:24 to 07:13 KST, no failed run, no control pair dropped. The highest package throttle during a write stream was 0.7% of its time, and the most that other processes used of the measured cores was 0.40 core.

Limits: one laptop with turbo on. One writer and one searcher. Inserts only, apart from the one bulk delete before the writes in two cells. The candidate policy ran on sift128 only, and the 100 adds/s of #216 on dbpedia768 is not covered. The periods after the merge are short in `dbdel`, because the compaction takes most of the writes there. #217 as built was not timed in this set of runs. Not tested in a timed run: writes faster than one thread seals, a merge long enough to reach the limit on seals beside it, a fold that seals beside itself, and the `INSERT` merge mode.

The harness and the run files of both measurements go into `results/216/` in a pull request of their own.

</details>
