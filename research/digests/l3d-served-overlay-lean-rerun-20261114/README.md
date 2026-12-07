# The lean overlay of the served ArcadeDB arm was overwritten (2026-11-14)

Found while rehearsing the l3d landing: the exporter refuses the dense table because `mp_arcsrv_b1..b3.json` at deep10m name the vendor driver, not the benchmark's own lean HTTP client ("REFUSING to print: 3 overlay file(s) were not measured through the benchmark's own HTTP client"). The question was whether the arm should simply be left out at one size (per-size arm lists) or run again.

## What happened (read from the pulled copies, by script: `gen_lean_note.py`)

Each overlay cell of a served ArcadeDB arm runs as two or three jobs (headline = vendor driver, the lean twin, and at the small tier the PostgreSQL-wire twin). All of them write `mp_arcsrv_b<rep>.json` in the same directory, so the LAST job to finish keeps the name (the comment in `export_web._refuse_other_client_overlays` assumes the lean twin runs last). In the four-arm pass the lean twin ran FIRST and the headline job after it, so the headline file replaced the lean one; at the small tier the PostgreSQL-wire twin ran last. The lean jobs did run and completed (their rows are in `mp_rows_*.jsonl`); only their pass lists, which the exporter reads, were overwritten.

| chain | size | rep | lean twin row (UTC) | headline row (UTC) | pgwire row (UTC) |
|---|---|---|---|---|---|
| fourarm-catchup-wt-jvm | small | 1 | - | - | 2026-11-12 07:32 |
| fourarm-catchup-wt-jvm | small | 2 | 2026-11-13 11:13 | 2026-11-13 11:17 | 2026-11-13 11:21 |
| fourarm-catchup-wt-jvm | small | 3 | 2026-11-13 14:54 | 2026-11-13 14:58 | 2026-11-13 15:02 |
| fourarm-catchup-wt-native | small | 1 | - | - | 2026-11-12 08:23 |
| fourarm-catchup-wt-native | small | 2 | 2026-11-13 13:19 | 2026-11-13 13:27 | 2026-11-13 13:36 |
| fourarm-catchup-wt-native | small | 3 | 2026-11-13 16:55 | 2026-11-13 17:04 | 2026-11-13 17:15 |
| fourarm-wt-jvm | deep10m | 1 | 2026-11-07 20:03 | 2026-11-07 21:10 | - |
| fourarm-wt-jvm | deep10m | 2 | 2026-11-09 21:29 | 2026-11-09 22:35 | - |
| fourarm-wt-jvm | deep10m | 3 | 2026-11-11 09:21 | 2026-11-11 10:23 | - |
| fourarm-wt-jvm | small | 1 | 2026-11-07 09:38 | 2026-11-07 09:42 | 2026-11-07 09:46 |
| fourarm-wt-native | deep10m | 1 | 2026-11-09 01:45 | 2026-11-09 03:21 | - |
| fourarm-wt-native | small | 1 | 2026-11-08 11:17 | 2026-11-08 11:26 | 2026-11-08 11:35 |

| chain | size | overlay file that survived | client it names | pass-0 time (UTC) |
|---|---|---|---|---|
| fourarm-wt-jvm | deep10m | mp_arcsrv_b1.json | vendor driver | 2026-11-07 22:13 |
| fourarm-wt-jvm | deep10m | mp_arcsrv_b2.json | vendor driver | 2026-11-09 23:33 |
| fourarm-wt-jvm | deep10m | mp_arcsrv_b3.json | vendor driver | 2026-11-11 11:26 |
| fourarm-wt-jvm | small | mp_arcsrv_b1.json | vendor driver | 2026-11-07 09:45 |
| fourarm-catchup-wt-jvm | small | mp_arcsrv_b1.json | pgwire (psycopg) | 2026-11-12 07:37 |
| fourarm-catchup-wt-jvm | small | mp_arcsrv_b2.json | pgwire (psycopg) | 2026-11-13 11:24 |
| fourarm-catchup-wt-jvm | small | mp_arcsrv_b3.json | pgwire (psycopg) | 2026-11-13 15:06 |
| fourarm-wt-native | small | mp_arcsrv_native_b1.json | vendor driver | 2026-11-08 11:34 |
| fourarm-catchup-wt-native | small | mp_arcsrv_native_b1.json | pgwire (psycopg) | 2026-11-12 08:31 |
| fourarm-catchup-wt-native | small | mp_arcsrv_native_b2.json | pgwire (psycopg) | 2026-11-13 13:44 |
| fourarm-catchup-wt-native | small | mp_arcsrv_native_b3.json | pgwire (psycopg) | 2026-11-13 17:23 |

Lean files that survived anywhere: 0.

## Decision

(a) A per-size arm list does not help: the arm fails the same rule at both sizes, so the files that exist are not valid by the rule every other arm is held to (the exporter sets the vendor-driver and wire rows aside everywhere else). Leaving the arm out at one size would hide that, and the lane cells of the arm (lean rows, three reps) are valid but are not what the dense table reads. (b) The lean twin has to be measured again, alone, in a directory of its own. It was our fault (a file-name collision in the harness), so by the owner's rule of 2026-11-14 it is rerun and the page says nothing about it.

## Proposal (nothing is queued or run)

Code first, in humemai/mmdbbench (one PR, tested): `runner.CLIENT_CHOICES` gets `lean` (`keep_clients` already filters on `http_client == clients`, and the lean twin's is `lean`), and the stage generator's `FOURARM_CLIENTS` switch gets a `lean)` case beside `pgwire)` (`CLIENTS_ARG="--clients lean"`, own rep-state file). Then, on the mini, in a NEW worktree of the four-arm harness commit with its own results directory (so no file name can collide with the live overlay), the existing l3d stages run twin-only, exactly as the PostgreSQL-wire catch-up ran:

```
FOURARM_CLIENTS=lean bash qV04.sh    # JVM chain, l3d small, pass 1   (qV12, qV20: passes 2 and 3)
FOURARM_CLIENTS=lean bash qV06.sh    # JVM chain, l3d deep10m, pass 1 (qV14, qV22: passes 2 and 3)
# native chain: the l3d small stages of its own chain; the native served deep10m cell has no clean rep (out of memory at CREATE INDEX), so there is nothing to rerun there
```

The stage ids are the ones `grep -l dense_multipass_driver ~/stages-2611c/fourarm/work/run/jvm/*.sh` lists on the mini (qV04, qV06, qV12, qV14, qV20, qV22); the native ids come from the same grep in `.../native/`. Time: the headline job of one deep10m rep took about an hour (table above, gap between the lean and headline rows), small reps take minutes; the lean-only rerun is that, three times for deep10m and three times per chain for small, with the usual temperature gate and the rep-1-first rule. Landing: `land_stage --overlay-merge lean:<pin>:<worktree results dir> --overlay-merge ...` (humemai/mmdbbench#61), where a lean file replaces a vendor-driver or wire file of the same name and the manifest says so.

## Until then

The landing prints the dense table without the served ArcadeDB arm: `--mp-arms` names the arms that have valid files and `--overlay-exclude arcsrv` leaves its files out of the merged directory (the exporter scans every file of the directory). The embedded arms, both wheels, and every comparator are unaffected.
