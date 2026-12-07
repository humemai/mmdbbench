# Mini health scan (read-only), 2026-11-10 ~08:53-09:00 UTC (mini clock: `Tue Nov 10 08:53:39 AM UTC 2026` at start)

Nothing was changed on the mini. About 25 ssh calls, one per tool call, only the allowed read-only commands (one deviation of form: `du -s -h <dir>` instead of `du -sh --max-depth=0`, which GNU du rejects; plus `ps | awk` filter on elapsed time, `grep`/`awk` on STATUS.txt). Not read, by rule: any secret/config file, `~/.cache/hygiene/LOG` (outside the allow-list), SMART (needs sudo, not attempted).

WARN/FAIL rows first, then OK rows. FAIL count: 0.

## WARN

| area | check | result | evidence | suggested fix (NOT applied) |
|---|---|---|---|---|
| host | reboot pending, kernel behind | WARN | `reboot-required=yes`; `uname -r` -> `7.0.0-31-generic`; `/boot` has `vmlinuz-7.0.0-42-generic`; `linux-image-generic/resolute-updates 7.0.0-43.43 amd64 [upgradable from: 7.0.0-42.42]`; `up 61 days, 21:23` | Reboot only in a planned gap between paper-chain stages (never mid-chain; the running kernel is 11 point-releases old). Re-pin/relaunch checklist applies after reboot (no-turbo-guard is a root service, check `no_turbo=1` after boot). |
| backups | new `backup-mini-ssd` has no failure alert | WARN | `backup-mini-ssd.service` has `[Unit] Description=... After=local-fs.target` and no `OnFailure=` line, whereas `backup-repos.service` has `OnFailure=backup-alert-failed.service`; `~/.local/state/backup-mini-ssd:` is empty (no `last_success` yet) | Add `OnFailure=backup-alert-failed.service` (as backup-repos does) and make sure `backup-stale-check` also watches the new `last_success` stamp, before the first live run. |
| backups | first live run of `backup-mini-ssd` overlaps the chain | WARN | `Tue 2026-11-10 18:30:21 UTC 9h - backup-mini-ssd.timer`; unit: `Nice=19`, `IOSchedulingClass=idle`, `CPUAffinity=12-19`, `MemoryHigh=2G`; dry run: `synced 25 path(s), failures: 0` / `DRY RUN: no snapshot, no stamp` | The unit is already low-priority (E cores, idle I/O). Watch the first live run's TEMP GATE waits and row timing in STATUS.txt around 18:30-19:00 UTC; the dry run moved almost no data, the live copy of ab-2610/engine paths may read GBs from the SSD. |
| backups | `backup_repos.log` is huge and unrotated | WARN | `-rw-rw-r-- 1 tk tk 101857130 2026-11-10 00:03 backup_repos.log` | Rotate or cap it (logrotate user unit, or truncate the rsync file listing with `--info=stats2` only). It grows every daily run. |
| leftovers | 4 `btop` processes polling beside a timed job | WARN | `961522 1820233 ... btop`, `1214732 3980051 ... btop`, `1864375 1734868 ... btop`, and `913543 7746 8560 1.0 btop` in `ps` top-25 (about 1 percent CPU each); idle shells `-zsh` on pts/0,1,2,3,4,5,7,8,16 (`uptime`: `15 users`) | `kill` the btop pids (your call; "no extra work beside a timed job"), close the stale ptys. Not done by me. |
| leftovers | long-lived processes not on the exclusion list | WARN | `2349887 1477349 295464 tk ~/.hermes/hermes-agent/venv/bin/python -m hermes_cli.main gateway run` (17 days, `.hermes` = `9.2G`); `647616 1562038 13368 tk python3 -u ~/ab-2610/tools/mini_noise.py --out ~/ab-2610/scratch/mini_noise.jsonl` (18 days, file `90055020 bytes`, mtime still advancing) | Confirm the Hermes gateway is wanted on the benchmark host; confirm `mini_noise.py` is the intended noise monitor (its output file grows ~90 MB over 18 days, harmless but unbounded). |
| systemd | failed system unit | WARN | `● systemd-networkd-wait-online.service loaded failed failed Wait for Network to be Online`; `NetworkManager` and `wpa_supplicant` also in the process list | Benign if NetworkManager owns networking. If so, disable wait-online (needs sudo; not mine). |
| host | thermal | WARN | `x86_pkg_temp 69000`, `acpitz 27800`; STATUS: `TEMP GATE: package 89.0 C is above 70 C, waiting` (08:43:58) then `start 70.0 C, waited 120 s, gate_ok=true`; wear log: `busy(130): 83 C 2500 MHz throttle 2217.23/min (10.4% of busy time) ... nvme 63.9 C (max 79.8 C)` | The gate works (0 `gate_ok=false`, `cap-hit=0`, wear alerts `{}`), but the package sits at the 70 C limit and nvme peaked near 80 C. No action unless the wear tracker flags it. |
| tower | no verified dump exists yet | WARN | `ls ~/tower/dumps` -> `total 8` (empty); `Tue 2026-11-11 03:30:33 UTC 18h - controlplane-dump.timer`; `controlplane-dump.service` is `ExecStart=/usr/bin/systemctl --user kill --signal=SIGUSR1 ...` (success = signal delivered, not dump verified) | The tower DB (`7.1M ~/tower/data`) has no dump for the next ~18 h. Optionally trigger one dump after the deploy settles; also check tomorrow that a file appears (the unit's `Result=success` proves nothing about the dump). Note: `~/repos/tae898/control-plane` mtime was `08:55` (being re-synced right now, no `.git`, has `REVISION`) and the tower service started `08:33:39`, so a deploy is in progress or just finished. |
| leftovers | hygiene may not be cleaning | WARN | `hygiene: ... Result=success ... ExecMainExitTimestamp=Mon 2026-11-09 03:00:04 UTC` (timer fires 01:00 UTC; unit waits up to a 2 h gap, so exit at 03:00:04 suggests no gap was found); `docker system df`: `Images 44 2 37.42GB 30GB (80%)`, `Build Cache 249 5 25.9GB 16.55GB`; `13G uv` in `~/.cache` | Read `~/.cache/hygiene/LOG` (766 bytes) to confirm it skipped. Disk is not at risk (12 percent used), so this is housekeeping only; run `hygiene.py auto` in the next real gap. |
| git | dirty trees under ~/repos | WARN | `humemai/cypherglot/ dirty=11 last=2026-07-03 branch=feature/eab-experiments 0/0`; `tae898/scipy-bench-repo/ dirty=7 last=2026-07-11 branch=arcadedb-2026 0/26` | Neither is in the chain's path (the chain uses `~/fourarm-wt/{jvm,native}` worktrees and `~/repos/humemai/arcadedb-embedded-python`, which is clean), so no queue abort expected. Stash or commit them anyway if a stage ever touches them. `scipy-bench-repo` is `0/26` behind its upstream as of its last fetch. |
| paper chain | failed cells earlier (history) | WARN | STATUS.txt: `qN06: l3d/deep10m/arcadedb_dense_server/search rep 1 failed, not repeating it` (2026-11-09T01:45:19) and `2 of 2 cell-runs FAILED: l3d_arcadedb_dense_server_search_clientlean_deep10m_r1: ... CREATE INDEX ON Article (embedding) LSM_VECTOR`; `OVERLAY rep 1 failed` (2026-11-09T05:05:29) | FYI only, already past (last keyword hit at STATUS line 96424 of 98858; none in the last 200 lines). Make sure the deep10m dense_server search row is tracked as a failed/censored cell. |
| apt | 85 pending upgrades incl. docker | WARN | `upgradable=85`; `docker-ce/resolute 5:29.9.3-1~ubuntu.26.04~resolute amd64 [upgradable from: 5:29.7.2-1~ubuntu.26.04~resolute]`; `containerd.io ... 2.4.2-3 [upgradable from: 2.3.3-1]` | Hold docker/containerd upgrades until the paper campaign ends (engine/engine-pair pins). Kernel/security ones go with the planned reboot. |

## OK

| area | check | result | evidence | suggested fix |
|---|---|---|---|---|
| host | load | OK | `load average: 1.07, 1.85, 3.92` | none |
| host | memory available | OK | `Mem: 61Gi 5.5Gi 27Gi 12Mi 29Gi 55Gi` (last column = available) | none |
| host | swap | OK | `Swap: 8.0Gi 0B 8.0Gi` | none |
| host | disk / | OK | `/dev/mapper/ubuntu--vg-ubuntu--lv 1.8T 194G 1.6T 12% /` | none |
| host | disk 8 TB | OK | `/dev/sda1 7.3T 1.8T 5.1T 26% /mnt/hdd8tb` | none |
| host | inodes | OK | `/dev/mapper/ubuntu--vg-ubuntu--lv 121896960 1147960 120749000 1% /`; `/dev/sda1 244191232 1984169 242207063 1% /mnt/hdd8tb` | none |
| host | no-turbo | OK | `no_turbo=1`; `no-turbo-guard` root process present (`3103042 ... /bin/sh /usr/local/sbin/no-turbo-guard`) | none |
| host | governor cores 0-11 | OK | `cpu0=powersave ... cpu11=powersave` (intel_pstate `active`, cap `max_khz=2500000` on P cores) | none |
| host | NTP and timezone | OK | `NTPSynchronized=yes`, `Timezone=Etc/UTC` | none |
| host | `last -x reboot` | n/a | `zsh:1: command not found: last` (not installed); boot age comes from `uptime`: `up 61 days, 21:23` | none |
| host | mount rw | OK | `/mnt/hdd8tb /dev/sda1 ext4 rw,relatime` | none |
| host | SMART | n/a | needs sudo; not attempted | read it yourself with sudo if wanted |
| systemd | user failed units | OK | `systemctl --user --failed --no-legend` printed nothing | none |
| systemd | user journal errors, 24 h | OK | `-- No entries --` | none |
| systemd | timer backup-repos | OK | `ActiveState=inactive SubState=dead Result=success NRestarts=0 ExecMainExitTimestamp=Tue 2026-11-10 08:00:00 UTC`; timer is "first successful run of a UTC day does the work" (runs 4-hourly, only 00:03 writes) | none |
| backups | `last_success` age | OK | `~/.local/state/backup-repos/last_success` -> `age_h=8` (stamp `1794269025`, file mtime `2026-11-10 00:03:45`); the other timers keep no `last_success` stamp (only that file exists under `~/.local/state`) | none |
| systemd | backup-stale-check | OK | `Result=success ... ExecMainExitTimestamp=Mon 2026-11-09 12:30:00 UTC`; next `12:30` today | none |
| systemd | backup-weekly-summary | OK | `Result=success ... Mon 2026-11-09 00:30:31 UTC`; mail `MAIL SENT ... [mini] hardware wear weekly (all good)` | none |
| systemd | backup-mini-ssd | OK (no run yet) | `Result=success` default, no exit stamp; `~/logs/backup_mini_ssd.log` tail: `synced 25 path(s), failures: 0` and `DRY RUN: no snapshot, no stamp` | see WARN rows above |
| systemd | mini-wear-sample | OK | `Result=success ... ExecMainExitTimestamp=Tue 2026-11-10 08:50:00 UTC`, next `08:55:00` | none |
| systemd | mini-wear-daily | OK | `Result=success ... Tue 2026-11-10 00:10:00 UTC`; log `wear check 2026-11-09: pooled 7d median 10 s over 392 waits = 0.04x baseline 230 s` | none |
| systemd | mini-wear-weekly | OK | `Result=success ... Mon 2026-11-09 00:40:01 UTC` | none |
| systemd | hygiene | OK (Result only) | `Result=success ... Mon 2026-11-09 03:00:04 UTC`; next `Mon 2026-11-16 01:00:00 UTC` | see WARN row |
| systemd | controlplane-dump | OK (no run yet) | `Result=success`, no exit stamp; next `Wed 2026-11-11 03:30:33 UTC` (timer file mtime `2026-11-10 08:33`) | see WARN row |
| systemd | launchpadlib-cache-clean | OK | `Result=success`; last trigger `Mon 2026-11-09 12:11:29 UTC`, next `Tue 2026-11-10 12:11:29 UTC` | none |
| tower | service state | OK | `ActiveState=active SubState=running NRestarts=0 Result=success MemoryCurrent=128651264 MemoryPeak=144236544 ActiveEnterTimestamp=Tue 2026-11-10 08:33:39 UTC` | none |
| tower | health endpoint | OK | `health=200` (curl `http://127.0.0.1:8765/health`) | none |
| tower | snapshot freshness | OK | ages in seconds: `github-issues-github.json age_s=111`, `host-queue-laptop.json age_s=51`, `host-queue-mini.json age_s=113`, `inbox-upstream-watch.json age_s=51` | none |
| tower | data size | OK | `7.1M ~/tower/data` | none |
| tower | other user services | OK | `ollama: active`, `google-mcp-web: active`, `cloudflared-google-mcp: active`, `backup-alert-failed: inactive` | none |
| paper chain | current stage | OK | STATUS tail: `[2026-11-10T08:45:58+00:00] qN12: l1tpc/tpch10/arcadedb_server/oltp TEMP GATE: start 70.0 C, waited 120 s, gate_ok=true (limit 70 C, cap 900 s)`; docker: `srv-l1tpc_arcadedb_server_oltp_clientlean_tpch10_r2 Up 9 minutes` + `cli-... Up 9 minutes`; previous cell `[1/1] l1tpc_arcadedb_embedded_olap_tpch10_r2 5959.2s (0-11) -> ok` | none |
| paper chain | runner processes | OK | `1050209 511 39588 0.6 python3 runner.py --lanes l1tpc --scale tpch10 --backends arcadedb_server --workloads oltp --tier paper --workers 1 --timeout 7200 --only-reps 2 --reps 3 ...`; `bash fourarm/run.sh --passes 1-3` (pid 1209726, 2.1 days); `bash catchup/catchup_after13.sh` (pid 2205156, 1.7 days) | none |
| paper chain | ABORT/STOPPED/Traceback/OOM/Killed, last 200 lines | OK | `tail -n 200 ~/STATUS.txt \| grep -n -i -E "ABORT\|STOPPED\|Traceback\|OOM\|Killed"` printed nothing (STATUS.txt: `98858` lines, mtime `08:45`, `7486644` bytes) | none |
| paper chain | TEMP GATE health | OK | `grep -c "gate_ok=false" ~/STATUS.txt` -> `0` | none |
| paper chain | rep-state row counts (wc -l) | OK | `85 ~/rep-state-2026-11-a3a5d1245-jvm.tsv`, `69 ~/rep-state-2026-11-a3a5d1245-native.tsv`, `520 ~/rep-state-2026-11-e85469273.tsv` (native last rows: `l1tpc/tpch10/arcadedb_embedded/olap 2 ok`) | none |
| leftovers | docker | OK | `docker ps -a`: only the 2 chain containers, both `Up 9 minutes`; no exited containers; `Containers 2 2 380.9kB 0B (0%)` | none |
| leftovers | home layout and sizes | OK | `entries=68` (`ls -la ~ \| wc -l`); `du -s -h`: `.cache` 18G, `.hermes` 9.2G, `.vscode-server` 3.3G, `.local` 3.3G, `nai-venv` 1.2G, `.npm` 745M, `engine-builds` 688M, `fourarm-wt` 531M, `google-mcp` 175M, `logs` 98M, `tower` 6.3M; heavy: `repos` 37G, `ab-2610` 13G, `bench-data` 46G; `.cache` split: `uv` 13G, `huggingface` 1.9G | Housekeeping only: `uv cache` 13G and `.hermes/hermes-agent` 8.6G are the biggest reclaimable. |
| git | arcadedb-embedded-python (chain repo) | OK | `humemai/arcadedb-embedded-python/ dirty=0 last=2026-11-06 branch=main 0/0`; worktrees `~/fourarm-wt/jvm eb7c767d97 (detached HEAD)`, `~/fourarm-wt/native eb7c767d97 (detached HEAD)` (worktree status not checked: outside ~/repos) | The mini repo is dated 11-06; I did not fetch, so I cannot say if the laptop is ahead. |
| git | other dirs under ~/repos | OK | `control-plane`, `humemai-research`, `room-env`, `roomkg-baselines` have no `.git` (rsync copies, `.git=no`); `stateloop`, `others` are empty | none |
| backups | snapshots present | OK | `ls .../snapshots/repos`: `2026-11-05 ... 2026-11-10` (9 dirs, started 2026-11-02); `.../snapshots/claude`: `2026-11-08 2026-11-09 2026-11-10` | none |
| backups | last repos backup | OK | log tail: `Snapshot /mnt/hdd8tb/backups/laptop/snapshots/repos/2026-11-10 written.` / `SUCCESS: Backup completed successfully at Tue Nov 10 12:03:45 AM UTC 2026.` | none |
| backups | backups tree size | OK | `207G /mnt/hdd8tb/backups`; `5.1T` free on the disk | none |
| apt | unattended-upgrades | OK | `systemctl is-enabled unattended-upgrades` -> `enabled`, `is-active` -> `active` | none |
| leftovers | zombies | OK | `ps -eo stat \| grep -c "^Z"` -> `0` | none |
| leftovers | processes over 6 h not in the allowed set | see WARN | the filtered list is the btop, shells, hermes and mini_noise rows above; rest are chain (`fourarm/run.sh`, `catchup_after13.sh`, `no-turbo-guard`), tower, ollama (`2251 ... ollama serve`), google-mcp (`1930348`), cloudflared (`2664945`) | see WARN rows |

## Top 10 (most useful first)

1. Reboot is pending: `reboot-required=yes`, running `7.0.0-31-generic` with `7.0.0-42` installed and `7.0.0-43` available; plan it for a gap between chain stages.
2. `backup-mini-ssd.service` has no `OnFailure=` (backup-repos has one), and has no `last_success` stamp to be checked by `backup-stale-check`; fix before the first live run at 18:30 UTC.
3. That first live `backup-mini-ssd` run (18:30:21 UTC) falls inside the chain; the unit is already Nice 19 / idle I/O / E cores / `MemoryHigh=2G`; watch the TEMP GATE and row timing in that window.
4. `~/logs/backup_repos.log` is `101857130` bytes and unrotated; rotate or cut the rsync file listing.
5. Four `btop` processes and about 9 stale zsh ptys sit on a host where "no extra work beside a timed job" holds; close them.
6. Confirm the Hermes gateway (17 days, 295 MB, `.hermes` 9.2G) and `mini_noise.py` (18 days, 90 MB jsonl) are intended on the benchmark host.
7. No tower dump exists yet (`~/tower/dumps` empty); the first nightly is `Wed 2026-11-11 03:30:33 UTC`, and a unit success there only means SIGUSR1 was sent, so check that a file appears. A tower deploy looks to be in progress (`control-plane` dir mtime `08:55`, tower started `08:33:39`).
8. Thermal: package `89.0 C` at the 08:43 gate, `69 C` now, nvme max `79.8 C` yesterday; the gate and the wear tracker cope (0 `gate_ok=false`, alerts `{}`), keep watching.
9. Housekeeping: hygiene probably skipped for lack of a gap (exit `03:00:04` after a 2 h window; read `~/.cache/hygiene/LOG` to confirm); docker has `30GB (80%)` reclaimable images and `16.55GB` build cache; `~/.cache/uv` is 13G. Not urgent (disk 12 percent used).
10. Minor: failed system unit `systemd-networkd-wait-online.service`; 85 pending apt upgrades (docker-ce `29.7.2` -> `29.9.3`, hold until the campaign ends); dirty trees in `cypherglot` (11) and `scipy-bench-repo` (7, `0/26` behind) outside the chain path; yesterday's deep10m dense_server search failure is history, not current.
