# Own-vector Rust smoke: rule T22 scored mechanically (n=5 JVMs per arm, one machine)

Generated 2026-11-08 20:29 KST by own-vector-t22-rust-smoke-20261108.py from `rust-smoke-20261108-145035/ladder.jsonl` (140 rows) and the ids files the rows name, `logs/rust-test.out` (synthetic gate), `PREREGISTRATION.md` (rule text quoted) and `logs/rust-smoke-report.md` (cross-check only). Read only, nothing typed. Run: queue lines `ownvec-rust-test` and `ownvec-rust-smoke` (finished, `.done` markers written). CPU Intel(R) Core(TM) Ultra X9 388H, ISA fma avx2, JDK 25.0.5. The rule says the claim is a ratio of about 1.1x at 5 fresh JVMs per arm, a smoke test; the figures are DESCRIPTIVE under DECISIONS #240 and the verdicts below are exactly the rule's, no more.

The pre-registration has no 'reading in advance' sentence for T22. The section's own statement of what the result does not show is quoted instead: One machine, one ISA (x86-64 with AVX2 and FMA), no engine integration, no filtering, no build or update path, a port of the search only. Rust measured here is bounds-checked idiomatic Rust, not the fastest possible Rust. A Rust result says nothing about the engine's native image (the scalar rows answer that question separately and are optional), about memory safety in an engine, or about the cost of writing and maintaining the rest of tiervec in Rust.

Repetitions per (dataset, arm, flavor, ef) cell: [5] (rule: 5 fresh JVMs per arm); arms in the rows: ['L1', 'L3b', 'L3br', 'L3p', 'L3pr', 'L4', 'L4r']; flavors: ['vec']; graph fingerprints per dataset: sift128 ['4c91dffb8b854b74']; dbpedia768 ['dec372d734f4d3a'].

## Per-cell figures (median, min to max of the per-JVM values over the repetitions)

