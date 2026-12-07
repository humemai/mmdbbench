# Native IMPORT DATABASE: does a larger initial heap cut the time, and the growth with size?

Study `eix-import-gc-20261125b` has the rules of `eix-import-gc-20261125` unchanged. The rehearsal of that study stopped in setup, before any measured run, because the schema check read `indexes.unique` without backticks, which the SQL grammar refuses; that one line of `common.py` is the only change of code.

Study `eix-import-gc-20261125`. Follows one finding of ArcadeData/arcadedb-python #369 (laptop, untimed, 26.11.1.post2): the native import of vertices with edges took 16.0x as long for 10 times the vertices (JVM wheel 5.2x), reason not found. Pre-registration after the ten points of the timed study standard; written 2026-11-25, before any run on this kit.

Hypothesis, not a finding: the serial collector of the native image keeps a small young generation (oracle/graal#14758: eden stays at its initial size under sustained allocation), so a long import collects very often. A larger initial heap (`-Xms1g`) enlarges it.

## 1. Question and arms

Does `ARCADEDB_NATIVE_ISOLATE_ARGS=-Xms1g` make `IMPORT DATABASE` of the graph shape faster on the native wheel at 400,000 vertices, without making it slower at 100,000?

| arm | isolate arguments of the import process |
|---|---|
| A (reference) | none (package default: maximum heap 50% of the visible memory) |
| B | `-Xms1g` (the maximum stays the default) |
| Z | A again (A/A) |

Data: the `graph` shape of the export study (12 properties per vertex with special values, 5 edges per vertex, unique index on `p_id`), seed 20261111, 100,000 vertices (600,000 records) and 400,000 (2,400,000). One export file per size, made once per label with default settings and imported by every arm. Arm identity: wheel file sha256, every installed file against `files-native.sha256`, backend, version, engine 26.11.1, and one maximum heap in all cells.

## 2. Figures by role

| role | figures |
|---|---|
| gating | `wall_s` of the `IMPORT DATABASE` call, at both sizes |
| control | `gunzip_s`: Python decompresses the export file in the same process before the database exists (the isolate arguments must not move it) |
| information | CPU seconds, peak and anonymous memory, bytes written, database bytes; growth of the time per record from 100,000 to 400,000 inside each arm; the collector profile |

## 3. Verdict rule

Ratios are arm over A, paired within a round, median with a 95% bootstrap interval (`ab.py`), round 0 dropped.

- SHIP: at 400,000 the upper end of B/A `wall_s` is below 0.90, the lower end at 100,000 is at most 1.03, and the control at 400,000 has its median or its whole interval inside [0.97, 1.03]. Then the docs advise `-Xms1g` for large imports on the native wheel, with the figures and the memory ratio next to it.
- DROP: the lower end of B/A `wall_s` is above 1.03 at either size.
- GRAY: anything else. No advice.
- Growth (information, never gates): "reproduced" when arm A's per-record ratio (400,000 over 100,000) has its lower end above 1.15; "removed" when arm B's upper end is at most 1.15. If reproduced and not removed, the next step is a profile of the import, not another setting.

## 4. Validity

- INVALID: an A/A interval of `wall_s` neither contains 1.00 nor lies inside [0.97, 1.03]; any failed cell, or an imported database that differs from the generator (counts, every property of every record by key, edges, schema); two engine versions or maximum heaps; or, in the collector profile at 400,000, arm B not logging fewer collector lines than arm A (the setting is not shown in force).
- WEAK: fewer than 10 clean pairs for Z/A or B/A at a size, or an interval wider than 0.10 times the larger of 1 and the median.
- Three failed cells in a row, or a wrong identity, stop the label (exit 4). Collisions: the Worker's lane gate; other compare lanes may run, the A/A control is the check; `ab.py` drops a pair whose cells differ by more than 1 point in throttled share. Each cell starts at a package temperature of 70 C or below, or after 120 s.

## 5. Stopping rule

Rounds 0 to 12. Then 2 more at a time, only for a size that is WEAK, up to 19 rounds.

## 6. Rerun

At most one, label `eig-r2`, same pins and rule, after an `eig-main` that ends GRAY, INVALID, or WEAK. It is final, and both runs are reported.

## 7. Non-speed adoption

None. The memory ratio is reported next to any advice.

## 8. Changes after a run

A change of rule, size, pin, argument, or code after the first non-smoke run is a new study: new folder, new labels, new text.

## 9. Reporting

`score.py` writes `analysis.txt`, `verdict.json`, and `ab.txt` from `raw/` and `profile.json`. No number is typed. Failed, weak, and invalid runs stay on disk.

## 10. Declared in advance

The rerun of point 6 is declared here. `eig-smoke` is the rehearsal and never a result.

## Point 11, resource profile (information only)

Per import, in process: peak resident memory (high-water mark reset at the start of the call), anonymous and file memory, CPU seconds, bytes read and written, threads; around the process: package temperature and throttle time. The collector profile is one extra untimed import per size and arm with `-XX:+PrintGC` added, after the timed rounds; its log stays in `gc/`.

## Limits

One shape, two sizes, one wheel (the JVM wheel has other collectors), one host, two cpus. Figures are relative. The engine of 26.12.1 and its native image may differ: this says nothing about them until rerun.

## Queue (mini, folder `~/humem-drill/repros/eix-import-gc-20261125b/`)

Copy the folder (without `wheels/`), then `queue_add(study="eix-import-gc-20261125b", out=<label>, issue="ArcadeData/arcadedb-python#369", host="mini", lane="compare1", cell_class="bw_heavy", memory_gb=8)`. Order: `eig-smoke`, read it, then `eig-main`.

Estimates (minutes), scaled from laptop phase times of 2026-11-12, not measured on the mini: `eig-smoke` 8, `eig-main` 125 (cap 180), `eig-r2` the same.

After `eig-smoke`: exit 0, no failed cell, and the collector profile shows fewer lines in B than in A at 10,000 vertices. If the log is empty or its lines do not match the pattern in `study.py` (`GC_LINE`), the kit needs a fix before `eig-main`: that is a change before the first run, so regenerate `SHA256SUMS` and run the smoke again.

## Re-pin

New folder name, version and wheel hash in `config.env`, `pins.py <wheel> files-native.sha256`, new `SHA256SUMS`, `eig-smoke`.
