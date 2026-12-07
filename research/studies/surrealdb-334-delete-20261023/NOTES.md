# What the full l2 cell does before the delete, and the bisect plan

Source: worktree $BUILD_SCRATCH/wt-lane-334 (origin/main e49424326e), `benchmarks/experiments/{runner.py,l2_graph.py,surreal_common.py,graph_common.py}`.
Lane study: `lane.sh` (`runner.py --lanes l2 --backends surrealdb_graph_server --scale micro --reps 1 --mem 4g`), results `lane-results.txt`: 3.3.4 left one person and its edge in 6 of 12 runs, 3.2.4 in 0 of 12.

## OLAP cell and OLTP cell do NOT share a server
`runner.run_cell` starts a fresh server container (`srv-<run_id>`) and a fresh client container (`cli-<run_id>`) for every cell and removes them at the end. The OLAP cell ran first in the same invocation, but in other containers. It can only matter through host state (page cache, thermal, docker network), not through server state. So `--olap-first` is not a server-side piece and is not implemented; the lane's OLAP cell is not part of the trigger unless the cause is host-level.

## What the OLTP cell does, in order (l2_graph.main, workload oltp, backend surrealdb_graph_server, scale micro)
Containers and server (runner.py `run_cell`, BACKENDS["surrealdb_graph_server"]):
- Server: `docker run -d --network dbbench --cpuset-cpus 8-11 --memory 4g --memory-swap 4g --shm-size 4g <image> start --user root --pass root --log info rocksdb:/tmp/surreal/db?sync=never` (image digest 0d25256b... for 3.3.4). No env flags. Runner checks the log for "Sync mode: never". `mem_cap` 4g is the whole cell budget at micro (MEM_BY_SCALE micro = 8g, `--mem 4g` overrides); server gets all of it (`mem_split full+client`), client container gets 8g, same cpuset 8-11 (4 cores).
- Client: `dbbench:client` image (python 3.12.15, surrealdb 2.0.0, websockets 17.2), user-defined docker network `dbbench`, reaches the server by container name, `ws://srv-<id>:8000/rpc`. One shared `surreal_common.ReconnectingClient` for the whole cell (signin root/root, use bench/bench, ws options ping_interval=None, open_timeout=60, retry once on a dropped socket). `reconnects` was 0 in the leftover rows. The runner also runs CgroupSampler threads on both containers and a memory probe (reads cgroup files; not a DB client).
1. connect: `REMOVE TABLE IF EXISTS knows; REMOVE TABLE IF EXISTS person`, `DEFINE TABLE person SCHEMALESS; DEFINE TABLE knows TYPE RELATION IN person OUT person SCHEMALESS` (separate queries).
2. build: 2,000 persons via `db.insert` (one batch), about 40,000 Pareto edges via `db.insert_relation` (batches of 5,000).
3. post_build: nothing for oltp.
4. Untimed read warm-up (`READ_WARMUP_IDS` = 1000 ids disjoint from the timed ids, seed 778), per op in the order point, hop1, hop2, hop3f, each capped at 25% of the 135 s budget (33.75 s): point 1000, hop1 1000, hop2 523, hop3f 9 reads (72 s total in the leftover run).
5. Cold timed pass then warm timed pass over 50 ids (seed 777) per op, 135 s budget per op across both passes; hop3f hits it (about 4 s per read) and is censored after 34 of 50. Each is a single `db.query(SELECT ... FROM ONLY $p)`; hop2 and hop3f are array::map closure traversals, very CPU heavy (server CPU 282 s in the cell; the client 3.7 s).
6. hop3_visited probe: 20 more hop3 reads.
7. Writes: 1,000 x `BEGIN; CREATE $n SET ...; RELATE $p->knows->$n SET since = 2026; COMMIT;` (ids 10,000,000+w; start person cycles through the 50 pick ids). Then `person_scan` and `edge_scan` (two SELECT ... WHERE pid >= $f / out.pid >= $f) as the write digest.
8. Updates: 1,000 x `UPDATE $p SET age = 44` on the created ids, then person_scan again (digest). The repro had only one scan pair, after the writes.
9. Deletes: 1,000 x `BEGIN; DELETE $n<->knows; DELETE $n; COMMIT;` in id order; then person_scan / edge_scan: this is where one person and its edge are found. Leftover ids seen: 10000158, 164, 223, 191, 196, 188 (all among the first quarter; the leftover person has age 44, so the update had been applied).
Cell wall time about 430 s (the plain reproducer's write/update/delete part is under a minute). The server therefore sees about 6 min of heavy read load, then 3,000 short statements, with RocksDB memtable and compaction activity from the load and the 1,000 creates in between.

## Pieces the plain reproducer (60 of 60 clean per version) lacked
| piece | lane | run.sh/repro.py | switch |
|---|---|---|---|
| server memory | 4g (+ shm 4g) | 2g | `MEM=` |
| cpuset | 8-11 both containers | none | `CPUSET=` |
| docker network, client in own container (dbbench:client) | yes | host client over published port | `NET=1 CLIENT=container` |
| OLTP read phase (warm-up, cold+warm passes, visited probe; ~6 min of heavy server CPU) | yes | no | `READS=1` (repro.py `--oltp-reads`) |
| scans after writes and after updates | yes | after writes only | `SCANS=1` (repro.py `--scans`) |
| server command line | same | same | none needed |
| OLAP cell before | other containers | no | not a server piece, not implemented |
| CgroupSampler / memory probe threads on the containers | yes | no | not implemented (read-only cgroup reads) |
| dataset scale | micro, 2,000 persons | same generators and seeds | none needed |
| concurrency | none: one client, one connection | same | none needed |

## Plan
`bisect.sh` runs ONE configuration N times (env: VERSION, RUNS, MEM, CPUSET, NET, CLIENT, READS, SCANS, TAG), fresh container per run, one RESULT line per run in `bisect-<TAG>.txt`, serverlog kept in `$BUILD_SCRATCH/bisect-334-logs/` for leftover runs, nonzero exit after 3 consecutive runs without RESULT, nothing filtered.
1. ALL ON: `TAG=allon MEM=4g CPUSET=8-11 NET=1 CLIENT=container READS=1 SCANS=1`, 12 runs (about 8 min each, about 1.6 h). Expect about 50% per run. If it shows 0 of 12, the trigger is not in these pieces (candidates left: the two big runner/cgroup samplers, the OLAP cell before on the host, the full 430 s lane timing as such): say so and stop.
2. If it reproduces, drop one piece at a time with 12 runs each (about 6 per configuration would give 0.5^6 = 1.6% false-clean at 50%): `READS=0` first (cheapest after the read phase explains the 8 min; a minimal reproducer is under 1 min per run), then `SCANS=0`, `MEM=2g`, `CPUSET=`, `CLIENT=host NET=0`. Keep every dropped piece off in the next step if the leak still shows.
3. Once one piece is necessary, vary it: for READS, try only the hop3f part, only warm-up, a sleep of equal length instead (tests "server age / RocksDB background work" vs "read load"). Confirm any minimal case with 3.2.4 (must be 0) and at least 30 runs 3.3.4.
Launch: `NEED_GB=7 setsid nohup bash .../tools/quiet_build.sh bash bisect.sh > OUT 2>&1 < /dev/null &` with the env set (cores: the wrapper pins the host side to 4,5,8-15; the containers use CPUSET, never 6,7).

## Upstream issue search (surrealdb/surrealdb; GitHub search rate limit hit, so the 3.3.4 release notes were not fetched)
No report of a record or edge left behind by a transaction delete on 3.3.x found. Closest:
- #7565 (closed) RocksDB aborts during DELETE transaction in 3.3.0, "Cursor alive while trying to rollback transaction". Maintainer comment: "resolved in 3.3.4 as a RocksDB scan cursor is now rebuilt correctly after a savepoint rollback". 3.3.4 touched exactly the RocksDB savepoint/cursor path of delete transactions, so a regression there is a candidate. Related #7554 (UPDATE, same assertion).
- #7469 (closed) release_last_save_point is a no-op for local engines (savepoint leaks).
- #7576 (closed) RocksDB freezes after a large delete transaction (WriteBufferManager); fixed since 3.3.1. Different symptom.
- #7323 / #7322 (closed) delete then insert of the same id in a transaction/function fails or (UPSERT) silently misbehaves; fix in #7368. Different symptom.
- #7618 (open) DEFINE INDEX inside a transaction misses records the transaction wrote before; 3.3.4 image. Not our case (no index).
- #5324 (open, 2025) "ghost records" after delete on RocksDB: table scans keep paying for deleted rows; only a performance symptom.
- #7601 (closed) versioned SurrealKV returns records deleted before the version; #7534 / #7593 UPDATE/DELETE WHERE ... IN on a compound index match nothing (3.2.5-3.3.1); both different.
Links: https://github.com/surrealdb/surrealdb/issues/<number>.

## 2026-10-24 follow-up: which part of the read phase (sub-phase chain)
Drop-one results on 3.3.4 (12 runs each, rest all-on): all on 6/12; READS=0 0/12; SCANS=0 6/12; MEM=2g 6/12; CLIENT=host NET=0 8/12. The read phase is necessary; scans, memory cap and client placement are not. The `nopin` step never ran: `bisect.sh` exited 1 whenever CPUSET was empty (`[ -n "$CPUSET" ] && python3 ... || { ...; exit 1; }` takes the `||` branch for an empty value). Fixed 2026-10-24 (if/fi); chain.sh printed rc=0 because `$(date)` reset `$?`.
How a censored hop3f ends: it is NOT cancelled. Neither the lane nor repro.py sets a client or server timeout on a read; the 135 s budget is checked BETWEEN queries (`spent > budget` before the next start), so the last query completes normally (about 4 s each) and the remaining ids are simply not started ("cold pass hop3f: 29/50 starts"; the warm pass of hop3f is skipped). No exception, no reconnect (reconnects=0). So "a cancelled long query" is not what happens; the candidates are load, server age/RocksDB background work, or the plain fact that ~280 s pass.
`repro.py --oltp-reads MODE` (READS=MODE in bisect.sh): all | warmup | timed | timed-nohop3f | hop3f (timed cold+warm hop3f only) | visited | sleep (waits 280 s, no reads). It now also logs per-op query latency (n, max, mean) and any read exception.
`subphase_chain.sh`: 10 runs each, all-on settings, in the order hop3f, sleep, warmup, timed-nohop3f; one quiet_build job; output subphase_chain.out, rows in bisect-sub-*.txt; done-line CHAIN-DONE.

## 2026-10-24 (later): warm-up op splits and the standalone reproducer
Results so far (3.3.4, all-on settings): all read phase 6/12; READS=0 0/12; warmup 3/10; hop3f timed 0/10; sleep 280 s 0/10; timed-nohop3f 0/10. The warm-up is the trigger; the full read phase makes it more likely (6/12 vs 3/10), a sleep of equal length does not.
`repro.py --oltp-reads warmup-point|warmup-hop1|warmup-hop2|warmup-hop3f`: only that op of the warm-up (same 1000 ids, same 33.75 s cap). `warmup_chain.sh`: 10 runs each in the order hop2, hop3f, hop1, point, one quiet_build job, early stop at the first op with >= 3/10 (printed as EARLY-STOP); output warmup_chain.out, rows in bisect-warm-<op>.txt; done-line CHAIN-DONE.
`standalone_repro.py` (self-contained, starts nothing; `docker run` in its header), `standalone_runs.sh` (alternates 3.2.4 then 3.3.4, fresh container each, PAIRS=24 per version, host client via uv, same wrapper), `standalone_waiter.sh` (detached, no wrapper: after CHAIN-DONE it picks the triggering reads into standalone_reads.txt, launches the standalone job, then runs `fill_draft.py`, which writes issue-draft-surrealdb.md from issue-draft-surrealdb.skeleton.md and the result files). Graph size was NOT minimised: the lane's 2,000 persons / about 40,000 edges. `standalone_smoke.out` is a 1-pair smoke test of the runner (reads=point).
