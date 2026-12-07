# rel-dry failures of 2026-11-07 (durability-wal, index-types-read, bulk-update-delete)

Written 2026-11-07 about 14:55 KST, read-only diagnosis (no run, no marker or queue edit).

## Verdict in one paragraph

All three lines failed for the SAME reason, and it is not in the studies. The dry runs themselves finished clean (each dry.log ends with `ALLDONE`, `dry_report.py` counts every run `CHECK ok`, `sha256sum -c SHA256SUMS` passes in each study). The failing step is the second half of each command, `python3 -I ../../tools/release_gated.py <study>`, whose `tools/check_timed_runners.sh` lint flagged a DIFFERENT, brand-new study: `repros/official-driver-protocol-20261107/env.sh` (mtime 2026-11-07 11:27, written after the first four tier-1 releases of the wave had already passed). The lint reads "pins cores 6,7 and no `night_lib.sh` / `laptop-timed.lock` in the same file". The log lines are not truncated by the 12:15 reboot: the markers were written at 11:45:30, 11:53:30 and 12:03:59, before it.

## Evidence (same for all three)

Queue lines: `MEASURE-QUEUE.txt` lines 769 (durability-wal), 770 (index-types-read), 772 (bulk-update-delete). Command shape: `cd <study> && ./dry.sh > dry.log 2>&1 && python3 -I ../../tools/release_gated.py <study>`; the `&&` means the dry ran first and rc=1 comes from release_gated.

`~/build-scratch/measure-queue.out`: line 1793 start durability-wal 11:35:35, 1794 end rc=1 11:45:30; 1795/1796 index-types-read 11:45:30 to 11:53:30 rc=1; 1799/1800 bulk-update-delete 11:54:01 to 12:03:59 rc=1.

Marker logs `~/build-scratch/measure-queue/rel-dry-<name>.log` (identical line 1 for all three):

    NOT RELEASED <study>: check_timed_runners.sh: FLAGGED  repros/official-driver-protocol-20261107/env.sh  (pins cores 6,7; no night_lib.sh / laptop-timed.lock; add the lock or a line with a reason to bench/timed_runners.allow)
    MISSING  timed runners: 1 script(s) pin cores 6,7 without the shared timed lock (248 pin, 71 allowlisted, 2 mini-only)

First real error is therefore line 1 of each marker log (release_gated.py `fail(...)` at the check_timed_runners step, tools/release_gated.py line "chk = subprocess.run"). Re-running the lint by hand now (read-only script) reproduces exactly this one FLAGGED file and nothing else.

What the dry runs show (per `python3 -I dry_report.py`, printed only, no `--write`):

| study | dry.log end | CHECK ok count | SHA256SUMS |
|---|---|---|---|
| durability-wal-ab-laptop-20261026 | `ALLDONE` line 480 (11:35:37 to 11:38:10) | 48 of 48 | OK |
| index-types-read-ab-laptop-20261026 | `ALLDONE` (11:45:32 to 11:47:04) | 28 of 28 | OK |
| bulk-update-delete-ab-laptop-20261026 | `ALLDONE` (11:54:02 to 11:57:14) | 68 of 68 | OK |

The "VERDICT: too few clean pairs (need >= 7)" lines in dry.log are the intended WEAK of a one-round dry run, not an error. The three READMEs hold no `@@DRY@@` marker, so release_gated would call dry_report.py without `--write` (no README edit), then remove the skip marker `repros/laptop-night-queue-20261022/skip/<study>@ab`. All three skip markers are still present.

## Root cause

