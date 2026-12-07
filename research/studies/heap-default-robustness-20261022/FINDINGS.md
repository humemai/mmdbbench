# Heap default (#420: no heap_size -> -XX:MaxRAMPercentage=50, -Xms unset): fault and container probes

Date 2026-10-22, untimed. Docker `python:3.12-slim`, `--cpuset-cpus 12-15`, `--memory-swap` = `-m` (no swap), name prefix `heapprobe-`, removed after each run.
Python 3.14 from uv (host interpreter + `uv run --no-project --with <wheel>` env, mounted read-only). The newest merged-main wheel (`wheel-main-2817fd1c3f`) still has the old `heap_size="4g"` default, so the Python sources of main 7f65a6e642 (`jvm.py` with #420) are overlaid on the wheel's jars and JRE (`~/build-scratch/heapprobe-overlay`). Probe 1 shows the overlay gives the #420 default.
Scripts: `probe.py` (in-container), `run.sh` (one container), `suite.sh` (all probes). Logs: `log/` (valid run), `log-run1-tmpfs/` (first run, see Mistake).

Mistake in run 1, kept as a finding: the work dir was a tmpfs, whose data counts against the container limit. Every pressure run was then OOM-killed, including the default heap. The valid run keeps the database on a bind-mounted disk dir. Page cache of the db files also counts in `memory.current` (it is reclaimed under the limit, not a kill cause): judge a container by process RSS, not by `docker stats`.

## 1. Effective heap follows the container limit (not host RAM)

| `-m` | max heap (Runtime.maxMemory) | maxPageRAM |
|---|---|---|
| 2g | 1024 MB | 256 MB |
| 4g | 2048 MB | 512 MB |
| 8g | 4096 MB | 1024 MB |

Host has 31079 MB (this JVM gives 15544 MB outside a container). Exactly 50 percent of the limit. Supports the default as documented.

## 2. Pressure, `-m 2g`: Java heap filled to 85 percent of its cap (byte[] held in Java), then `SELECT list(payload) FROM Doc` (656 MB of documents), with and without 600 MB held by Python

| heap | Python hold | result |
|---|---|---|
| default (1024 MB) | 0 | clean: `ArcadeDBError: Query failed: ... Parallel scan failed (caused by java.lang.OutOfMemoryError: Java heap space)`; RSS 1.17 GB, container alive, process can continue |
| default (1024 MB) | 600 MB | clean, same exception; RSS 1.76 GB of 2 GB |
| `heap_size="1536m"` (75 percent) | 0 | clean Java OOM, but RSS 1.68 GB, cgroup at the limit (1200 reclaim events): about 300 MB margin |
| `heap_size="1536m"` (75 percent) | 600 MB | kernel OOM-kill (exit 137, `OOMKilled=true`) during the fill, no Python exception, no cleanup |

The Java OOM arrives in Python as `arcadedb_embedded.exceptions.ArcadeDBError` with the Java class named in the message, not as a JPype exception. The 50 percent default leaves about 1 GB for Python plus off-heap and turns "heap full" into a catchable error; 75 percent turns it into a process kill as soon as Python holds a few hundred MB.

## 3. Two Python processes in one `-m 4g` container, each filled to 85 percent of its heap

| setup | result |
|---|---|
| two at the default (2048 MB cap each, 4096 MB total) | kernel OOM-kill (`OOMKilled=true`) right after both filled (about 1.8 GB RSS each); no Python exception, no end line from either |
| two with `heap_size="1536m"` (3072 MB total) | both finish; peak RSS 1.82 and 1.86 GB each, cgroup peak 3.6 GB of 4 GB, no kill |
| one at the default (control) | finishes, RSS peak 2.38 GB of 4 GB |

As expected, the default does not fit twice: each JVM sees the whole container limit. Several JVM processes in one container (workers, `multiprocessing`, gunicorn) must set `heap_size` themselves. Rule from these numbers: per-process overhead beyond the heap was 0.2 to 0.35 GB, so `heap_size` about (limit - N x 0.4 GB - Python data) / N, and under 50 percent of the limit in total.

## 4. Concurrency: 8 threads inserting and querying, `-m 4g`, default heap (2048 MB), 120 s

1,542,340 inserts and 462,702 queries, 4 retried conflicts, 0 errors, no OOM. Heap stayed small (committed 413 MB of the 2048 cap, used 326 MB at the end). Process RSS peak 1250 MB of 4096 MB. The cgroup counter reached 4096 MB (page cache of the written files, 5177 reclaim events, `oom_kill=0`): only RSS counts for sizing.

## Recommendations these probes support or change

- Keep the 50 percent default: it follows the limit and a full heap ends in a catchable `ArcadeDBError`. Do not recommend raising it to 75 percent in a container.
- Change: add to the docs that the default assumes one JVM per container; with several processes set `heap_size` per process (rule above).
- Change: "Increase heap (preferred)" for OutOfMemoryError needs the container caveat (stay under about 60 percent of the limit, minus Python data, else the kernel kills instead of Java failing).
- Add: the Java OOM surfaces as `ArcadeDBError`; the cgroup counter includes page cache.

## Docs lines to review (not edited)

- `bindings/python/docs/api/jvm.md` lines 59-60 (Memory): "the other half is left for ..." is true for one JVM per container; says nothing about several processes (probe 3 kills both).
- `bindings/python/docs/getting-started/installation.md` line 161 (MaxRAMPercentage row) and line 192 (One JVM configuration per process): same gap, no mention that each process sees the whole container limit.
- `bindings/python/docs/development/troubleshooting.md` lines 283-288 (Out of Memory Errors, "Increase Heap (preferred)"): unconditional; in a container a heap above about 60 percent of the limit trades a Java OOM for a kernel kill (probe 2, 75 percent plus 600 MB in Python).
- `bindings/python/docs/guide/performance.md` line 149 ("ceiling, not a reservation"): consistent with probe 4 (committed 413 MB at a 2048 MB cap), but the sentence should add that garbage-heavy work can commit up to the cap, so the cap, not typical use, must fit the container.
