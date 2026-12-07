# Many small vector indexes in one JVM (R2), DESIGN STUB 2026-11-07

REMOVE WHEN: the study is designed and queued (this file becomes its README), or R2 is dropped from `../../VECTOR-PROGRAM.md`.

Status: DESIGN STUB. Written 2026-11-07 from the queue review `research/queue-review-20261107.md` (T4). Nothing here has run, there is no script, and there is NO queue line: it is queued only after the sections marked TO DESIGN are filled and the draft numbers below are fixed. Plan and requirement table: `../../VECTOR-PROGRAM.md` (R2: "small collections: no rebuild on the query path; many small indexes in one JVM"; the gap list names this study as new). Standard: DECISIONS #240. The single-collection side of R2 is `../exact-vs-graph-extension-20261107/` (n500 to n100000 and arm D); this study is the part that one collection cannot show.

## Question

An agent owns a small collection (a few hundred to a few thousand vectors), inserts one vector per turn and queries right away. When K agents do this in ONE JVM, each with its own `LSM_VECTOR` index, does the per-turn query tail grow with K, and what does each index cost in memory, files and threads? The source map (`../../research/engine-vector-lifecycle-20261107.md`) says three things this study checks and does not assume: a query after a write on a graph under 1000 nodes rebuilds the graph on the caller's thread, that inline rebuild is limited by a JVM-wide budget of `1000 * maxConcurrentRebuilds` vectors in flight, and `maxConcurrentRebuilds` (default 1) is a JVM-scope setting behind one semaphore for the background rebuilds.

## Pre-registered rule (draft numbers, FIX BEFORE THE FIRST RUN)

- Arms: A = engine defaults; X = exact SQL scan on the same rows with no vector index (the extension study's arm, so the two studies share a baseline); Z = A again (A/A control). B (`maxConcurrentRebuilds` raised) only after A is measured and only if A shows queueing.
- Units: per-agent size n in {500, 1000, 3000} (both sides of the 1000-node line) crossed with K in {1, 10, 100} agents, one thread per agent, one insert and one query per turn, fixed turn count.
- Gating figure: query p99 per turn at K = 100 divided by the same at K = 1 at equal n (per-round ratio, bootstrap 95 percent interval, as `tools/ab.py --noise`). Info figures: query p50, rebuild count and rebuild seconds, heap and RSS per index, files per index, thread count, GC.
- Verdict: SCALES if the upper interval end is at most 1.5 at every n; CONTENDED if the lower end is above 2.0 at any n (then B is run, and the finding is a suggestion to the maintainers with the Java repro on the engine API, they decide); GRAY otherwise. Claims of 2x need 3 clean pairs, 1.3x to 2x need 5 or more, below 1.3x need 10 or more (the repetition rule, memory `repetitions-scale-with-the-claim`).
- Validity: INVALID if the A/A control is not clean, a COLLISION is logged, or an arm-identity check fails (DECISIONS #240 point 4); WEAK if the round plan ends with fewer clean pairs than the claim needs.
- Packages: native first, JVM second, one OUT each, never pooled (the JVM-wide settings live in one process per package).

## TO DESIGN (nothing below is decided)

1. Harness: Java on the engine API or the Python bindings (a thread per agent shares the GIL on the Python side, so Java is the cleaner way to see the engine); the answer decides the packages.
2. Memory budget on the laptop (K = 100 indexes at 3000 x 768-d floats is about 0.9 GB of vectors before graphs) and the heap setting; K = 1000 only if the budget allows.
3. Cores: a timed study on 6,7 (two threads for 100 agents is its own confound; the rule must say how K threads map to 2 cores, or the study goes to the mini).
4. Resource profile per DECISIONS #240 point 11, PINS, and the dry run.
