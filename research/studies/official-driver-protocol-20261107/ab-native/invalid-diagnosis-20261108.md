# ab-native INVALID diagnosis, 2026-11-08 (read-only, no figure read)

Cause class: (b), with a correction to its wording. The statement is deterministic. The database state is not: the Bolt reference arm B rewrites `Person.age` in every round and nothing restores it. Not (a): clients do NOT agree within every round. Not (c): every disagreement is explained by where B ran.

## 1. What cy.read1 sends

- Statement (`inputs/harness/routes.py`, `CY["read1"]`): `MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age`.
- Parameter (`cy_params`): `{"id": PID[i % 6000]}`, `PID = default_rng(21).integers(...)`. Fixed seed, no per-round or per-arm salt. The digest (`speed_client.py:158`) sends `i = 0..19` for cy.read1 and `i = 0..4` for cy.read100, sorts the row strings (no ordering issue), keeps `name` and `age`.
- So the parameters are identical in every round and arm. The answer is identical across clients only while `Person.age` is unchanged. Between rounds the answer is expected to be the same only if the data is the same.
- cy.read100 is the same story (`WHERE p.grp = $g`, returns `id, name, age`).

## 2. How the scorer groups, and the per-round evidence

`score.py:54-63`: one dict per op over ALL runs of arms L X Z O G, keyed by digest only (no round, no time). Result: 17 distinct cy.read1 digests across the 21 rounds. Grouping within a round is NOT enough: 9 of 21 rounds (2 to 9 and 20) still have two digests among L X Z O G. The `.txt` keeps only the 16-hex digest, not the rows, so the differing answers cannot be shown.

Runs sorted by `t0` from `.meta`, digest prefix of cy.read1 (B is the Bolt arm, read-only here, then writes):

| round | order of runs (arm:digest) |
|---|---|
| 2 | X:b909cf7b O:b909cf7b G:b909cf7b Z:b909cf7b B:b909cf7b, then L:57739152 |
| 4 | O:251292e2 G:251292e2 Z:251292e2 B:251292e2, then L:7c58dbb6 X:7c58dbb6 |
| 9 | G:7d42564f O:7d42564f X:7d42564f L:7d42564f B:7d42564f, then Z:e55add28 |
| 11 | Z G O X L B: all 26cc2937 (B ran last, no change in the round) |

Round 4 is the case asked about: L and X (7c58dbb6) against O, G, Z (251292e2). L and X ran after B, the other three before it.

Over all 21 rounds every digest change is a run directly after a B run (0 exceptions). The next B-free epoch keeps its digest across the round boundary (round 2 pre-B and round 1 post-B both b909cf7b). Rounds 11, 13, 14, 16, 18 have B last or all five arms in one epoch, so they show no disagreement; from round 10 on all five arms share each epoch.

## 3. Other ops

Flagged: only `cy.read1` and `cy.read100` (the two ops that return `age`). All other ops have one digest or none: sql.read1, sql.read100, sql.read5000, ndjson.read5000, sql.noop (one digest each); the rest print no digest. sql.read1 is stable because `cleanup()` (`speed_client.py:148`) runs `UPDATE Crud SET qty = 1 WHERE qty <> 1` before each run; it has no matching reset for `Person.age`. Cleanup only deletes persons with `id >= 1,000,000`. The INVALID line holds no other reason.

## 4. Verdict on cause: (b)

- B's op list (`run_ab.sh:31`): `cy.read1,cy.read100,cy.update1`. `cy.update1` runs `MATCH (q:Person) WHERE q.id = $id SET q.age = $age`, `age = (SALT + i) % 997 + 10`, `SALT = (rep*131 + sum(ord(arm))*7) % 997`, so each B run writes new ages to `PID[0..~2500]`, which include the digest's persons.
- It is an inference (the rows are not kept), but it fits all 21 rounds and both ops with no exception. Nothing in the data points to a driver or engine difference between clients: inside any single B-free epoch all of L X Z O G (HTTP lean, driver 0.2.0, 0.4.0, gRPC) agree.
- Same flaw in the dry runs (`logs/native/dry`, `logs/jvm/dry`, 2 rounds each: both ops flagged). The ab-jvm leg (6 runs on disk) carries it too: it will be INVALID on the same ops unless the state is reset.

## 5. What the pre-registered rule says (README.md, Rule)

- Rule 4: "INVALID (rerun, report nothing): ... or the HTTP and gRPC arms give different answer digests for one op (a different answer is a correctness finding, not a timing)."
- Rule 8: "Changes after a run are a new study." Rule 9: "invalid and weak runs stay on disk with their reason." Rule 6 caps only GRAY reruns (one); no cap is written for an INVALID rerun.

The rule does not allow a re-score by a corrected checker without a stated deviation. Two options, not decided here.

| | A: rerun the leg | B: re-score the data on disk |
|---|---|---|
| What changes | Harness state hygiene: restore `Person.age` to seed values in `cleanup()` (or after B's block), landed before the run (a mid-run change splits rows). L X Z O G arms, pins and rule untouched. | `score.py` only: compare digests inside one epoch (the runs between two B runs, ordered by `.meta` t0; within-round grouping is not enough). |
| Rule fit | Follows rule 4 literally. Rule 8 touches the harness change: state it in the new OUT's README (untimed reference arm only). The invalid run stays on disk with this file (rule 9). | Deviates from rule 4 (INVALID means rerun) and from rule 8. Written down and committed before any figure is read, then stated in the report as a deviation. |
| Cost | About 3 h of timed lane for native, and the in-progress jvm leg must be stopped and fixed first or it repeats this, then about 3 h more. | No timed lane. About 1 h of code and review. Rounds 1 to 9 split into two epochs, so cross-client coverage of cy.* is thinner there than from round 10 on. |
| Open risk | None on validity. | The timed rounds ran with different ages per arm (same int width, no known mechanism for a speed effect, but untested). Reader sees a deviation. |
