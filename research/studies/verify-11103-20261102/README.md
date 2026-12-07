# verify-11103-20261102

Verification of the #11071 part of lvca's ArcadeData/arcadedb PR #11103 (open when this was written, 2026-11-02; the PR also closes #11007 and #11012, edge-list scan performance, which is out of scope here). Written without building or running anything; nothing has been posted.

## The claim

Our report (#11071): since #11006 (merge `2940064d75`), vector search at 1536 dimensions is about 1.3x slower than before in the default configuration, on JDK 21 and 25. Cause, from reading the code: `LSMVectorIndex.searchCacheCapacity()` rounded a capacity whose power-of-two round-up did not fit the heap budget DOWN to a power of two. With `-Xmx3g`, 1536 dimensions (6,152 B per entry) and 100,000 ids it gave 65,536 slots, and ids 65,536 to 99,999 evicted ids 0 to 34,463 on every search.

The PR's fix: `FlatVectorCache` and `BinaryCodeCache` take any capacity (an id below it is its own slot, an id past it takes `id % capacity`), and `searchCacheCapacity(idRange, affordable, current)` (now static) is the id range rounded up to a power of two, cut to the budget itself when the round-up does not fit (which still covers the range whenever the budget does), growing only by an eighth or more once cut, and never shrinking. The PR puts the budget at about 122,000 entries for the report's case, so the head should hold a slot for every one of the 100,000 ids.

Claim to verify: at 1536 dimensions the head is no longer slower than the pre-#11006 jars, and is faster than its own base; at 128 dimensions the gain of #11006 is kept (the head is not slower than its base).

## Which comparison the original made, and what is reused

`ab1536.sh` (issue-128d-20261030) compared three arms of one harness: A = `c92aafe785` (the parent of the #11006 merge, i.e. the pre-#11006 baseline), B = `2940064d75` (the #11006 merge), C = B with `-Darcadedb.vectorIndex.searchCacheSize=131072` (a slot for every id). Result (median per-round ratio of p50): B/A 1.295 on JDK 25 and 1.317 on JDK 21; C/A 0.770 and 0.756; C/B 0.600 and 0.593. The 128-dimension cell of the #11003/#11006 verification was a single run per arm through `run.sh` (30,000 timed queries after 10,000 warm-up): after/before 0.67 on JDK 25 and 0.50 on JDK 21.

`ab11103.sh` is a parameterised copy of `ab1536.sh` (the original hard-codes the two jar dirs through its arguments and the `-D` arm, so it was copied, not edited), with the same harness and settings, and these arms:

| arm | jars | what it is |
|---|---|---|
| A | `c92aafe785` | pre-#11006 baseline (the original's A) |
| B | `bc35db341d` | the PR base: #11006 without the fix (the original's B, 56 commits later) |
| C | `a9b4a017df` | the PR head (two commits: `4fcdeb36e0`, then `a9b4a017df` review fixes in `EdgeListScanner`, `EdgeBucketMask`, `LocalDocumentType`; no vector index file) |

No `-D` arm: the fix is the default. The report's third arm is not rerun; `make_comment.py` quotes it from the old `ab1536-jdk{25,21}/out/rounds.tsv` as context (the cache size at which the old code recovered: `searchCacheSize=131072`).

Differences from the original, on purpose: 10 rounds instead of 6 (the 1536 gain against the pre-#11006 jars is under 1.3x and the 128-d claim is "no change": memory "repetitions scale with the claim"), a 128-dimension cell with the same round design as 1536 instead of one run (per-dimension query settings are the original's: 1536 at 10,000/5,000, 128 at 30,000/10,000), the engine jar sha256 checked inside every query container, and the build commit checked in every build log. `Repro128d.java` is a byte copy of the working-tree file the original used (untracked in git there; its mtime 2026-10-30 13:32 predates the ab1536 run).

## Expected result

- 1536 d: base/A above 1.1 (the control: the report reproduces on this harness), head/base about 0.6 (the report's slot-per-id arm measured C/B 0.60), head/A about 0.77 (the slot-per-id arm measured C/A 0.77), on both JDKs.
- 128 d: head/base within 0.9 to 1.1, head/A about the base/A of the original (0.5 to 0.7), on both JDKs.
- `make_comment.py` exits 2 and writes `comment.unexpected.md` if any of those thresholds fails (it names which); that is a finding to read, not a comment to post. Exit 1: an expected file, line or check is missing, nothing written.

## Commits (`shas.sh`)

PRE `c92aafe785aa96b91a429fe41a9f8a94c564d04e`, PARENT `bc35db341dbcb27b959d8143437cf6957c06f29d` (the PR base, jars exist from verify-10863 and verify-11100), HEAD `a9b4a017df05a1dee4208c80066f4d44f3b56a97`. If the PR head moves, change `HEAD` in `shas.sh`, rerun `jars.sh`, and change the `after=any:` file name of the queue lines; after the merge, set HEAD to the squash commit and rerun.

## How to run

1. `mkdir -p ~/build-scratch/verify-11103-20261102 && bash jars.sh > ~/build-scratch/verify-11103-20261102/jars.out 2>&1` dispatches one `build-engine-jars.yml` run on GitHub for HEAD (PRE and PARENT are present), no laptop cores, up to 45 min.
2. The two lines of `queue-lines.txt` (MEASURE 1, cores 14,15, `-m 7g`, like ab1536): `bash run.sh 25` and `bash run.sh 21`. Each does a smoke of all arms at N=2000 in both dimensions, builds 6 databases (3 jar sets x 2 dimensions, about 2.5 GB), then 10 rounds x 3 arms per dimension. Estimate 1 to 1.5 hours per JDK (from the ab1536 run, not measured). Output `~/build-scratch/verify-11103-20261102/jdk<J>/out` (`rounds.tsv`, `info.txt`, `SUMMARY.txt`, one log per container).
3. `uv run --no-project python -I make_comment.py` writes `comment.md`; post it on PR #11103 (it names #11071).

## Checked without running

`bash -n` and `compile()` + pyflakes on every script; `ab11103.sh` and `make_comment.py` were run end to end against a fake `docker` and synthetic numbers in a scratch directory (plumbing only: round order, row format, sha checks, summary, comment text, exit codes 0, 1 and 2). The real container steps (javac of `Repro128d.java`, the engine on the head jars) have not run.
