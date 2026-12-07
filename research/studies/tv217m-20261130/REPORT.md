## Result: the rules I posted give B (opt-in), because one search bound failed

The question is whether #217 should be on by default (A, as built) or sit behind a setting that is off by default (B). I measured `main` (`2feb677`) against #217 (`6723b16`) under [the rules posted before the first run](https://github.com/humemai/tiervec/issues/216#issuecomment-7259830129): 5 pairs in each of 4 cells, all 20 counted. With the PR no add waited for room in any run. On `main`, in the three cells with a long rebuild, the longest delay of one add was 10.7 s to 14.5 s (medians per cell). The failed bound is in one cell, the compaction on sift128: the median search during the writes was 22.5% slower with the PR, and the bound was +10%. I have not merged #217.

| | A: on by default (as built) | B: opt-in, setting off (same as `main`) |
| --- | --- | --- |
| Longest delay of one add, long rebuild (cell medians) | 2.5 ms to 4.0 ms | 10.7 s to 14.5 s |
| Back-pressure waits, long rebuild (cell medians) | 0 | 42,615 to 97,465 |
| Default policy with only short merges | no seal beside a merge, no wait, search within bounds | the same |
| Median search during the writes, against `main` | -7.8% to +22.5% by cell | unchanged |
| Code still needed | none | a new setting in `Config` |

### Delay of one add

From the time an add was due to its return, `main` / PR, medians of 5 runs. `cand` writes at the 400 adds/s that #4 used for sift128.

| Cell | p50 | p99 | longest | back-pressure waits | longest merge |
| --- | ---: | ---: | ---: | ---: | ---: |
| `cand` (candidate policy, sift128) | 0.08 ms / 0.08 ms | 13.0 s / 0.14 ms | 14.5 s / 4.0 ms | 97,465 / 0 | 34.4 s / 34.7 s |
| `def` (control, sift128) | 0.07 ms / 0.08 ms | 0.15 ms / 0.15 ms | 3.5 ms / 3.5 ms | 0 / 0 | 0.2 s / 0.2 s |
| `defdel` (compaction, sift128) | 0.11 ms / 0.10 ms | 10.9 s / 0.14 ms | 11.4 s / 2.5 ms | 45,255 / 0 | 27.3 s / 27.7 s |
| `dbdel` (compaction, dbpedia768) | 0.08 ms / 0.08 ms | 10.4 s / 0.13 ms | 10.7 s / 2.5 ms | 42,615 / 0 | 26.7 s / 30.9 s |

In every long-rebuild run on `main` one add stayed inside `add` for 10 s, which is the bound on that wait. The longest delay of any add with the PR, in any run, was 7.2 ms.

### Search while writing

PR against `main`, median of the 5 paired ratios (latency) and differences (recall@10 at `ef` 100). Segments are the mean and the maximum that searches saw during long merges.

| Cell | all: p50 | all: p99 | all: recall | long merge: p50 | long merge: p99 | long merge: recall | segments, `main` / PR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `cand` (candidate policy, sift128) | -7.8% | +1.1% | +0.0000 | -10.5% | -8.9% | -0.0001 | 3.0 (max 3) / 4.1 (max 6) |
| `def` (control, sift128) | +0.3% | +1.5% | -0.0002 | none | none | none | |
| `defdel` (compaction, sift128) | +22.5% | +0.3% | +0.0001 | +10.0% | +24.5% | +0.0002 | 1.0 (max 1) / 2.2 (max 4) |
| `dbdel` (compaction, dbpedia768) | -0.4% | -11.5% | +0.0005 | +2.7% | +17.6% | +0.0005 | 1.0 (max 1) / 2.2 (max 4) |

