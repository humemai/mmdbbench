# lane-layout-20261205: pre-registration

REMOVE WHEN: `docs/lanes.md` of humem-ops carries one layout per host from this study (tae898/humem-ops#765) or the owner drops the question. Private notes tree: never pushed.

Written 2026-12-05 before any timed claim. Rules change only by a new kit (`SHA256SUMS`). Screening study, not a benchmark result: no figure goes on a page or into a paper; it decides where the lanes sit on the cores.

## Question

For each host, which placement of the lanes on the cores slows each lane least when all lanes work at once, and gets the most work done? And does one fsync-heavy job slow a second one on the same disk enough that `io_heavy` must stay a lane rule?

The owner's prediction is a hypothesis to confirm or refute, not an assumption:

- Laptop: B (solo 4-7, compare1 8,9, compare2 10,11, bulk 12,13) beats today's A (compare 6,7 and 10,11, cores 4,5,8,9 empty, bulk 12,13). C (solo 4,5,8,9 beside compare 6,7 and 10,11, bulk 12,13) is the layout another agent is building into the profile; it is measured here and not touched.
- Mini: B (solo 0-5, compare1 6,7, compare2 8,9, compare3 10,11, each compare lane a whole physical core with both threads, bulk 12-17, spare 18,19) beats today's A (compare 0,2 / 4,6 / 8,10, one thread per physical core, bulk 12-17).

## Placements and cells

One copy of the cell runs on every cpu of a slot, so a slot is a job that fills its lane. Slots named `bulk` are fillers (untimed work): reported, never judged. Every slot runs the same cell (the filler is the cell itself).

| host | placement | slots (cpus) |
| --- | --- | --- |
| laptop | A | c1 6,7; c2 10,11; bulk 12,13 |
| laptop | B | solo 4,5,6,7; c1 8,9; c2 10,11; bulk 12,13 |
| laptop | C | solo 4,5,8,9; c1 6,7; c2 10,11; bulk 12,13 |
| mini | A | c1 0,2; c2 4,6; c3 8,10; bulk 12-17 |
| mini | B | solo 0-5; c1 6,7; c2 8,9; c3 10,11; bulk 12-17 |

Job types, each measured on its own, never mixed in one cell (the ladder's programs, byte for byte, one thread per copy, fixed seeds). The profile's classes and locks map onto them:

| type | cell | what it stands for | profile word |
| --- | --- | --- | --- |
| compute | `w1` SQLite in memory, CPU and L2 bound | compute-bound studies | class `compute`, no lock |
| mixed | `w3` top-10 dot-product search, 614 MB of vectors | the shape of the vector studies | reported on its own |
| bandwidth | `w2` streaming sum over 1 GiB in 32 MiB chunks, far above the L3 (18 MB laptop, 24 MB mini) | scans and memcpy-style loads | lock `bw_heavy` (max 1 today) |
| io | `w4i` 4096-byte append plus fsync per commit, on the host's real disk (`~/build-scratch`, never tmpfs) | commit-heavy and ingest work | lock `io_heavy` (max 1 today) |

Bulk copies run at nice 19 in every placement. Disk test for R5 besides: `w4s` (4096 bytes) and `w4l` (262144 bytes, a bulk write) with two copies on two cores (plan D).

## Runs

A round has, per placement: each slot alone, the A/A run (the first slot alone a second time: same cpus, same cell, same clock), and all slots at once. All runs of all placements of a round go in one seeded shuffle (seed 20261205, per round), so drift does not line up with a placement. Each run: cool-down gate (at least 20 s, then the package below 80 C laptop or 70 C mini, cap 300 s, the result is recorded), copies pinned one cpu each with `taskset`, barrier, 5 s warm-up, 20 s measured, sampler every 2 s (package temperature, frequency of used cpus, package throttle counter, busy share of every cpu the run does not use). 5 rounds per cell. Resumable. The claim is the host's solo lane and the harness widens its own affinity to the cpus a placement names (the solo lane holds fewer cpus than a placement with a bulk slot uses) and runs on a system cpu (laptop 14, mini 18); it exits 4 when taskset cannot use them.

Per round and slot: ratio = median per-copy throughput with all slots running / median per-copy throughput of the same slot alone, same round. A/A ratio = second alone run / first alone run. Intervals: bootstrap over the 5 rounds (10000 resamples, seed 20261205, median, 2.5 and 97.5 percent), by `analyze_place.py`.

## Decision rules (fixed now)

- R0, validity. A placement and cell is valid when its A/A interval lies inside 0.95 to 1.05. Otherwise it is UNDECIDED (reported, not excluded from the tables, not a candidate).
- R1, slot grade (timed slots only). tight: median ratio at least 0.95 and interval lower bound at least 0.90. loose: median at least 0.90 and lower bound at least 0.85. Anything lower fails. Bulk slots are information.
- R2, candidates, per job type (compute `w1`, mixed `w3`, bandwidth `w2`, io `w4i`, each on its own). A placement is a candidate for a type when it is valid for that type and every timed slot is at least loose.
- R3, the winner per host and per job type. Timed work = sum of all copies' throughput of the non-bulk slots with all slots running. A candidate other than A beats A when, in that type's cell, the interval of (its timed work / A's timed work, same round) lies above 1 and its work per timed cpu is at least 0.90 of A's (lower bound), so a placement does not win only by using more cpus badly. Among those that beat A the larger median wins. When none beats A, A stays. When A itself fails R2, the verdict says so and the candidates are ranked the same way. Whatever the data does not decide stays as it is in `docs/lanes.md`.
- R6, the locks, per type. For every type a placement that is a candidate shows that every lane of it may run that type at the same time at the loose bar: the lock of that type may then rise to the number of lanes of that placement. A type with no candidate keeps max 1 per host. `bw_heavy` is read from `w2`, `io_heavy` from `w4i` (and R5), compute from `w1`; `w3` says which of the two the vector studies are closer to.
- R4, what the owner is told besides the winner: the absolute per-copy throughput of each lane alone in each placement (a compare lane of both threads of one core is not the same measurement as two cores, and published rows keep coming from the solo lane), the throttle counter, the frequency, the foreign-busy count.
- R5, disk. For `w4s` and `w4l`: ratio of a copy beside a second copy over the same copy alone (cpus on two different cores). If the median ratio is below 0.90 for either, `io_heavy` stays a lane rule for jobs of that shape; if both are at 0.90 or above with the A/A gate met, it is not needed for that shape. The laptop ladder (#352) already measured about 0.52 for the 4096-byte commit; this repeats it with the A/A control and adds the large write.

## System cores: bulk on them or not (variant M against S, rule R7)

S keeps the system cores free (laptop 14,15; mini 18,19; the Worker, Tower, Docker and ssh daemons live there at their usual priority) and runs the bulk copies on 12,13 (laptop) or 12-17 (mini). M lets the bulk copies use the system cores too (laptop 12-15, mini 12-19). Bulk copies always run at `nice -n 19`. Placement for the timed slots: laptop C (solo 4,5,8,9; c1 6,7; c2 10,11), mini B (solo 0-5; c1 6,7; c2 8,9; c3 10,11); the timed slots run `w1`. The bulk filler is a CPU job (`w1`) or a disk job (`w4i`, 4096-byte appends with fsync, the shape of a store load). Four placements per host: `S_cpu`, `S_disk`, `M_cpu`, `M_disk`; the timed slots' alone figures and the A/A control are measured once, in `S_cpu`, and every placement uses them (same cpus, same cell). Claim `OUT=sys`.

Two things are measured per run: (1) the ratios of the timed slots as in R1; (2) the daemons: the age of the Worker's heartbeat snapshot (`taken_at`, written every 60 s) every 5 s, and the age of the Tower's own view of it (the `/health` page, whole minutes) every 20 s. Thresholds fixed now from the Tower's rule (a snapshot is stale after 3 times its 60 s interval, `docs/tower.md`): a heartbeat sample is LATE when older than 90 s (1.5 times the interval), and a Tower view is STALE at 3 minutes. Only the Worker heartbeat and the Tower's view of it stand for the daemons here (Docker and ssh are not probed).

- R7. Merging the bulk lane onto the system cores is accepted for a bulk filler when, in M for that filler, every timed slot is at the tight bar (median ratio at least 0.95, lower bound at least 0.90, the A/A band) and the number of LATE heartbeat samples and of STALE Tower views is no higher than in S for the same filler (zero when S has none). Both fillers must pass, otherwise the merge is accepted for the passing filler only and the lane rule says which bulk jobs may use the system cores.

## Queue (Tower only, no cell_class, never by hand)

Each claim is one solo-lane claim of `lane-layout-20261205`: `smoke` first (writes `smoke/PASS`; proves the kit runs and that the affinity widening works), then `w1`, `w2`, `io`, `sys`, `w3`, `disk` each `after` the smoke. Estimated hours from `est_runs.py` (basis: the ladder's 64.7 s per run).

| host | claim | runs | hours |
| --- | --- | --- | --- |
| laptop | smoke | 33 | 0.1 |
| laptop | w1, w3, w2, io | 85 each | 1.5 each |
| laptop | disk | 40 | 0.7 |
| laptop | sys | 60 | 1.1 |
| mini | smoke | 30 | 0.1 |
| mini | w1, w3, w2, io | 65 each | 1.2 each |
| mini | disk | 40 | 0.7 |
| mini | sys | 65 | 1.2 |

## Limits (stated before the run)

Five rounds give a median and a rough interval, not a tight one. The cells are synthetic single-thread copies; a real job has threads that share data. The filler of the other slots is the same cell, not the jobs that will really run there. The desktop runs on the laptop's cores 0-3 as on any day. The ladder's laptop figures (cores 4-13, 168 runs) and `#599` (A, W, M, X on the laptop) are the context; this study adds the solo-beside-compare placements and the A/A control per placement. Mini cores 12-19 are two groups of E cores; the bulk filler sits on 12-17.

---

## Addendum 2026-12-06: placement set M for the mini (written before any run of it)

REMOVE WHEN: the mini layout in `docs/lanes.md` of humem-ops is settled from this study (tae898/humem-ops#765) or the owner drops the question. No rule above is changed; this section only adds placements, labels and one check.

### Why

Rule L5 of humem-ops forbids a compare lane on two SMT siblings, so mini placement B (compare lanes 6,7 / 8,9 / 10,11) cannot be used. The 2026-12-05 mini runs (A and B, `w1`, `w3`, `w2`, `io`, `sys`, `disk`) stay as they are and are the context. Two new placements are tested with the same cells, the same rounds, the same cool-down gate and the same analysis rules. Mini topology (checked read-only with `lscpu -e` on 2026-12-06): cpus 0-11 are P-core threads, each pair (0,1) (2,3) ... (10,11) one physical core with a private L2; cpus 12-19 are E cores without SMT, L2 shared per group 12-15 and 16-19; one L3.

### Placements (mini only, `PLACES_M` in `config.env`)

| placement | slots (cpus) | siblings and system |
| --- | --- | --- |
| A (control, measured again here) | c1 0,2; c2 4,6; c3 8,10; bulk 12-17 | siblings 1,3,5,7,9,11 idle; system 18,19 |
| M | c1 0,2; c2 4,6; solo 8,9,10,11 (two whole P cores); bulk 12-17 | siblings 1,3,5,7 idle; system 18,19 |
| E3 | c1 0,2; c2 4,6; solo 8,9,10,11; c3 12,14 (E cores, 13,15 idle); bulk 16,17 | siblings 1,3,5,7 idle; system 18,19 |

One copy of the cell on every cpu of a slot, as above. The first slot (`c1`, cpus 0,2) is the A/A slot in all three, so the A/A control is the same cpus and the same cell everywhere. Bulk copies run at nice 19. The driver still runs on cpu 18. Placement A is measured again in every `m-` claim, in the same shuffle as M and E3; the 2026-12-05 A rows are never used as the reference of M or E3, and the `m-` rows files are analysed on their own (never merged with the old `w1`, `w2`, `w3`, `io` rows files, which hold another A).

### Claims (Tower only, solo lane, never by hand; mini only)

`OUT=m-smoke` first (proves the kit runs and writes `m-smoke/PASS`; cells `w1` on small data and `w4i`, all three placements, one round), then `m-w1`, `m-w3`, `m-w2`, `m-io` each after it. Each of the four is one cell over A, M and E3, 5 rounds, with every slot alone, the A/A run and all slots at once, one seeded shuffle per round (seed 20261205). No `m-` label for `disk` (R5 does not depend on the placement) and none for `sys` (R7 stays as read on 2026-12-05; no variant with bulk on the system cores is tested for M or E3, their system cpus 18,19 stay free). Estimated hours from `est_runs.py`, basis 64.7 s a run, 12 s for the smoke:

| host | claim (`OUT`) | runs | hours |
| --- | --- | --- | --- |
| mini | `m-smoke` | 38 | 0.13 |
| mini | `m-w1` | 95 | 1.71 |
| mini | `m-w2` | 95 | 1.71 |
| mini | `m-w3` | 95 | 1.71 |
| mini | `m-io` | 95 | 1.71 |
| mini | all five | 418 | 7.0 |

### What each rule means for M and E3

- Timed slots (R1, R2, R3, R6): A has `c1`, `c2`, `c3`; M has `c1`, `c2`, `solo`; E3 has `c1`, `c2`, `solo`, `c3`. `bulk` is information only. The ratio is the one above (all slots running over that slot alone, same round, median of 5 rounds, bootstrap 2.5 and 97.5 percent). Grades are unchanged: tight is median 0.95 and lower bound 0.90, loose is median 0.90 and lower bound 0.85.
- R0: a placement and cell is valid when its own A/A interval lies inside 0.95 to 1.05, as before. A placement with no valid A/A for a job type is UNDECIDED for that type.
- R2: M or E3 is a candidate for a job type when it is valid for it and every one of its timed slots (including `solo`, and `c3` of E3) is at least loose. A is judged the same way from its own rows of the same claim.
- R3: M or E3 beats A for a job type when the interval of (its timed work / A's timed work, same round) lies above 1 and its work per timed cpu is at least 0.90 of A's (lower bound). Timed cpus: A 6, M 8, E3 10. Wording of the verdict lines is the analyzer's, unchanged (including "undecided or A fails its own bar" when A is not a candidate).
- R4: the absolute per-copy throughput of every slot alone is reported as before. A `solo` slot of two whole cores and a compare lane of one thread per core are not the same measurement, and published rows keep coming from the solo lane.
- R6: the lock reading is the analyzer's, unchanged: a job type may share lanes only for a placement that is a candidate for it.
- R5 and R7: not repeated (see Claims).
- NEW, NOWORSE (the only added check; it changes no rule above). The expectation is that a candidate must not make the live layout worse than A on any timed slot by more than the loose bar. For each job type and each of M and E3, per round and per timed slot, quotient q = (the slot's ratio in M or E3) / (the ratio of the mapped slot of A, same round). The map, fixed now: M `c1`->A `c1`, `c2`->A `c2`, `solo`->A `c3` (the solo lane sits where A's `c3` sat, cpus 8-11 against 8,10); E3 the same three, and its `c3` (cpus 12,14) -> A `c3`. Bootstrap over the 5 rounds as for every interval; the slot passes NOWORSE when the median of q is at least 0.90 and its lower bound at least 0.85 (the loose bar applied to q). A placement passes NOWORSE for a type when it is valid (R0, both it and A) and every mapped slot passes; a slot with no rows does not pass. Printed by `analyze_place.py` as `NOWORSE`, `NOWORSE VERDICT` and `NOWORSE SUMMARY` lines, only for placements named M or E3 (the output for the old placements is byte-identical; checked on the 2026-12-05 `w1`, `w2`, `w3`, `io` mini rows and on every laptop rows file). For slots with the same cpus in A (`c1`, `c2`) the all-running absolute per-copy throughput quotient is printed as information.
- What counts as a candidate to replace A in the live mini layout: M or E3 passes NOWORSE in all four job types (`w1`, `w3`, `w2`, `w4i`). Passing NOWORSE is necessary, not sufficient: where A is itself an R2 candidate for a type, R3 decides as written; where A fails R2 (as it did for `w1`, `w3`, `w2` on 2026-12-05), R3 gives no winner and the owner reads the NOWORSE lines and the tables. A placement that is worse than A at the loose bar in any one type is not a candidate for the live layout. Whatever the data does not decide stays as it is in `docs/lanes.md`. Locks stay as R6 reads them.

### Limits of the addendum

Five rounds, synthetic single-thread copies, the same limits as above. E3's `c3` sits on two E cores that share an L2 group with the idle 13,15, and its bulk sits in the group 16-19 with the system cpus 18,19; M and A have bulk 12-17 across both groups. The solo lane of M and E3 holds two whole P cores and compares with A's `c3` only through the ratio quotient, never through the absolute throughput.
