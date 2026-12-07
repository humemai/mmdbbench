I am writing the rules of the measurement half of this issue down before its first timed run. The class-data-sharing archive shipped in #332; what is open is the cold first read and the idle memory, before and after, with one method.

One thing I found while building the study decides which wheels it compares: the archive (`arcadedb/jre/lib/server/classes_coh.jsa`, @JSA@ bytes) is in `@V2@` and in `26.11.1.post1` and the other post releases of 26.11.1 (#332 landed on the 26.11.1 release branch), and it is not in `@V1@`. The 26.12.1 development wheels on PyPI (`26.12.1.dev0` and `26.12.1.dev2`, uploaded 2026-11-07) were built before #332 and hold no `.jsa` file either, so they cannot show the effect and are not part of this study. The "after" wheel is the newest wheel with the archive, `@V2@`. A 26.12.1 wheel built after the merge needs its own run.

**Question.** Does the archive shorten the cold first query and the first queries after it, and does it change the idle memory of a process that has just opened a database? Each sample is one fresh process on one JVM wheel that imports `arcadedb`, opens an existing database of 100,000 documents, and runs 120 queries of the same SQL text (`SELECT FROM D WHERE k = ?`, only the parameter changes).

| arm | wheel | what it is |
|---|---|---|
| A | `@V1@` | before the archive, the reference |
| B | `@V2@` | with the archive, the JVM default `-Xshare:auto` |
| C | `@V2@` with `-Xshare:off` | the same wheel without the archive |
| Y, Z | `@V2@` and `@V1@` again | the A/A controls of the pairs below |

Pairs, as compared arm over reference arm: B/A (the issue's before and after) and B/C (the archive alone, nothing else differs). Each is read per figure, and each figure is its own claim.

Deciding figures (every other figure of a run is reported only): the first query (cold), the 10th query, the 20th query, resident memory (RSS and RssAnon) right after the open and before any query, the time of `import arcadedb`, and the time of `open_database`. The warmed median of queries 21 to 120, the memory after the 20th query and at idle, and the proportional set size are reported only.

**Verdict, per pair and figure** (the median of the per-round ratios compared / reference with a 95% bootstrap interval, 10,000 resamples, seed 1; below 1.00 the compared arm is faster or smaller):

| verdict | condition |
|---|---|
| WIN | the upper end of the interval is below 0.90 |
| NO CHANGE | the whole interval lies inside 0.97 to 1.03 |
| WORSE | the lower end is above 1.10 |
| GRAY | anything in between |

A verdict stands only with at least @MINPAIRS@ clean pairs and no collision with another timed job. The A/A control of a pair must be clean (its interval inside 0.97 to 1.03); with a noisy control only a WIN or WORSE whose interval lies wholly outside the control's interval is reported, and anything else reports nothing. I do not call anything a win that my own rule calls GRAY.

<details>
<summary>Pins, method, validity, interference rule, repetitions, and limits</summary>

**Pins.**

| What | Pin |
|---|---|
| `arcadedb-jvm` `@V1@`, linux x86_64 | sha256 `@SHA1@` |
| `arcadedb-jvm` `@V2@`, linux x86_64 | sha256 `@SHA2@` |
| Python | 3.12, JPype1 1.7.1 |
| settings | every setting is the wheel's default except the maximum heap: the same explicit `-Xmx@HEAP@` for every arm (the wheels' default is half of the physical memory), and `-Xshare:off` in arm C only |
| host | my laptop (Core Ultra X9 388H, Linux), the two E cores of one compare lane, turbo off (`no_turbo` 1, E cores about 1.7 GHz), `powersave` governor, the desktop held on cores 0 to 3. The figures are relative only |
| kit | the checksum file of the scripts has sha256 `@KIT@` |

**Method.** Each database is built once, untimed, by the wheel that will read it, and every process opens a fresh copy of it, so the files are warm in the page cache and no arm reads a database that another wheel wrote. A process starts the clock before `import arcadedb`; the open starts the JVM. Memory is read from `/proc/self/status` and `smaps_rollup` of the process outside every timed span, at four phases: after the import (before the JVM exists), right after the open, right after the 20th query, and at idle (after the 120th query and one second). Each process also reports whether a `.jsa` file is mapped into it (`/proc/self/maps`), and a run counts only if that matches its arm (mapped in B and Y, not in A, C, and Z). The JVM arguments, the wheel version of the unzipped tree, and every answer are checked in every process.

**Validity, checked before any verdict.** A figure is INVALID when a run did not report the wheel and archive state of its arm, when a wheel pin differs from the unzipped files, when three runs in a row failed, or when another timed job overlapped a round (collision, from my interference sampler). A run counts only when its answer check passed. A figure is WEAK with fewer than @MINPAIRS@ clean pairs at the round cap. INVALID and WEAK figures report nothing and stay on disk with their reason.

**Interference rule.** A process starts when the package is at most 70 C, after at most 180 s of waiting, and the later processes of a round also at most 2 C above the first. A round is dropped as a pair when the two arms' throttled share of the run (`throttle_ms`) differs by more than 1 percentage point, when their start temperatures differ by more than 5 C, or when my interference sampler marked either arm (more than half a core of other work on other cores, other benchmark work outside cores 0 to 3 and outside the accepted sibling compare lanes, a camera, or a suspend). Other benchmark load on cores 0 to 3 (the owner and system cores) does not drop a pair; this is the exclusion rule of the amendment of 2026-12-07 of #353, and the scorer prints the rounds it kept because of it.

**Repetitions and stopping.** Each round runs every arm @REPS@ times back to back, fresh process each time, the arm order rotated and reversed in alternate rounds so that the arms interleave (A, B, A, and so on across rounds). Round 0 is warm-up and dropped, then @CLEAN@ rounds, @PROCS@ processes per arm. The value of a round is the median of its @REPS@ processes. If a deciding interval is wider than 0.10 of its median, two more rounds are added at a time, up to @FIRSTMAX@ rounds in the first run; the declared rerun below also adds them while the A/A control of a deciding figure is noisy, up to @MAXCLEAN@ rounds. No round is added because a result looks close. No round starts after the time limit of a run (4 hours); the study goes on in the next run, at most 3 runs, and nothing is read between the runs.

**Rehearsal.** Every arm runs for 2 rounds at 2,000 documents first. It checks the setup and is never read as a result.

**Amendment of 2026-12-07 (the one declared rerun `main-r2-n1`).** The first run (`main-n1`, kit sha above before this amendment: `80ecc9cf768c89c724c7b46b76b93c8c6b463772aa66daa1c10e50f853bdc718`) read its other gating figures but not the 10th and 20th query, whose A/A controls were noisy. The rerun runs the same arms, thresholds, verdict rule, and A/A rule on a fresh folder. Two things change in the kit, made after seeing the first run's A/A widths and no other figure of the 10th and 20th query: the cap of rounds goes from @FIRSTMAX@ to @MAXCLEAN@, and rounds are also added two at a time while the A/A control of a deciding figure is noisy (the first run added them only for a wide interval). This is a new kit checksum, the one in the pins table. No threshold changes. The first run's figures stand as posted and the rerun does not replace them. Whatever the rerun reads is reported, including NOT READ again.

**Reruns and changes.** A read verdict is final, including GRAY. A change of arms, thresholds, or pins after a timed run is a new study with a new comment first. A rerun after INVALID or WEAK is announced with its own comment before it starts.

**Limits.**

- One database of 100,000 small documents, one SQL text, one host, one thread, two cores, files warm in the page cache. The first read of a cold disk is not measured.
- The heap is fixed at `-Xmx@HEAP@` for every arm, so the figures say nothing about the default heap of a machine with a large amount of memory. The archive is the one the JVM maps by itself for a heap below 32 GB.
- The archive holds the JDK's classes only. The engine's own classes are loaded as before, so I do not expect it to remove the cold first query.
- `@V2@` differs from `@V1@` in more than the archive (the glue changes of the post releases), so the pair B/A is the shipped before and after and the pair B/C is the archive alone. A/A copies give each family its own noise floor.
- Relative figures only.

</details>
