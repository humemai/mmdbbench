# Lucene BBQ1/BBQ2/SQ8 vs jvector, timed cell dbpedia-openai3-1536-100000 (verdict 2026-11-04)

Cell: `layer1-out-lucene/dbpedia-openai3-1536-100000/ab-lucene` (build-scratch), finished 2026-11-04 00:07 KST. Script: `lucene_verdict.py` (stdlib; reads the cell's files, re-runs `tools/ab.py --noise` on the fig files and cross-checks against `ab.txt`). All numbers below are the script's output in `result.txt`, pasted unedited in the last section; the prose only reads them.

## Verdict

**By the pre-registered rule, no Lucene win is established and no feature request goes to datastax/jvector.** (1) The recall-side rule is not met: BBQ1 beats jvector PQ192 by +0.012 and BBQ2 beats PQ384 by +0.007 recall@10 at the timed settings, bar +0.02 (rule 5 decides the recall question; unchanged since the untimed screen). (2) The cost rule needs a metric won in 2 of 3 dbpedia cells; only the 1536-d cell has a timed Lucene study (the 768-d and 256-d Lucene lines were retired 2026-10-30 01:57, OPEN-ITEMS 27), so no metric can reach 2 of 3 and none can be labelled dimension-sensitive either. (3) A cost win without a recall gap is "reported, not a request by itself" (rule 5).

What the 1536-d cell shows, reported as the rule asks: Lucene BBQ1 and BBQ2 are better than the same-bucket jvector PQ arm on every timed figure of the decision question (p50, p95, p99, qps at 1 and 2 threads, steady RSS: B/A about 0.60 to 0.66 on latency and throughput, 0.55 on RSS, all intervals entirely below 1.0), and the quantized index is smaller (0.85 and 0.90 of jvector's graph+codes; with the raw fp32 each arm needs, within 1%). Build time and peak build RSS have no timed figure (study B was not run for this cell).

**The gap is the base graph/search path, not the quantizer.** The fp32 harness-check pair `jv-FP32` vs `lu-FP32` (same ef 50, R 0, M 32, beam 100) already differs by 0.635 on p50 (interval [0.628, 0.643]), as large as the quantized pairs (0.629 and 0.652). Dividing each quantizer's effect by its own fp32 arm (section 4) gives p50/p95/p99 effects that are not distinguishable between Lucene and jvector in both buckets (BBQ1 0.984 [0.954, 1.008]; BBQ2 1.027 [0.999, 1.057] on p50). Left over after that division: qps at 2 threads (0.869 and 0.923, Lucene's quantizer scales a little better), qps at 1 thread in the 32x bucket only (0.956 [0.944, 0.993], borderline), and RSS (0.83, 0.84), which is confounded (see odd rows). The pre-registration called the fp32 pair a harness check and expected the two to agree; they do not, and the files do not say why (see odd rows).

## Rule text (quoted from README.md of this screen, unedited)

Decision question for the cost metrics:

> **Decision question, pre-registered.** Does Lucene BBQ1 beat jvector PQ of the same bucket (`jv-PQ<dim/8>`), and Lucene BBQ2 beat `jv-PQ<dim/4>`, at matched recall (recall@10 >= 0.95 at each arm's own calibrated setting), on any of: build time (`buildtotal`), p50, p95, p99, QPS at 1 thread, QPS at 2 threads, peak RSS during build, steady RSS (`rss`), or disk, in at least 2 of the 3 dbpedia cells (1536, 768, 256)? This is the RaBitQ question of a datastax/jvector feature request. Rules of reading: (1) "beats" on a timed figure = the `ab.py` 95% interval of the ratio lies entirely on Lucene's better side (clean pairs per the repetition rule, no COLLISION); memory and disk figures that are deterministic accounting (`index_bytes`, `db_bytes`) = lower by more than 5%; (2) disk is judged two ways and both are reported: quantized index only (jvector `graph_bytes` + `codes_bytes` against Lucene `index_bytes`) and with the raw fp32 each arm needs at its calibrated R (jvector R > 0: `fp32_bytes` added to its side; Lucene `db_bytes` already holds `.vec`); (3) the answer is given per metric and bucket, a metric won in 2 of 3 cells is a Lucene win, a metric lost in 2 of 3 is a loss, and one cell of three is "dimension-sensitive"; (4) an arm that does not reach 0.95 in a cell has no figure there and counts as a loss for that cell; (5) the recall-side rule of "Pre-registered rule for the feature request" above is unchanged and decides the recall question; this study adds only the cost metrics, and a cost win without the recall gap is reported, not a request by itself; (6) `sift128-100000` is run as a cross-check cell (a harness check that `jv-FP32` and `lu-FP32` agree, and a fourth data point), it is not one of the three deciding cells; (7) a rule change after a timed run is a new study.

Recall-side rule of the feature request, which rule (5) says "decides the recall question":

> **Pre-registered rule for the feature request** (fixed before the 100k reference results exist). A concrete jvector gap = in the 1536-d and 768-d cells, both a RaBitQ-family arm (Lance `IVF_RQ` or Lucene BBQ) and the same-bucket jvector arm having been run, a reference arm beats the best jvector arm of that bucket by >= 0.02 recall@10 at 50 re-ranked candidates, in two or more of the three dbpedia cells (1536, 768, 256), at the same or smaller code size. Smaller wins (memory at equal recall) are reported but do not by themselves trigger a request. A gap only against jvector BQ (not against jvector PQ of the same bytes) is reported as "BQ is weak" and is not a request for a new quantizer unless PQ at that size also loses.

OPEN-ITEMS 27 plan cell: "Lucene BBQ1/BBQ2/SQ8 arms added to the timed Java-layer stage (cores 6,7, ab.py, matched recall 0.95); decide #27 graph-to-graph on all metrics; Lance stays information only"

## What follows for OPEN-ITEMS 27 and 71 (for the owner to decide; nothing was edited or posted)

- Row 27: the graph-to-graph question has an answer on the one cell that exists: recall gap below the bar (+0.012, +0.007), cost advantages present but they are the engine path (fp32 pair shows the same size), so "RaBitQ for jvector" is not supported by quantizer evidence. No request to datastax/jvector on this evidence. The 768-d and 256-d Lucene cells were never timed; if the rule's 2-of-3 is wanted literally, those two cells must be re-queued; the differential suggests they would show the same fp32 gap, so the cost of re-running them buys little for the RaBitQ question. That is a judgement, not a measurement.
- Row 71 step (2) (RaBitQ quantizer to jvector, conditional on #709/#665): this cell does not give a reason to open it; it stays conditional on jvector INT8 merging and on a new, quantizer-specific question.
- Something worth telling jvector or Lucene upstream is the unexplained fp32 gap itself (0.635 p50 at matched settings on this harness), but only after finding its cause: the files show only that the jvector fp32 index here holds the fp32 base on the heap (heap after GC 604 MB vs 11 MB for Lucene, which maps `.vec`; graph file 13.6 MB vs Lucene `.vex` 8.45 MB) and that recall at the same ef differs (0.9689 vs 0.9764). A profile of one jvector and one Lucene fp32 query on this index would turn it into a report. No claim is made here about cause.
- The ArcadeDB quantization recommendation (OPEN-ITEMS 93): nothing in this cell changes it. This cell contains no ArcadeDB arm, the Lucene/jvector comparison does not bear on `NONE`/`PQ dim/8`/`BINARY` defaults, and 93's figures are already marked superseded by #10975 and #11006.

## Odd rows, with what the files show

1. **fp32 harness check does not agree.** `jv-FP32` vs `lu-FP32` p50 0.635 [0.628, 0.643]; also p99 0.618, qps1 0.651, qpsN 0.692. Both at ef 50, R 0. Recall@10 0.9689 vs 0.9764. Both M 32, beam 100. Files show no difference in settings that explains it.
2. **Calibrated settings differ per arm and recall is not equal.** Matched recall here is the floor 0.95 with each arm at its cheapest tested setting: jv-PQ192 ef 50 R 5 (0.9629), lu-BBQ1 ef 20 R 5 (0.9748), jv-PQ384 ef 20 R 5 (0.9685), lu-BBQ2 ef 50 R 5 (0.9752). Lucene arms exceed 0.95 by more, so the comparison is at equal floor, not equal recall; Lucene's recall is higher in all four pairs.
3. **Memory confound.** Steady RSS ratio 0.55 favours Lucene, but anon/file split is opposite: `rssanon` Lucene about 0.09 to 0.11 of jvector, `rssfile` about 16x jvector (Lucene maps the 614 MB `.vec` for rerank, jvector arms hold the fp32 base on the heap: heap after GC 604 to 644 MB vs 11 MB). The campaign rule (no cross-engine RSS ratio without the split) applies; RSS is not a quantizer result. In the same cell jvector quantization raises RSS over its fp32 arm (1.214, 1.223) while Lucene's does not (1.007, 1.032).
4. **Mixed sign across thread counts for lu-BBQ2.** vs `lu-FP32`: p50 1.069 (worse), qps1 1.065 (worse), qpsN 0.965 [0.961, 0.974] (better by 3 to 4 percent). Files give no cause.
5. **lu-SQ8 is slower than lu-FP32** (p50 1.484 [1.467, 1.493], qpsN 1.338), with a quantized index of 163.7 MB (`veq` 155 MB) and `rssfile` 0.295 of fp32. There is no same-bucket jvector arm in this cell (`jv-INT8` is a SKIP row: jvector 4.0.1 has no INT8). jvector INT8 (#709 head, DECISIONS 233) is 0.920 [0.906, 0.950] of its fp32 on p50 at 1536-d in a different cell and jar; that is a cross-run comparison and is not a pair.
6. **Dropped pairs.** `ab.txt` prints only OTHER-BENCH reasons; the NOISY and TEMP drops are hidden by its line filter (`to_jsonl_java.py` keeps only `clean pairs|VERDICT|median|interval|ratio|COLLISION|OTHER-BENCH` lines). Re-running `ab.py --noise` gives the reasons in section 1: NOISY (foreign CPU over half a core) drops in rounds 1 to 10, OTHER-BENCH in rounds 10, 11, 15, TEMP in round 15. Clean pairs per figure are 10 to 15; clean-pair counts and medians equal `ab.txt` on all 64 figures. No COLLISION. `throttle_ms` is 0 in all 336 timed runs.
7. **Wide interval.** `qpsN` lu-BBQ1 vs jv-PQ192 [0.540, 0.626] and lu-BBQ2 vs jv-PQ384 [0.568, 0.651] are several times wider than the other figures of their pair; the verdict direction does not change.
8. **jvector rows are not re-run for this cell.** The `jv-*` prep logs are symlinks into `layer1-out` (mtime 2026-10-25); the timed forks of all seven arms ran in this study. Jars unchanged since the run (sha256 equal to `arms.txt`). jvector is 4.0.1 and engine 26.10.2 as pinned by the screen; the ArcadeDB main re-pin (2026-10-29) was not applied to this cell.

## Limits

- One of three deciding cells; dimension-sensitivity cannot be assessed.
- Build seconds and peak build RSS in the table are the untimed prep rows: jvector with 10 cpus, Lucene with one build thread (rows `build_threads`, `cpus`), single runs, not paired. They are information, not rule figures.
- Section 4 is a derived differential, not part of the pre-registered rule: its interval divides ab.py interval ends (conservative), and the quantized and fp32 runs come from different rounds. Reading it as "no quantizer difference on latency" is a statement about intervals that include 1.0, not proof of equality.
- JDK 25 only, cores 6,7 on the laptop, 100k vectors, 1000 queries, `sample` and `thrpt` JMH modes with 3 warm-up and 5 measurement iterations of 2 s per fork.
- Lucene 10.5.2 with its default codec parameters except M 32 and beam 100; one segment; jvector 4.0.1 `OnDiskGraphIndex` with the harness defaults (`neighbor_overflow` 1.2, `alpha` 1.2). A different Lucene or jvector version, or jvector with inline vectors, could move the fp32 gap.

## Script output (`result.txt`, unedited)

## 0. Cells
deciding cells (rule): dbpedia-openai3-1536-100000, dbpedia-openai3-768-100000, dbpedia-openai3-256-100000
cells with a finished timed Lucene study (ab-lucene/ab.txt): 1 of 3: dbpedia-openai3-1536-100000

## 1. Provenance
- jvector jar recorded in arms.txt 1a3294c25654, on disk now 1a3294c25654: same
- lucene-core 10.5.2 jar recorded 39210e1024da, on disk now 39210e1024da: same
- cell dbpedia-openai3-1536-100000, cores 6,7, heap 5g, JMH -f 1 -wi 3 -w 2s -i 5 -r 2s, metrics lat qps1 qpsN, nq 1000; 7.0.0-38-generic; model name	: Intel(R) Core(TM) Ultra X9 388H
- JDK: openjdk version "25.0.4.1" 2026-08-18
- jv-FP32: calibrated ef 50 rerank 0 recall@10 0.9689 (target 0.95, reached True); M 32 beam 100; build cpus 10
- jv-PQ192: calibrated ef 50 rerank 5 recall@10 0.9629 (target 0.95, reached True); M 32 beam 100; build cpus 10
- jv-PQ384: calibrated ef 20 rerank 5 recall@10 0.9685 (target 0.95, reached True); M 32 beam 100; build cpus 10
- lu-FP32: calibrated ef 50 rerank 0 recall@10 0.9764 (target 0.95, reached True); M 32 beam 100; build threads 1
- lu-BBQ1: calibrated ef 20 rerank 5 recall@10 0.9748 (target 0.95, reached True); M 32 beam 100; build threads 1
- lu-BBQ2: calibrated ef 50 rerank 5 recall@10 0.9752 (target 0.95, reached True); M 32 beam 100; build threads 1
- lu-SQ8: calibrated ef 50 rerank 0 recall@10 0.9715 (target 0.95, reached True); M 32 beam 100; build threads 1
- prep logs: jv-PQ192.query.log (symlink into layer1-out, not re-run for this cell) mtime 2026-10-25 13:25, lu-BBQ1.query.log mtime 2026-10-27 23:44
- max throttle_ms over 336 timed runs: 0
- noise log window used for the re-run of ab.py: 2053 samples
- COLLISION in any of 64 figures: none
- cross-check of the re-run against ab.txt (clean pairs and median, 64 figures): all equal
- minimum clean pairs over all figures: 10 (campaign rule: >= 10 clean pairs for gaps below 1.3x); figures below 10: none
- dropped rounds by figure (ab.py rerun with the noise log; ab.txt hides the 'noise:' lines):
  - round 1 NOISY: dropped in 6 of 64 figures
  - round 2 NOISY: dropped in 3 of 64 figures
  - round 3 NOISY: dropped in 26 of 64 figures
  - round 4 NOISY: dropped in 6 of 64 figures
  - round 6 NOISY: dropped in 18 of 64 figures
  - round 7 NOISY: dropped in 24 of 64 figures
  - round 8 NOISY: dropped in 8 of 64 figures
  - round 9 NOISY: dropped in 46 of 64 figures
  - round 10 NOISY: dropped in 26 of 64 figures
  - round 10 OTHER-BENCH: dropped in 1 of 64 figures
  - round 11 OTHER-BENCH: dropped in 7 of 64 figures
  - round 15 OTHER-BENCH: dropped in 12 of 64 figures
  - round 15 TEMP: dropped in 6 of 64 figures

## 2. Per-arm table (dbpedia-openai3-1536-100000, 1000 queries, cores 6,7, one fresh JMH JVM per run)
Absolute figures: median of the arm's own timed runs over the rounds that were clean in the pair named in the last column (round 0 and every dropped round excluded); informational, the rule reads the ratios in section 3.

| arm | ef | R | recall@10 | p50 us | p95 us | p99 us | qps 1 thr | qps 2 thr | rss MB | rssanon MB | rssfile MB | n runs | source pair |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| jv-FP32 | 50 | 0 | 0.9689 | 873 | 1092 | 1211 | 1190 | 2298 | 1127 | 1087 | 39 | 12 | jv-FP32 vs lu-FP32 (A) |
| lu-FP32 | 50 | 0 | 0.9764 | 554 | 693 | 742 | 1823 | 3332 | 745 | 124 | 620 | 12 | jv-FP32 vs lu-FP32 (B) |
| jv-PQ192 | 50 | 5 | 0.9629 | 727 | 859 | 927 | 1389 | 2667 | 1364 | 1324 | 39 | 12 | jv-PQ192 vs lu-BBQ1 (A) |
| lu-BBQ1 | 20 | 5 | 0.9748 | 457 | 556 | 601 | 2215 | 4451 | 750 | 125 | 625 | 12 | jv-PQ192 vs lu-BBQ1 (B) |
| jv-PQ384 | 20 | 5 | 0.9685 | 903 | 1089 | 1219 | 1125 | 2200 | 1390 | 1350 | 39 | 13 | jv-PQ384 vs lu-BBQ2 (A) |
| lu-BBQ2 | 50 | 5 | 0.9752 | 589 | 713 | 770 | 1716 | 3442 | 769 | 126 | 643 | 13 | jv-PQ384 vs lu-BBQ2 (B) |
| lu-SQ8 | 50 | 0 | 0.9715 | 815 | 1006 | 1079 | 1250 | 2485 | 308 | 125 | 183 | 10 | lu-FP32 vs lu-SQ8 (B) |

Index size, build and memory rows from the untimed prep (information; build seconds are NOT timed on the timed pair, see limits):

| arm | quantized index MB (graph+codes / index_bytes) | + fp32 if R>0 MB | disk total MB | build_s (untimed) | build threads/cpus | peak build RSS MB | peak build heap MB |
|---|---|---|---|---|---|---|---|
| jv-FP32 | 13.6 | 13.6 | 628.0 | 36.1 | cpus 10 | 1352 | 1018 |
| jv-PQ192 | 34.4 | 648.8 | 648.8 | 213.0 | cpus 10 | 2570 | 2090 |
| jv-PQ384 | 53.7 | 668.1 | 668.1 | 287.4 | cpus 10 | 2531 | 2057 |
| lu-FP32 | 8.5 | 622.9 | 622.9 | 177.5 | 1 | 2064 | 1518 |
| lu-BBQ1 | 29.3 | 643.7 | 643.7 | 190.6 | 1 | 2053 | 1416 |
| lu-BBQ2 | 48.5 | 662.9 | 662.9 | 191.3 | 1 | 2014 | 1446 |
| lu-SQ8 | 163.7 | 778.1 | 778.1 | 189.3 | 1 | 2017 | 1458 |

Heap after GC at the untimed query pass (mem rows): jv-FP32 604 MB; jv-PQ192 625 MB; jv-PQ384 644 MB; lu-FP32 11 MB; lu-BBQ1 11 MB; lu-BBQ2 11 MB; lu-SQ8 11 MB (fp32 base = 586 MiB).

## 3. The decision question, applied (A = jvector PQ arm, B = Lucene BBQ arm; ratio B/A < 1 = Lucene better, 95% interval of ab.py --noise)

### lu-BBQ1 vs jv-PQ192 (32x bucket)

| metric | median B/A | 95% CI | clean pairs | dropped | status in this cell | cells with data | rule status (2 of 3 cells) |
|---|---|---|---|---|---|---|---|
| lat50 | 0.629 | [0.624, 0.643] | 12 | [7, 9, 15] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| lat95 | 0.644 | [0.633, 0.657] | 12 | [7, 9, 15] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| lat99 | 0.636 | [0.626, 0.652] | 12 | [7, 9, 15] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| qps1 | 0.626 | [0.617, 0.639] | 14 | [10] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| qpsN | 0.601 | [0.540, 0.626] | 13 | [3, 9] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| rss | 0.552 | [0.547, 0.562] | 12 | [7, 9, 15] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| disk, quantized index only (jv graph+codes vs lu index_bytes) | 0.849 | 34.4 MB vs 29.3 MB | accounting | - | Lucene better (lower by more than 5%) | 1 | not decidable: 1 of 3 cells |
| disk with the raw fp32 each arm needs at its R (jv + fp32 if R>0 vs lu db_bytes) | 0.992 | 648.8 MB vs 643.7 MB | accounting | - | within 5%: no difference | 1 | not decidable: 1 of 3 cells |
| build time (buildtotal), peak RSS during build | - | - | - | - | no timed figure: STUDY=build was not run for this cell (untimed prep rows above only) | 0 | no figure |

Recall side (rule 5, bar +0.02 at the same or smaller code size): at the timed settings lu-BBQ1 0.9748 (ef 20, R 5) vs jv-PQ192 0.9629 (ef 50, R 5), delta +0.0119; best recall@10 with R=5, ef<=50 over the prep grid 0.9748 vs 0.9629, delta +0.0119; code bytes per vector: lu-BBQ1 208.0 vs jv-PQ192 208.5. Bar met: NO.

### lu-BBQ2 vs jv-PQ384 (16x bucket)

| metric | median B/A | 95% CI | clean pairs | dropped | status in this cell | cells with data | rule status (2 of 3 cells) |
|---|---|---|---|---|---|---|---|
| lat50 | 0.652 | [0.645, 0.663] | 13 | [9, 15] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| lat95 | 0.655 | [0.649, 0.667] | 13 | [9, 15] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| lat99 | 0.641 | [0.635, 0.652] | 13 | [9, 15] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| qps1 | 0.659 | [0.645, 0.676] | 15 | - | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| qpsN | 0.643 | [0.568, 0.651] | 12 | [2, 3, 4] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| rss | 0.553 | [0.533, 0.561] | 13 | [9, 15] | Lucene better | 1 | not decidable: 1 of 3 cells (win here, needs a second cell) |
| disk, quantized index only (jv graph+codes vs lu index_bytes) | 0.902 | 53.7 MB vs 48.5 MB | accounting | - | Lucene better (lower by more than 5%) | 1 | not decidable: 1 of 3 cells |
| disk with the raw fp32 each arm needs at its R (jv + fp32 if R>0 vs lu db_bytes) | 0.992 | 668.1 MB vs 662.9 MB | accounting | - | within 5%: no difference | 1 | not decidable: 1 of 3 cells |
| build time (buildtotal), peak RSS during build | - | - | - | - | no timed figure: STUDY=build was not run for this cell (untimed prep rows above only) | 0 | no figure |

Recall side (rule 5, bar +0.02 at the same or smaller code size): at the timed settings lu-BBQ2 0.9752 (ef 50, R 5) vs jv-PQ384 0.9685 (ef 20, R 5), delta +0.0067; best recall@10 with R=5, ef<=50 over the prep grid 0.9752 vs 0.9685, delta +0.0067; code bytes per vector: lu-BBQ2 400.0 vs jv-PQ384 401.2. Bar met: NO.

## 4. Differential (derived from section 3's intervals, NOT part of the pre-registered rule): is the gap the quantizer or the graph path?
Quantizer-only effect = each quantized arm over its own fp32 arm (same engine, same harness). Ratio of the two effects, interval by dividing the interval ends (conservative, wider than a joint bootstrap). Below 1 = Lucene's quantizer speeds up more than jvector's.

fp32 harness-check pair `jv-FP32` (A) vs `lu-FP32` (B), both ef 50 R 0, recall@10 0.9689 vs 0.9764: lat50 0.635 [0.628, 0.643]; lat95 0.638 [0.627, 0.650]; lat99 0.618 [0.604, 0.625]; qps1 0.651 [0.641, 0.658]; qpsN 0.692 [0.674, 0.702]; rss 0.662 [0.652, 0.666]

| bucket | metric | lu quantizer / lu-FP32 | jv quantizer / jv-FP32 | ratio of effects [conservative interval] | Lucene vs jvector (A/B direct) | reading |
|---|---|---|---|---|---|---|
| 32x lu-BBQ1 vs jv-PQ192 | lat50 | 0.825 | 0.838 | 0.984 [0.954, 1.008] | 0.629 | no detectable quantizer difference |
| 32x lu-BBQ1 vs jv-PQ192 | lat95 | 0.800 | 0.799 | 1.001 [0.960, 1.032] | 0.644 | no detectable quantizer difference |
| 32x lu-BBQ1 vs jv-PQ192 | lat99 | 0.803 | 0.781 | 1.028 [0.991, 1.074] | 0.636 | no detectable quantizer difference |
| 32x lu-BBQ1 vs jv-PQ192 | qps1 | 0.824 | 0.862 | 0.956 [0.944, 0.993] | 0.626 | Lucene quantizer effect larger |
| 32x lu-BBQ1 vs jv-PQ192 | qpsN | 0.747 | 0.860 | 0.869 [0.806, 0.905] | 0.601 | Lucene quantizer effect larger |
| 32x lu-BBQ1 vs jv-PQ192 | rss | 1.007 | 1.214 | 0.829 [0.819, 0.856] | 0.552 | Lucene quantizer effect larger |
| 16x lu-BBQ2 vs jv-PQ384 | lat50 | 1.069 | 1.041 | 1.027 [0.999, 1.057] | 0.652 | no detectable quantizer difference |
| 16x lu-BBQ2 vs jv-PQ384 | lat95 | 1.033 | 1.007 | 1.026 [0.991, 1.069] | 0.655 | no detectable quantizer difference |
| 16x lu-BBQ2 vs jv-PQ384 | lat99 | 1.045 | 1.004 | 1.041 [1.001, 1.094] | 0.641 | jvector quantizer effect larger |
| 16x lu-BBQ2 vs jv-PQ384 | qps1 | 1.065 | 1.048 | 1.016 [0.995, 1.046] | 0.659 | no detectable quantizer difference |
| 16x lu-BBQ2 vs jv-PQ384 | qpsN | 0.965 | 1.045 | 0.923 [0.842, 0.945] | 0.643 | Lucene quantizer effect larger |
| 16x lu-BBQ2 vs jv-PQ384 | rss | 1.032 | 1.223 | 0.844 [0.823, 0.866] | 0.553 | Lucene quantizer effect larger |

## 5. lu-SQ8 (4x bucket, no same-bucket jvector arm in this cell: jv-INT8 is a SKIP row, jvector 4.0.1 has no INT8)

| metric | lu-SQ8 / lu-FP32 median [CI] | clean pairs |
|---|---|---|
| lat50 | 1.484 [1.467, 1.493] | 10 |
| lat95 | 1.469 [1.449, 1.477] | 10 |
| lat99 | 1.466 [1.446, 1.487] | 10 |
| qps1 | 1.471 [1.454, 1.486] | 12 |
| qpsN | 1.338 [1.333, 1.348] | 10 |
| rss | 0.412 [0.412, 0.414] | 10 |
| rssanon | 1.004 [0.988, 1.012] | 10 |
| rssfile | 0.295 [0.295, 0.295] | 10 |

Other quantizer-vs-own-fp32 rows in the same cell, for reference: jv-PQ192/jv-FP32 lat50 0.838 [0.827, 0.853]; jv-PQ384/jv-FP32 lat50 1.041 [1.022, 1.062]; lu-BBQ1/lu-FP32 lat50 0.825 [0.814, 0.834]; lu-BBQ2/lu-FP32 lat50 1.069 [1.061, 1.080]; lu-SQ8/lu-FP32 lat50 1.484 [1.467, 1.493]

## 6. Rule outcome
- timed cells available: 1 of 3; the rule needs a metric won in 2 of 3 cells, so no metric can be a rule-level Lucene win from this cell alone (rule 3).
- Lucene better in this cell by the ab.py interval (rule 1), 12 of 12 bucket x timed-figure cells: lu-BBQ1/lat50, lu-BBQ1/lat95, lu-BBQ1/lat99, lu-BBQ1/qps1, lu-BBQ1/qpsN, lu-BBQ1/rss, lu-BBQ2/lat50, lu-BBQ2/lat95, lu-BBQ2/lat99, lu-BBQ2/qps1, lu-BBQ2/qpsN, lu-BBQ2/rss.
- recall-side rule (5): bar met by any pair: NO.
- cost wins without a recall gap are reported, not a request by themselves (rule 5). Feature request to datastax/jvector on this evidence: NO.