| Rule | `cand` | `def` | `defdel` | `dbdel` |
| --- | --- | --- | --- | --- |
| P1, the wait (longest delay at most 0.25, waits at most 0.10 of `main`'s) | PASS | | PASS | PASS |
| P2a, all searches (p50 ≤ +10%, p99 ≤ +25%, recall ≥ -0.005) | PASS | PASS | **FAIL** | PASS |
| P2b, searches during long merges (same bounds) | PASS |  | PASS | PASS |
| P3, ordinary default use | | PASS | | |

P2b in `defdel` passes only just: its p50 ratio is 1.0998 against a bound of 1.10.

### Recommendation

I recommend B, because that is what the rules I fixed in advance give. On #217 I leaned to A before I had measured.

The result is narrow, and this part is my reading after seeing the figures, not part of the rules. In `defdel` the searches form two groups of similar size, those during the compaction (about 0.8 ms on `main`) and those after it (about 2.4 ms), so the median over all of them falls between the groups and moves more than either. Taken apart, the PR was 9.9% slower during the compaction and 9.1% slower after it (91 µs and 227 µs at the median). After the compaction the PR still held the segments that were sealed beside it (6.4 segments on average against 5.2), because the default policy leaves them until a merge by count is due. If a stall of about 11 s in `add` matters more to a default user than that search cost, A is the better choice.

<details>
<summary>Fixed layouts, memory, method, and limits</summary>

Fixed layouts, one run each, information only. The first two rows of a data set hold the same number of rows; each later row holds more rows than the one before. Latency is the median in µs.

| Data | Layout beside the base segment | full beam: at recall 0.95 | at 0.99 | split beam: at 0.95 | at 0.99 |
| --- | --- | ---: | ---: | ---: | ---: |
| sift128, 200,000 | a tail of 8,000 (where `main` makes adds wait) | 325 | 467 | 324 | 467 |
| sift128, 200,000 | 1 segment of 4,000 and a tail of 4,000 | 265 | 440 | 247 | 396 |
| sift128, 200,000 | 2 segments of 4,000 and a tail of 4,000 | 309 | 516 | 274 | 420 |
| sift128, 200,000 | 4 segments of 4,000 and a tail of 4,000 | 401 | 681 | 311 | 474 |
| sift128, 200,000 | 8 segments of 4,000 and a tail of 4,000 | 636 | 1,110 | 433 | 615 |
| dbpedia768, 100,000 | a tail of 8,000 (where `main` makes adds wait) | 1,496 | 2,168 | 1,484 | 2,143 |
| dbpedia768, 100,000 | 1 segment of 4,000 and a tail of 4,000 | 928 | 1,937 | 801 | 1,578 |
| dbpedia768, 100,000 | 2 segments of 4,000 and a tail of 4,000 | 1,220 | 2,501 | 932 | 1,800 |
| dbpedia768, 100,000 | 4 segments of 4,000 and a tail of 4,000 | 1,731 | 3,709 | 1,188 | 2,643 |

Peak `bytesHeld` during the writes, sampled once a second, PR against `main`: `cand` +0.3%, `def` +0.0%, `defdel` +0.2%, `dbdel` +2.7%. The memory of a build in progress is not in that number. The longest merge took longer with the PR, because one of its 4 threads seals: `cand` +1.8%, `defdel` +1.2%, `dbdel` +15.3%.

Method and validity: as in the rules comment. 40 timed runs in 20 pairs and 2 layout runs on 2026-11-30 from 02:37 to 05:08 KST, no failed run. The highest package throttle during a write stream was 1.4% of its time, and the most that other processes used of the measured cores was 0.44 core.

Limits: one laptop with turbo on, so the times do not compare with those of #4. One writer and one searcher. Inserts only, apart from the one bulk delete before the writes in two cells. I chose sizes and rates so that a rebuild outlasts the tail. The candidate policy ran on sift128 only, and the 100 adds/s of #216 on dbpedia768 is not covered. Not tested: writes faster than one thread seals, a merge long enough to reach the limit on seals beside it, and the `INSERT` merge mode. The harness and the run files are not in `results/` yet.

</details>
