# profile-v04: where the per-call time of arcadedb-driver 0.4.0 goes (UNTIMED)

Written 2026-11-08, not yet run against a server. Question: on the bound one-row read the study found driver 0.4.0 at about twice a persistent `http.client` connection (median) and about three times the CPU, with parity on big reads. ArcadeData/arcadedb-drivers#108 profiled 0.2.0 (httpx, httpcore, h11); nobody profiled 0.4.0. This shows which package the remaining calls and time sit in, so we can say whether a fix inside the driver is possible or only another transport helps (upstream issue #187).

- `profile_driver.py`: `run ARM` (X = driver 0.4.0, L = the study's lean arm `lean_http.LeanSession`, O = driver 0.2.0 as an anchor against #108) profiles `sql.read1` (3,000 calls after 500 warm-up) and `sql.read5000` (200 calls) with cProfile, using the study's own route closures; `report` merges the JSON files into markdown; `selftest` runs the grouping and the markdown writer on a tiny in-process function (no server).
- `run_profile.sh`: starts its own container `odp-profile` (the study's native image by id, host ports of `env.sh` plus 100, cores 10,11), loads the study data with `setup_data.py`, runs the arms through `../uvrun.sh` on cores 8,9, writes `RESULT.md`, always removes the container. Needs no timed lock and never touches cores 6,7. `PROFILE_ARMS="X L O"` adds the 0.2.0 anchor.
- `QUEUE-LINE.txt`: the one line for `bench/MEASURE-QUEUE.txt` (not appended by this folder).

Run: append the line of `QUEUE-LINE.txt` to the untimed queue, or `bash run_profile.sh` by hand when the lane is free. Logs and per-arm JSON are in `out/`.

Reading `RESULT.md`:
- Call counts are exact. cProfile slows every call, so the microseconds are relative: compare groups and arms with each other, never with the timed latencies.
- Section 1 (unprofiled wall time) is only a check that the profile ran the call the study timed; it is not a result.
- Section 2 is the fixed cost per call by package (python calls, C calls, own time, cumulative time), with the X minus L difference and the top-25 functions. Section 3 is the cost per row on the 5,000-row read, including the marginal cost of one extra row.
- A group the driver owns (arcadedb_driver, attrs, json, the harness closure) can change inside the driver; httpx, httpcore, h11, anyio and sniffio change only with another transport helper.
- The first real run is the test of the server start and the driver calls; the script stops at the first wrong answer (row count) rather than profiling a different call.
