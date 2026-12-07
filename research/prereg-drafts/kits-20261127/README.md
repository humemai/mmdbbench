# Study kits for the free window of the benchmark host, 2026-11-28 to 12-01 (updated 2026-11-27, nothing queued, nothing run on the host)

Private notes. Hours are estimates unless marked measured. Times are KST. Kit folders are `bench/repros/<study>/`, copied to `~/humem-drill/repros/<study>/` on the host.

## 1. State of each kit

| Kit | State | Missing |
| --- | --- | --- |
| tiervec#121 `main100k-r2` (`jvh121-20261125`) | ready to queue | the pre-flight check on the host (section 4) |
| tiervec#16 (`ins16-20261127`) | **ready to queue** (claims 1 and 3). Harness merged (tiervec#145, `96f56d9`, CI on `main` all green), kit sums `aacb5fb4...`, dry runs of every label and fault passed, rules posted: tiervec#16 comment 7211257104 | the copy to the host (section 2) and the pre-flight (section 4) |
| tiervec#4 (`mergepol4-20261127`) | **ready to queue** (claims 2 and 5). Harness merged (tiervec#148, `6088804`, tree equal to the checked head `9a5bf74`, rebased after the hang fix tiervec#146), kit sums `91a52113...`, dry runs of every label and fault passed with the final files (and the two rerun labels in one output root), the kit parser read the paced smoke output of CI for that head (only the settings differ), rules posted: tiervec#4 comment 7213369181 (the posted text equals `PREREG-comment-4.md`) | the copy to the host (section 2) and the pre-flight (section 4) |
| mmdbbench#164 L5, L6 (gate of #195) | built (`~/build-scratch/pilot164-cells-20261127/`), not in this window | the owner's word on timing (section 6) |
| mmdbbench#195 smaller pass | registration drafted (`PREREG-195-draft.md`) | harness lane lock, containers, schedule and analysis code. Not posted |
| tiervec#72 | not built | native image build of the harness, 1M sets, solo lane (about 15 h); milestone 0.3.0 |

## 2. Build before queuing (host idle, after the comparator block; nothing of this was done)

All of it is copying and checking. From the laptop, with the comparator claims judged:

    cd ~/repos/humemai/mmdbbench/.notes/bench/repros
    rsync -a ins16-20261127 mergepol4-20261127 mini:humem-drill/repros/
    rsync -a ~/build-scratch/kits28-data/sift128-l2 mini:build-scratch/mergepol4-data/

(`ssh mini mkdir -p build-scratch/mergepol4-data` first.) The sift copy is 512 MB. The dbpedia set (`real1m`) and the JDK are on the host from tiervec#121 (`~/build-scratch/study-106-20261123`, must not have been removed). Compiling happens inside each run, untimed.

## 3. Claims, in order (Tower, host mini)

| # | When (KST) | study | out | lane | cell_class | memory_gb | issue | Hours |
| ---: | --- | --- | --- | --- | --- | ---: | --- | ---: |
| 1 | 11-28 12:00 | `ins16-20261127` | `smoke` | compare1 | bw_heavy | 10 | humemai/tiervec#16 | 0.6 |
| 2 | after 1 | `mergepol4-20261127` | `smoke` | solo | (none) | 12 | humemai/tiervec#4 | 0.6 |
| 3 | after 2, about 13:15 | `ins16-20261127` | `main100k` | compare1 | bw_heavy | 10 | humemai/tiervec#16 | 8.5 (cap 13.5) |
| 4 | only if 3 ended before 23:00 | `jvh121-20261125` | `main100k-r2` | compare1 | bw_heavy | 10 | humemai/tiervec#121 | 6.2 (measured) |
| 5 | 11-29 06:00, after the canary | `mergepol4-20261127` | `main` | solo | (none) | 12 | humemai/tiervec#4 | 17.5 (22 with rounds 6 to 8) |
| 6 | only after INVALID or WEAK, or claim 4 if it did not fit | spare slot 11-30 | `main100k-r2` (either study) or `main-sift-r2` / `main-dbpedia-r2` | as above | as above | | | `main-sift-r2` 4.5 (6), `main-dbpedia-r2` 13 (16); about 42 h spare |