| dataset | ef | arm | impl | reps | p50 us | p99 us | recall10 median | downcalls per query |
|---|---|---|---|---|---|---|---|---|
| sift128 | 50 | L1 | java | 5 | 107.9 (98.0 to 137.6) | 145.5 (127.6 to 221.0) | 0.9828 | 0.0 |
| sift128 | 50 | L3p | c | 5 | 97.4 (93.8 to 110.2) | 125.9 (123.4 to 157.0) | 0.9828 | 912.9 |
| sift128 | 50 | L3pr | rust | 5 | 101.7 (99.5 to 104.9) | 136.3 (129.3 to 142.0) | 0.9828 | 912.9 |
| sift128 | 50 | L3b | c | 5 | 79.8 (77.5 to 80.1) | 103.5 (98.9 to 130.7) | 0.9828 | 136.5 |
| sift128 | 50 | L3br | rust | 5 | 75.5 (73.9 to 78.0) | 95.7 (92.9 to 111.0) | 0.9828 | 136.5 |
| sift128 | 50 | L4 | c | 5 | 70.9 (70.0 to 71.6) | 91.5 (89.1 to 93.6) | 0.9828 | 1.0 |
| sift128 | 50 | L4r | rust | 5 | 72.3 (71.2 to 72.3) | 93.0 (90.2 to 96.8) | 0.9828 | 1.0 |
| sift128 | 100 | L1 | java | 5 | 177.9 (175.4 to 187.6) | 231.3 (228.2 to 272.8) | 0.9967 | 0.0 |
| sift128 | 100 | L3p | c | 5 | 172.2 (167.3 to 182.4) | 226.5 (216.9 to 256.5) | 0.9967 | 1516.0 |
| sift128 | 100 | L3pr | rust | 5 | 180.6 (173.8 to 186.7) | 239.5 (227.7 to 265.5) | 0.9967 | 1516.0 |
| sift128 | 100 | L3b | c | 5 | 139.6 (139.2 to 148.1) | 178.3 (175.0 to 200.7) | 0.9967 | 185.8 |
| sift128 | 100 | L3br | rust | 5 | 137.1 (133.7 to 143.2) | 172.6 (166.3 to 186.8) | 0.9967 | 185.8 |
| sift128 | 100 | L4 | c | 5 | 127.1 (125.7 to 127.5) | 161.5 (159.7 to 170.4) | 0.9967 | 1.0 |
| sift128 | 100 | L4r | rust | 5 | 129.1 (127.8 to 132.0) | 167.5 (162.8 to 175.7) | 0.9967 | 1.0 |
| dbpedia768 | 50 | L1 | java | 5 | 415.5 (411.5 to 420.3) | 536.8 (534.5 to 546.5) | 0.9598 | 0.0 |
| dbpedia768 | 50 | L3p | c | 5 | 382.4 (379.3 to 390.0) | 496.3 (493.4 to 510.6) | 0.9598 | 1056.2 |
| dbpedia768 | 50 | L3pr | rust | 5 | 388.9 (382.9 to 392.8) | 506.4 (493.2 to 519.4) | 0.9598 | 1056.2 |
| dbpedia768 | 50 | L3b | c | 5 | 352.5 (346.2 to 360.5) | 458.7 (455.1 to 472.9) | 0.9598 | 140.4 |
| dbpedia768 | 50 | L3br | rust | 5 | 338.7 (337.4 to 342.0) | 444.6 (436.6 to 453.8) | 0.9598 | 140.4 |
| dbpedia768 | 50 | L4 | c | 5 | 349.6 (345.3 to 360.8) | 461.4 (457.9 to 550.9) | 0.9598 | 1.0 |
| dbpedia768 | 50 | L4r | rust | 5 | 336.8 (333.9 to 339.2) | 440.4 (435.7 to 445.0) | 0.9598 | 1.0 |
| dbpedia768 | 100 | L1 | java | 5 | 730.6 (721.8 to 738.6) | 903.5 (898.3 to 921.5) | 0.9841 | 0.0 |
| dbpedia768 | 100 | L3p | c | 5 | 677.7 (670.6 to 679.1) | 839.3 (830.8 to 848.7) | 0.9841 | 1801.9 |
| dbpedia768 | 100 | L3pr | rust | 5 | 685.9 (672.2 to 686.9) | 848.5 (829.7 to 852.3) | 0.9841 | 1801.9 |
| dbpedia768 | 100 | L3b | c | 5 | 619.9 (614.5 to 624.7) | 774.9 (759.8 to 810.0) | 0.9841 | 189.6 |
| dbpedia768 | 100 | L3br | rust | 5 | 599.6 (591.2 to 615.2) | 739.6 (735.1 to 843.1) | 0.9841 | 189.6 |
| dbpedia768 | 100 | L4 | c | 5 | 608.4 (604.3 to 615.0) | 764.2 (747.7 to 764.9) | 0.9841 | 1.0 |
| dbpedia768 | 100 | L4r | rust | 5 | 591.3 (585.3 to 594.0) | 732.2 (722.5 to 741.4) | 0.9841 | 1.0 |

## T22a: correctness

Rule: T22a, correctness. On the synthetic clustered graph (gate test `ownvec-rust-test`, `RustSmokeTest`, 3000 vectors, 150 queries, L2 and cosine, dimension 40 and 37): L4r, L3br and L3pr return the same top-10 id set as L0 for at least 98 percent of the queries and their recall differs from L0 by at most 0.002. On the real graph (the smoke rows): each Rust arm returns the same top-10 id set as its C counterpart for at least 98 percent of the queries in every repetition and its median recall differs from the counterpart's by at most 0.002 (and from L0's when L0 rows exist). A cell that fails is NOT COMPARABLE and does not count in T22b.

