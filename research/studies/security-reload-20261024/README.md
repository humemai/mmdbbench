# security-reload-20261024 (PRIVATE: post nothing anywhere)

Question: can ArcadeDB server security re-apply a user's STALE groups after they were changed (a reload race)?
Lead: intermittent `ServerProfilingIT` failure (see ../serverprofilingit-20261023/). Upstream tree read: 7a258492fe.

## Code reading (upstream 7a258492fe), users/groups reload: NO stale-groups path found

- `ServerSecurity.users` is a volatile map, every writer REPLACES it (createUser/updateUser/dropUserLocally -> `publishLocalChange`, CAS loop).
  The users-file watcher (`UsersPolicy`, ReloadableSecurityArtifact) does `beginLoad()` = remember the map in force, read file, `publish()` =
  `USERS.compareAndSet(previous, newUsers)`; a change landing between read and publish makes the CAS fail and the read is dropped (#10460).
  `saveUsers` (atomic tmp+rename) runs BEFORE `publishLocalChange`, so the file is never older than memory except on HA replicated install (#10451 guarded).
- Per-database permissions: `ServerSecurityUser.databaseCache` is per user OBJECT; createUser/updateUser build a NEW object, so a dropped+recreated name starts with an empty cache.
  `ServerSecurityDatabaseUser.groups` is fixed at construction; `refresh()` swaps one immutable `AccessSnapshot`. `ServerSecurity.updateSchema` reads group config and publishes inside `permissionsPublishLock` (no lost update).
- So hypotheses (a) users/groups file reload and (b) cached per-database user: not supported by the code; phase 0 of the probe tests them empirically.
- Held `ServerSecurityUser` objects of long-lived connections: `revalidate()` re-resolves by name (password-compare only), already documented.

## Where the 1 ms timeout really comes from: SHARED, MUTATED statement + plan cache, keyed by SQL text, not by principal

- `engine/.../query/sql/parser/SelectStatement.java:367 setProfilingConstraints(db)` is called from `execute(...)` (lines 200, 218) on the statement object itself:
  `if (profiledTimeout > -1 && (timeout == null || timeout.val > profiledTimeout)) setTimeout(...)` and the same for limit. It only ever TIGHTENS, never resets.
- That statement object is the one held by `StatementCache` (`SQLQueryEngine.parseParameterized -> database.getStatementCache().getParameterized(query)`), shared by every principal of the database and cleared only on DB close / ALTER DATABASE.
  `SQLQueryEngine.query()` (lines 208-269) also does `statement.setLimit(new Limit().setValue(database.getResultSetLimit()))` on the same shared object.
- `SelectExecutionPlanner.createExecutionPlan` (line ~237-338) reads/writes `ExecutionPlanCache` under `statement.getOriginalStatement()` (the SQL text) only; the plan contains the TimeoutStep/limit of whoever planned it. The cache is invalidated by DDL (createSchema/dropSchema), not by user changes.
- Consequence, test: `readTimeout` test runs `select from Document1` as albert(readTimeout=1) -> the cached Statement keeps `timeout=1`. If `resultSetLimit` (albert, no timeout, same SQL text) runs afterwards, the statement still has 1 ms -> `TimeoutException: TIMEOUT clause of 1ms` at ServerProfilingIT.java:424 (the `database.query(...)` loop, not the `iterateType` loop at ~415 which passed). Matches the observed failure line exactly.
  Method order of failsafe runs is not fixed by the class, so it passes when resultSetLimit runs before readTimeout.
- Direction: quota of principal A leaks to principal B that runs the same text (B gets MORE restrictive than configured). The reverse (a plan cached by an unrestricted principal reused by a restricted one) is tested in phase 1 (P2-P5) and phase 2.

## Probe

`SecurityReloadRaceIT.java` (copied into server/src/test of an extracted 7a258492fe tree; never in the upstream repo), run by `job.sh LABEL REV` behind quiet_build (JDK 21 docker, cpuset 4,5,8-15, -m 7g). Untimed.
- phase 0: drop+recreate user U0 with alternating groups (free / limit5 / timeout1) 1500x while a thread bumps server-users.jsonl mtime every 3 ms so the watcher re-reads constantly; checks groups and quotas of the new principal.
- phase 1: sequential, per-scenario unique SQL text: strict-first->free, free-first->strict (limit and timeout), root-first.
- phase 2: 8 threads, same SQL text, 4 limit-5 users and 4 unrestricted users, 1500 queries each.
- ServerProfilingIT itself: default order, `MethodOrderer$MethodName` (readTimeout before resultSetLimit: expected to fail), `Random` seeds 1-3; failsafe XML kept in logs/ for the order.

## Results

See RESULTS section below (filled in when the job finished) and logs/r1.state, logs/r1-*.log.

## RESULTS (job r1, tree 7a258492fe, 2026-10-24 01:34-01:37, logs/r1.*)

Probe `SecurityReloadRaceIT` (3 tests, passed = it only records RESULT lines):
- phase 0 (stale groups after drop+recreate, users file re-read forced): iterations=1500 wrongGroups=0 wrongQuota=0. The log shows the #10460 compare-and-set refusing stale reads ("was read while the users in force changed"). => no stale-groups path.
- phase 1 (shared statement/plan across principals):
  - P0 strict readTimeout=1 first -> strict TimeoutException; then free AND root also TimeoutException (expected 10000 rows). LEAK to other principals incl. root.
  - P1 strict limit5 first -> free and root also get 5 rows (expected 10000). LEAK.
  - P2 free first -> limit5 user gets 5 (enforced). P5 same with WHERE: enforced.
  - P3 free first -> readTimeout=1 user gets 10000 rows, no timeout. BYPASS. P4 root first -> same (timeout1 user 10000 rows); limit5 user got 5 (enforced).
- phase 2 (8 threads, same text, 4 limit5 + 4 free, 1500 queries each): strict ok=6000 bypassed=0; free ok=6000 poisoned=0 (limit is re-set per call in query(), so no race in the limit; only the sticky timeout and the cached plan leak).

ServerProfilingIT on the same tree, test order from the failsafe XML (logs/r1-spi-*-TEST-*.xml):
- default order: PASS (readTimeout 1st, resultSetLimit 5th)
- MethodOrderer.MethodName: FAIL, resultSetLimit TimeoutException 1ms (readTimeout 10th, resultSetLimit 12th); 1 failure + 1 error (+ cascade not shown as 8 here)
- Random seed 1: PASS (readTimeout before resultSetLimit but passed); seed 2: PASS (resultSetLimit first); seed 3: FAIL TimeoutException 1ms (readTimeout 3rd, resultSetLimit 8th), 4 failures + 1 error.
=> readTimeout-before-resultSetLimit is necessary for the failure (never failed with resultSetLimit first) but not sufficient (default order and seed 1 passed): TimeoutStep only fires if the 1 ms is really exceeded, so a fast warm query slips through. The sticky 1 ms is on the shared statement; that the failing order depends on timing is why 1 of 2 runs failed. Not separately proven: I did not log whether the statement object was the same in the passing runs.
The `reloadWhileUsingDatabase` failure first seen in CI #10585 (reload fell behind, expected 9 but was 8) is a different, timing-only test issue (150 ms sleep vs the 100 ms reload tick on a loaded runner); not a security finding. Not reproduced here (0 of 6 runs).

## Classification

Stale groups after a reload: NOT reproduced, no code path (hypotheses a and b falsified; c is not the cause of the quota symptom).
The ServerProfilingIT failure is a real PRODUCT bug in the SQL statement/plan cache: B (non-access-control settings) with a security flavour: readTimeout bypass (less restriction, low) and cross-principal quota leak (more restriction, also for root). Access-control groups/permissions unaffected. => `advisory-draft.md` written (not sent). A test-isolation `issue-draft.md` is not written: the test is not at fault (it creates the exact scenario), though it will stay flaky until the product bug is fixed.