Hours of claim 5 by parts (estimates; only the 100k build time is measured, 80 s with 2 threads in #121, taken as 40 s with 4): a stream run about 7 min on sift128 and 20 min on dbpedia768, `ref` 3 and 4 min; a round of 8 arms on both datasets about 3.3 h; 5 rounds 16.3 h plus start-gate waits; a further round of the 4 gating arms on both datasets about 1.5 h.

Queue one claim at a time, and only when the one before ended: a claim that is waiting would start by itself and could run into 11-29 05:30. Claim 3 at its cap ends by 02:45; claim 4 queued by 23:00 ends by 05:15.

Notes for the claims: nothing on any other compare lane or bulk while 1, 3, or 4 runs (registered). Claim 5 is the only job on the host while it runs (solo).

After the smokes: read `smoke/analysis.txt` of both. Claim 3 needs `failed runs: none` of claim 1. Claim 5 needs `failed runs: none` of claim 2 **and** `clean True` on every smoke line; if a smoke run is unclean under the throttle rule, the registration says an amendment goes on tiervec#4 before the first timed run.

Timeline (central estimate): 11-28 12:00 smokes (1.2 h); 13:15 to 21:45 #16; 22:00 to 04:15 #121 r2; 11-29 05:30 to 05:40 canary, free; 06:00 to 23:30 #4 (04:00 on 11-30 with rounds 6 to 8); then to 12-01 18:00 spare (about 42 h, 38 h in the long case); 12-02 04:30 restore drill (humem-ops#17), then release day; 12-03 the 26.12.1 small pass (#114). Nothing queued after 12-01 18:00.

If claim 5 cannot start by 11-29 18:00, ask the owner before starting it later (by that start, claim 5 and a rerun of both datasets, 22 h each at the cap, still end before 12-01 18:00).

## 4. Pre-flight on the host (only when nothing timed runs; read only)

For tiervec#121:

    ssh mini 'cd ~/humem-drill/repros/jvh121-20261125 && sha256sum SHA256SUMS && sha256sum --quiet -c SHA256SUMS && (cd ~/build-scratch/study-106-20261123/data && sha256sum --quiet -c ~/humem-drill/repros/jvh121-20261125/data.sha256) && grep -F 25.0.5+8-LTS ~/build-scratch/study-106-20261123/jdk25/release && test ! -e main100k-r2 && echo PREFLIGHT-OK'

For tiervec#16 (the printed hash of `SHA256SUMS` must be the one in the posted comment):

    ssh mini 'cd ~/humem-drill/repros/ins16-20261127 && sha256sum SHA256SUMS && sha256sum --quiet -c SHA256SUMS && (cd ~/build-scratch/study-106-20261123/data && sha256sum --quiet -c ~/humem-drill/repros/ins16-20261127/data.sha256) && grep -F 25.0.5+8-LTS ~/build-scratch/study-106-20261123/jdk25/release && test ! -e main100k && echo PREFLIGHT-OK'

For tiervec#4 (the same hash check):

    ssh mini 'cd ~/humem-drill/repros/mergepol4-20261127 && sha256sum SHA256SUMS && sha256sum --quiet -c SHA256SUMS && (cd ~/build-scratch/study-106-20261123/data && sha256sum --quiet -c ~/humem-drill/repros/mergepol4-20261127/data-dbpedia.sha256) && (cd ~/build-scratch/mergepol4-data && sha256sum --quiet -c ~/humem-drill/repros/mergepol4-20261127/data-sift.sha256) && grep -F 25.0.5+8-LTS ~/build-scratch/study-106-20261123/jdk25/release && test ! -e main && echo PREFLIGHT-OK'

The note for claim 4 and its rules: `declared rerun of the 100k cell with the identical kit and no other lane job beside it`; final; report both runs. `main1m-r2` is allowed only unchanged, and 18 of 56 runs of `main1m` throttled.

## 5. Validity rules (all written before any run, in each kit's `PREREG.md` and on the issue)

| Study | Unclean run (not read) | INVALID | WEAK |
| --- | --- | --- | --- |
| #16 | core throttle time of cores 0 and 2, summed, above 1% of wall time, or unreadable | A/A median: p50 outside [0.95, 1.05], merge seconds outside [0.90, 1.10], peak heap outside [0.95, 1.05]; rows differ | fewer than 5 clean pairs in any cell at round 8 |
| #4 | core throttle time of any lane core, or package throttle time, above 1% of wall time, or unreadable | per dataset: A/A p50 at matched recall outside [0.95, 1.05]; rows differ | per dataset: fewer than 5 clean pairs of r10/def, r10/ref, or defaa/def at round 8 |
| #121 | as registered (a throttled run is unclean) | as registered | 10 clean pairs by round 15, else WEAK |

Both new studies: a harness check failure, wrong cores, flags, or options stops the job (exit 4). Start gate 70 C, at most 600 s. Analysis is written to `<out>/analysis.txt` by the kit's `report.py`.

## 6. Open, for the owner's side

Gate 2 of tiervec#4 has less room than the bound comment assumed. Counting only the rows that the merge rule builds (`mergepol_amp.py`, output `mergepol_amp.out.txt`; the model gives the merges and the whole amplification of the CI smoke exactly), the candidate's window at 80,000 inserts is 10.7 to 13.3 per insert at merge speeds that keep up, with 4 or 5 merges into the largest segment (5 are needed for a window); it passes 13 only above 6,300 rows/s on dbpedia768 and 19,300 on sift128, and there is no window at 1,300 to 1,600 and 5,000 to 6,700 rows/s. The rules were posted as decided; a change of the bound or the stream needs an amendment on tiervec#4 before claim 5.

L5 and L6 of #164 are not in this window: the registration puts them after the 26.12.1 small pass, and `odds_l5l6.out.txt` says the 3 percent stability rule leaves them UNDECIDED in almost every draw (0.4% and 0.1%), so about 20 h would buy no verdict. Running them here needs the owner's word; the draft amendment is `PILOT164-AMENDMENT-1-draft.md` (claims there).

## 7. Files here

`tools/` (kit helpers of 11-27: archive, sums, stand-in dry run, comment generator; run the Python one with `uv run --no-project --python 3.12 python -I -B`), `spread195.py` with `spread195.out.txt` and `STATUS-mini-20261123.txt` (bound of #195), `odds_l5l6.py` with `odds_l5l6.out.txt`, `mergepol_amp.py` with `mergepol_amp.out.txt` (section 6), the drafts of #195 and the pilot amendment. `PREREG-16-draft.md` is superseded by `../repros/ins16-20261127/PREREG.md`.