Harness lint false positive, caused by a new unrun study (official-driver-protocol-20261107, DECISIONS #258/#259, OPEN-ITEMS 127) that was created while the wave was being queued. Its `env.sh` sets `CPUS=${CPUS:-6,7}` (matches the PIN regex) and does not itself mention the lock. The lock IS taken, one file over: `run_ab.sh` line 9 sources `../laptop-night-queue-20261022/night_lib.sh`, and line 37 calls `night_take` per round. So the study is correct; the lint only looks per file. `check_timed_runners.sh` documents the remedy: "add the lock or a line with a reason to bench/timed_runners.allow" (path glob, TAB, reason).

Not a stale pin, missing wheel or image, edited pinned file (the three studies' SHA256SUMS verify), engine finding or timeout.

## Does the same cause affect the other wave studies?

- The earlier rel-dry lines passed because they ran before `env.sh` existed or before 11:27: wrapper-vs-dsl-load (Nov 6 09:17), reopen-first-query (09:40), cypher-vs-sql (09:45), concurrency-oltp (Nov 7 01:45) all RELEASED. result-transport (02:05), vector-wheels (04:08) and jvm-flags have no release_gated step or a different release path; their `.done` markers are fine.
- Affected: only these three. Queue lines still using release_gated and not yet run: none (grep of the queue shows only these three open).
- Other users of the lint that will hit the same FLAGGED line when next run: `tools/startup_check.sh` and the `release.sh` scripts of the 2026-11-03/04 studies (jvm-crossings-concurrency, jvm-create-vertices-jarray, find-nearest-native, jvm-gb-shapes, jvm-reader-crossings, jvm-async-proxy). The allowlist line below fixes all of them.

## Minimal fix

File: `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/timed_runners.allow` (not a pinned study file, so NO SHA256SUMS refresh and no make_sums.sh run; it is tracked in the .notes repo, commit with explicit path). Append one line, fields separated by a real TAB:

    repros/official-driver-protocol-20261107/env.sh<TAB>sourced only by this study's scripts; run_ab.sh sources night_lib.sh and takes night_take per round (line 9 and 37); fetch.sh, make_inputs.sh and server.sh take no timed pair themselves (checked 2026-11-07)

Do not instead edit `env.sh`: it is listed in that study's SHA256SUMS (line 7), so an edit would need `repros/official-driver-protocol-20261107/make_sums.sh`, and the study is mid-flight.

One caveat to verify before the line goes in: `env.sh` also documents that "the client and the server container both on the timed pair 6,7 while a unit-round holds the lock", and `server.sh` could be started by hand outside a round. The lint cannot see that; the allow reason should stay as worded (children of run_ab.sh), as for the other allow lines.

## Re-arm

Cheapest (recommended): after the allowlist line is saved, run the light gate by hand per study, no benchmark, no new dry run (dry.log already ended, files unchanged since 2026-11-06 except outputs). Each call takes seconds and removes the skip marker on success:

    cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench && for s in durability-wal index-types-read bulk-update-delete; do python3 -I tools/release_gated.py $s-ab-laptop-20261026 || break; done

(Run it in a bash script file or with `bash -c`, since the shell is zsh; read the output before anything else.) The `.fail` markers can stay as history; they hold rc and time only.

Queue way (also correct, costs three redundant dry runs of 3 + 2 + 3 minutes timed, about 28 minutes of cores 14,15 including prep): delete `~/build-scratch/measure-queue/rel-dry-durability-wal.fail`, `rel-dry-index-types-read.fail`, `rel-dry-bulk-update-delete.fail` (and optionally the old `.log`); the runner re-reads the file each pass and runs them in file order. Use this only if a fresh dry.log on today's tree is wanted. Note that a rerun also rewrites `dry/` and `dry.log` of the study (harmless).

## Needed for the 2026-11-10 freeze?

None of the three is needed for the freeze. They are tier 3 of the re-pin wave (OPEN-ITEMS 41, 44, 47: docs recommendation studies, "held ... RE-PIN, tier 3"). DECISIONS #246 point 1 says durability-wal reports costs only and changes no default (maintainers decide); index-types-read and bulk-update-delete are docs best-practice reads (index choice, UPDATE/DELETE shape), not a #238 SHIP/GRAY default decision (#238 names TA-2, TA-7, TA-8 and the PR A/Bs #214, #218, #221, #223, #224, #194 as the freeze verdicts). What does need the fix soon, independent of the freeze: the allowlist line unblocks the lint for the official-driver-protocol study itself and the other release.sh gates, so make that edit now; the three skip-marker releases can wait until the timed lane has room (they only make the studies eligible for the night queue, which already holds 7+ days of work, OPEN-ITEMS 23).
