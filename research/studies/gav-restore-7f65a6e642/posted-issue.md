## What happens

After `close()` and reopen, a view that left `gav-<name>.csr` behind is restored lazily (#6632): `restoreFromDiskOrBuildAsync()` sets `status = READY` and `pendingDiskRestore = true`, nothing is read. `FetchFromSchemaGraphAnalyticalViewsStep` then takes its "not built" branch because `isBuilt()` is false, and prints `status = READY`, `nodeCount = 0`, `edgeCount = 0`, `memoryUsageBytes = 0`. Nothing on that path dispatches the deferred restore, so the row stays at zero for as long as no query uses the view. The documented way to wait for a view (poll the row until `READY`) returns the zero row.

The first query that uses the view (a SQL `MATCH` in my run) dispatches the restore. The log then shows `CSRBuilder: CSR built: 67500 nodes ... 928 ms` and no `restored CSR from disk` line, the query took 0.94 s and 1.07 s instead of 3 to 7 ms, and the row shows 67500 / 269955 from then on.

No data is lost: after the first query, SQL `MATCH`, OpenCypher `MATCH`, SQL `out()`/`in()` and `algo.wcc` through the view give the same answers as the records (2-hop distinct count 8, inbound 1691, direct sample equal, wcc 67500 nodes in 1 component, `City` 67500, `ROAD` 269955).

## Why it surfaced now

The Python bindings example 21 (create a view, grow it, close, reopen, poll to `READY`, require `nodeCount == 67500`) passes on 26.10.2 and started failing on main. Bisect over the 53 first-parent commits touching `engine/src/main` between 26.10.2 (`e5040d0339`) and the 2026-10-19 image: first bad `ffc4de1c4c` "perf(#9575): GraphBatch chains to its own edge segments without reading them back (#10187)", last good `6919aa3cec`. My reading: before #10187 the file was absent or unusable and the view rebuilt on open (the row went through `BUILDING`, so polling to `READY` saw real counts); since then a file is left behind and the lazy path is taken. It is not deterministic: 3 of 4 runs on main `564fcc964f` and 3 of 3 on `fb6d4c0e68` showed the zero row with the example's own check, and 2 of 3 in the table below.

| engine | runs | row right after reopen |
|---|---|---|
| 26.10.2 | 3 | READY 67500 / 269955 (rebuilt on open) |
| last good `6919aa3cec` | 3 | READY 67500 / 269955 |
| first bad `ffc4de1c4c` | 3 | READY 67500 / 269955 (its 1 bisect run showed 0 / 0) |
| main `564fcc964f` | 3 | READY 0 / 0 in 2 runs, READY 67500 / 269955 in 1 |

A plain Java reproducer (`GavRestoreRepro.java`, 20,000 vertices, create the view, wait for `READY`, close, reopen, read the row for 30 s) shows the zero row on 26.10.2 as well, so the row itself is not new; what changed is how often a flow reaches it.

## Expected

The row should not claim `READY` with zero counts for a view whose restore is pending. Either dispatch (or await) the deferred restore when the row is read, or report a status other than `READY` (for example `RESTORING`), or report the counts stored in the `.csr` header.

Separate question, only if useful: in all 12 reopen runs no CSR was restored from the file (`restored CSR from disk` never logged); the lazy runs rebuilt on first use. If the file is meant to be used here, something rejects it.

## Environment

Main `564fcc964f` (26.11.1-SNAPSHOT) engine jar built from source inside the Python bindings wheel, Python 3.12, Linux x86_64.
