# Lanes glossary (final, 2026-11-15)

Basis: DECISIONS #338, with the class and lock words of #352 and #353 (applied before the first qualification run). Plain words, one line per term.

## The collision to fix first: two things called "lane"

The word "lane" already means a benchmark family in the harness and on the site: `--lanes e2,l1tpc,l2`, the `lane` column of every result row, `ARM_RUNS[backend][lane]`, `PAPER_SCALES`, the six public lane pages of MMDBBench (tables, graphs, vectors, time series, cross-model, lifecycle). The same word names the way a host schedules jobs (solo, compare, bulk; the Tower's old `timed`, `measure`, `paper-chain`). The two meet in one sentence ("one cell per engine per lane" next to "the timed lane").

Rule for every doc, page, issue and help text:

- Say **host lane** for scheduling and **benchmark lane** for the workload family. Never a bare "lane" where both readings are possible. In the control-plane docs (Tower, Worker, Log) a bare "lane" means host lane, and the first mention on a page says so.
- Result rows keep the existing `lane` column (benchmark lane) unchanged. All new host fields carry the prefix `host_`: `host_lane`, `host_lane_class`, `host_lane_mode`, `host_co_runners`. The prefix is already in use for host telemetry (`host_temp_c`, `host_throttle_count`, `bench_host`), so these fit the family and cannot collide with `lane`.
- No benchmark flag, row column, file name or site route is renamed (`--lanes`, `BENCH_ONLY_LANES`, `runs_<lane>_<pin>.jsonl`, `/research/mmdbbench/<lane>`).

## Terms

**Host lane.** A slot on one host that a job runs in, with a fixed set of CPU cores, a memory cap, and rules about what may run beside it. Ids: `solo`, `compare1`, `compare2`, ..., `bulk`. Each host has its own set (the laptop and the mini differ).

**Lane class.** The kind of guarantee a host lane gives, named after that guarantee: `solo`, `compare`, `bulk`. A class can have several lanes (`compare1`, `compare2`, `compare3`); the class is what a job asks for.

**solo.** The job runs alone on the host, one at a time. It is the only class that may produce an absolute number, so every paper row comes from it.

**compare.** A relative A/B study (a ratio of B to A, with an A/A control) on pinned physical cores. Several compare lanes may run at once. It never yields an absolute row.

**bulk.** Work whose time is not reported: builds, tests, data preparation, dry runs and checks. It runs on the cores nobody measures on. A bulk job that holds no resource lock may run beside compare lanes.

**Core request.** The optional list of cpus a bulk job asks for, a subset of the bulk lane's cpus (for example the laptop's dry runs and checks ask for 14,15; the queue's `HEAVY_CPUS` field is the same thing). A request outside the lane is refused.

**sys.** The cores reserved for the harness (supervisor, sampler, scoring, prep). It is not a class a job asks for.

**Resource lock.** A named shared resource that a job declares it uses; at most one job per host holds a given resource lock at a time, which stops two jobs from fighting over something the hardware cannot split. In data keys it is written `lock` (`[locks]`, `lock.bw_heavy`).

Formerly called tokens, until 2026-11-15.

**Not the lane lock.** A resource lock is not the lane lock or the solo lease of the Worker's admission control (control-plane #253, #255): those keep one job in one lane, a resource lock is held across lanes.

**bw_heavy.** A resource lock for jobs that stream a lot of data (loads, index builds, deep10m scans). They compete for the shared L3 cache and memory bandwidth, which cannot be partitioned on either host.

**io_heavy.** A resource lock for jobs that hit the disk hard. Same rule: one holder per host.

**Lane profile.** The data that describes one host's lanes: cores, memory cap, resource locks, which lanes exclude which, thermal gate, expected turbo and governor. The Worker owns it. A new machine gets a new profile, not new code.

**Qualification.** The test that a lane really gives the guarantee its class names on a given host: the same cell run alone and beside its neighbours, accepted when the shift stays inside the cell's own range, plus the A/A control. A new host or layout is qualified before it takes real jobs.

**Campaign (project sense only).** The body of measuring work toward one result, as in "the 2026-11 paper campaign". It is never the name of a lane, a queue, a host, a directory or a label on a page.

**Cell.** One measured unit: one engine, one workload, one scale and one durability class (in a benchmark lane). It is what a row of results describes.

**Study.** A set of cells planned in advance to answer one question, with its arms, controls and stopping rule written down before it runs.

**Rep.** One repetition of a cell. "n=3" means three reps of every cell.

**Pass.** One sweep through all stages of a chain with one more rep of each cell: pass 1, pass 2, pass 3 give n=3.

## Old names, for readers of old notes (mapping only)

| old name | where | new lane |
|---|---|---|
| `timed` lane (cores 6,7, `queue.txt`, `night_queue.sh`) | laptop | `compare1` |
| `measure` lane (heavy lane, `MEASURE-QUEUE.txt`; `MEASURE 0` and `MEASURE 1`) | laptop | `bulk` (the `MEASURE 1` flag, "runs alone on the laptop", has no class yet: open question 4 in `lane-rename-inventory.md`) |
| direct `quiet_build` | laptop | `bulk`: builds and urgent tests on the lane's cpus, dry runs and checks with the core request 14,15 |
| `paper-chain` | mini | `solo` |
| `quiet_build.sh` (the wrapper, not a lane) | laptop | stays a tool name |