Synthetic clustered graph (gate test `ownvec-rust-test`, `RustSmokeTest`; dimension 40 and 37, L2 and cosine, ef 10 and 50; the vec library is the rule's, the scalar library run is shown too):

- RustSmokeTest, Rust vec library: Rust arm results read 24, meeting the bar 24; lowest same-top-10-set fraction vs L0 1.0000, largest recall difference to L0 0.0000; the test's own tally: 3650 checks, 0 failures
- RustSmokeTest, Rust scalar library: Rust arm results read 24, meeting the bar 24; lowest same-top-10-set fraction vs L0 1.0000, largest recall difference to L0 0.0000; the test's own tally: 3650 checks, 0 failures

Real graph (the smoke rows): each Rust arm against its C counterpart, per repetition: same top-10 id set for at least 98 percent of the queries; median recall within 0.002 of the counterpart's. No L0 rows exist for these graphs (see T22c), so the comparison with L0 is not available.

| dataset | ef | Rust arm | C arm | lowest same-set fraction over reps | id files byte-identical | median recall difference | verdict |
|---|---|---|---|---|---|---|---|
| sift128 | 50 | L4r | L4 | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| sift128 | 50 | L3br | L3b | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| sift128 | 50 | L3pr | L3p | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| sift128 | 100 | L4r | L4 | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| sift128 | 100 | L3br | L3b | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| sift128 | 100 | L3pr | L3p | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| dbpedia768 | 50 | L4r | L4 | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| dbpedia768 | 50 | L3br | L3b | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| dbpedia768 | 50 | L3pr | L3p | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| dbpedia768 | 100 | L4r | L4 | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| dbpedia768 | 100 | L3br | L3b | 1.0000 | 5 of 5 | 0.0000 | HOLDS |
| dbpedia768 | 100 | L3pr | L3p | 1.0000 | 5 of 5 | 0.0000 | HOLDS |

**T22a HOLDS**: real graph 12 of 12 (Rust arm, cell) comparisons hold; synthetic gate sections that hold 2 of 2 (48 Rust arm results read).

## T22b: parity of the whole search

Rule: T22b, parity (the claim). The Rust whole search L4r has p50 within 1.10x of the C whole search L4 (ratio of the medians over repetitions of the per-JVM p50) in at least 3 of the 4 cells. Otherwise the ratios are reported as the result. A cell with a ratio above 1.10 whose min to max ranges overlap is inconclusive (DECISIONS #240), and if inconclusive cells could change the outcome, 5 more repetitions are queued before any verdict. The ratios L3br / L3b and L3pr / L3p (kernel only) are reported with the same rule, as description, not as claims.

| dataset | ef | L4 p50 us (min to max) | L4r p50 us (min to max) | ratio L4r / L4 (medians) | min to max ranges overlap | within 1.10x | distance of the ratio to 1.10 |
|---|---|---|---|---|---|---|---|
| sift128 | 50 | 70.9 (70.0 to 71.6) | 72.3 (71.2 to 72.3) | 1.020 | yes | yes | 7.3 percent |
| sift128 | 100 | 127.1 (125.7 to 127.5) | 129.1 (127.8 to 132.0) | 1.015 | no | yes | 7.7 percent |
| dbpedia768 | 50 | 349.6 (345.3 to 360.8) | 336.8 (333.9 to 339.2) | 0.964 | no | yes | 12.4 percent |
| dbpedia768 | 100 | 608.4 (604.3 to 615.0) | 591.3 (585.3 to 594.0) | 0.972 | no | yes | 11.6 percent |

**T22b HOLDS**: L4r p50 within 1.1x of L4 in 4 of 4 cells (bar: at least 3 of 4); cells above 1.1x: 0; T22a comparable cells counted: 12 of 12. Smallest distance of any L4r / L4 ratio to the 1.1 threshold is above the rule's 5 percent re-run margin: yes.

Kernel-only ratios and the Java rungs (description, not claims; p50 of medians, `p99` ratio in the last column):

| dataset | ef | pair | p50 ratio | p50 ranges overlap | p99 ratio |
|---|---|---|---|---|---|
| sift128 | 50 | L3br / L3b (Rust / C) | 0.947 | yes | 0.924 |
| sift128 | 50 | L3pr / L3p (Rust / C) | 1.044 | yes | 1.083 |
| sift128 | 50 | L1 / L4r (Java / Rust) | 1.492 | no | 1.564 |
| sift128 | 50 | L1 / L3br (Java / Rust) | 1.428 | no | 1.521 |
| sift128 | 50 | L1 / L3pr (Java / Rust) | 1.061 | yes | 1.067 |
| sift128 | 100 | L3br / L3b (Rust / C) | 0.982 | yes | 0.968 |
| sift128 | 100 | L3pr / L3p (Rust / C) | 1.049 | yes | 1.057 |
| sift128 | 100 | L1 / L4r (Java / Rust) | 1.378 | no | 1.381 |
| sift128 | 100 | L1 / L3br (Java / Rust) | 1.298 | no | 1.340 |
| sift128 | 100 | L1 / L3pr (Java / Rust) | 0.985 | yes | 0.966 |
| dbpedia768 | 50 | L3br / L3b (Rust / C) | 0.961 | no | 0.969 |
| dbpedia768 | 50 | L3pr / L3p (Rust / C) | 1.017 | yes | 1.021 |
| dbpedia768 | 50 | L1 / L4r (Java / Rust) | 1.233 | no | 1.219 |
| dbpedia768 | 50 | L1 / L3br (Java / Rust) | 1.227 | no | 1.207 |
| dbpedia768 | 50 | L1 / L3pr (Java / Rust) | 1.068 | no | 1.060 |
| dbpedia768 | 100 | L3br / L3b (Rust / C) | 0.967 | yes | 0.954 |
| dbpedia768 | 100 | L3pr / L3p (Rust / C) | 1.012 | yes | 1.011 |
| dbpedia768 | 100 | L1 / L4r (Java / Rust) | 1.236 | no | 1.234 |
| dbpedia768 | 100 | L1 / L3br (Java / Rust) | 1.218 | no | 1.221 |
| dbpedia768 | 100 | L1 / L3pr (Java / Rust) | 1.065 | no | 1.065 |

## T22c: the Java-versus-native reading with L4r in place of L4

Rule: T22c, the Java-versus-native reading. The ladder's decision reading, copied from the ladder section above with L4r in place of L4 (reading 1 on L3br and L3pr, reading 2 with F, J, R and the thresholds 0.15 and 0.5, reading 3 as L3br against L4r); T, H and the best Java rung come from the ladder rows of the same graph as described above. Also reported, without a threshold: p50 and p99 of every arm at equal `ef`, the ratios Rust / C and Java / Rust (L1 and L0 against L4r, L3br, L3pr).

- sift128: ladder result directories of this dataset: 0; of them with L0, L2 or L2w rows on the smoke graph (fp 4c91dffb8b854b74): 0; smoke rows with arm L0: 0; T22c is **NOT COMPUTED** for this dataset (the rule: no ladder rows of the same graph means T22c is not computed and says so): the ladder rows (T, H, the best Java rung) the reading needs do not exist on this graph.
- dbpedia768: ladder result directories of this dataset: 0; of them with L0, L2 or L2w rows on the smoke graph (fp dec372d734f4d3a): 0; smoke rows with arm L0: 0; T22c is **NOT COMPUTED** for this dataset (the rule: no ladder rows of the same graph means T22c is not computed and says so): the ladder rows (T, H, the best Java rung) the reading needs do not exist on this graph.

**T22c NOT COMPUTED** on 2 of 2 datasets (the ladder rows of the same graph are missing). The equal-ef p50 and p99 of every arm and the Rust / C and Java / Rust ratios, which the rule asks for without a threshold, are in the tables above.

Rule (repetition): Repetition rule (DECISIONS #240): the claim is a ratio of about 1.1x, so 5 fresh JVMs per arm (the rule says 10 or more below 1.3x; the smoke test is pre-registered as a smoke test at 5, and a ratio that decides T22b within 5 percent of the threshold is re-run with 10 or more before it is quoted outside the notes).

## Cross-check against the harness's own report

- harness: T22b HOLDS (parity in 4 of 4 cells), T22a cells checked 12, holds 12, NOT COMPARABLE 0; here: T22b HOLDS (4 of 4), T22a real cells 12, holds 12
- Rust / C p50 ratios of the harness report (12 values) against this script: values differing by more than 0.0006: 0
- cross-check result: agrees on every item above

## Verdicts

| rule | verdict | bar | measured |
|---|---|---|---|
| T22a | HOLDS | same top-10 set for at least 0.98 of the queries, recall within 0.002 | real graph 12 of 12 comparisons; synthetic gate 2 of 2 sections |
| T22b | HOLDS | L4r p50 within 1.1x of L4 in at least 3 of 4 cells | 4 of 4 cells |
| T22c | NOT COMPUTED | needs ladder rows of the same graph | 2 of 2 datasets without them |
