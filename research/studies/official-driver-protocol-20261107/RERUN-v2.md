<!-- REMOVE WHEN: the study (README.md here) is reported or dropped. Written 2026-11-08 BEFORE any v2 line was queued or run. -->
# Rerun v2 of official-driver-protocol-20261107 (a new study, README "Rule" point 8)

## What went wrong (evidence: `ab-native/invalid-diagnosis-20261108.md`)
- The first ab-native run is INVALID under rule 4: `cy.read1` and `cy.read100` (the two ops that return `age`) gave different answer digests across arms and rounds.
- Cause: arm B (Bolt, reference group) runs `cy.update1` (`SET q.age = (SALT + i) % 997 + 10` on `PID[0..5999]`). `cleanup()` reset `Crud.qty` but nothing reset `Person.age`, so a client that ran after B read other ages (diagnosis section 2).
- The ab-jvm run that was in progress when the diagnosis was written has the same flaw (diagnosis section 4).

## What changed (nothing else)
- `client-v2/`: a copy of `client/` (`cp -p`). `matrix.py` and `correctness.py` are byte-identical to `client/`.
- `client-v2/speed_client.py` (`diff -u` against `client/`: +66 -1 lines, 5 hunks): line 6 docstring note; line 19 the import adds `N_PERSONS, persons`; lines 149 to 208 the new block (`SEED_AGE`, `age_state()`, `reset_ages()`); line 218 `reset_ages()` as the last statement of `cleanup()`, outside its `try`; line 305 `result["age_reset"] = AGE_STATE` (digests and counters, no latency).
- The reset: every `cleanup()` call (start of a client, after update, tx and insert ops, in the bulk loops, at the end) reads all `Person` ids 0 to 19,999 in 20 chunks of 1,000 plus a row count, compares with the seed, restores differing ids with one `UPDATE Person SET age = v WHERE id IN [...]` per seed value, reads again, and raises `RuntimeError: STATE-DRIFT` if any row still differs, a row is missing or extra, or the digest of all ages is not the seed digest. Chunks keep the client's peak RSS (a reported figure) flat.
- The seed is what the loader wrote: `inputs/harness/setup_data.py` builds its `/batch` rows from `common.persons()` (age from `default_rng(11).integers(18, 80)`). The first run of the dry stores `start_digest` before any reset: for the first client on a fresh container (L, round 0) it must equal `seed_digest`.
- Ops that write state, all arms (`run_ab.sh arm_ops`): `Person.age` only by `cy.update1` of B. `Crud.qty` by `sql.update1` (L X O Z G P M) and `sql.tx1` (L X O Z G P), reset by the existing statement. `BulkDoc` and `BulkPerson` by `sql.ins200`, `sql.bulk`, `cy.bulk`, deleted by the existing statements. Redis `kv.set` keys: read only by `kv.get`, which has no digest; not reset.
- `run_ab_v2.sh` (new launcher, +13 -1 against `run_ab.sh`, selected by `SCRIPT=run_ab_v2.sh`): the client directory is `$ODP_CLIENT_DIR` (default `client-v2`; `run_ab.sh` hard-codes `client/`); a `STATE-DRIFT` line in a run's output stops the leg (exit 1); a real leg refuses to start unless the scored dry run (`ab-native-dry-v2`) has a RESULT for L X O G Z B in rounds 0 and 1 and no `answers differ` or `arm identity` line in its `weak.txt`.
- New files: `find-pids-v2.sh` (read-only pid finder), `test_age_reset_v2.py` (offline logic test, passed), `QUEUE-LINES-v2.txt`, `STOP-AND-SWAP.md`, this file. `README.md` gained one line (line 2). `SHA256SUMS`: the README entry refreshed, six entries added, no other entry touched.

## What did NOT change
- Arms, wheels, image ids, `PINS`, `env.sh`, `uvrun.sh`, ports, the op list of every arm, calls 2000, warm-up 500, arm rotation, CPU pinning (cores 6,7; container on 4,5 between rounds), the timed lock and gates.
- Every line of `speed_client.py` outside the five hunks: request building, timing loops, digests and warm-up of L X O G Z are byte-identical. `inputs/` (loader, routes, lean client) and `score.py` are untouched: INVALID still means rerun, the rule is not weakened.
- `client/` and `run_ab.sh` are byte for byte as the first runs used them (checked against `SHA256SUMS`).

## Rules and status
- The pre-registered rule (README "Rule", points 1 to 11) is the rule of the rerun, unchanged. This file was written before the rerun was queued or run; the rerun is a new study under rule 8, not a re-score.
- No speed figure of the first ab-native or ab-jvm data has been read (rule 4: INVALID, report nothing). Rule 9: the first ab-native run stays on disk as INVALID with its diagnosis; the ab-jvm data stays on disk unscored. Neither is pooled with the rerun.
- New OUT names: `ab-native-dry-v2` (2 rounds, no timing claim), `ab-native-r2`, `ab-jvm-r2`. Naming note: rule 6 reserves `-r2` for the one confirmatory rerun of a GRAY. Here `-r2` is the first run of the new study, so a GRAY on it gets its one confirmatory rerun as `ab-native-r3` and `ab-jvm-r3` (same rule, written now, before any run).

## Open
- The new SQL (`UPDATE ... WHERE id IN [...]`, `/query` with `limit -1`) has been tested only against an in-memory fake. The dry run is its first test on the engine; a failure raises `STATE-DRIFT` and stops the leg.
- The reset adds about 21 untimed requests per `cleanup()` call, the same for every arm and outside every timed block. Its effect on timing is not measured; the A/A control X to Z is the check.
