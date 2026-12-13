# E-core neighbour study, laptop and mini, 2026-12-12

Question ([#378](https://github.com/humemai/mmdbbench/issues/378), [#618](https://github.com/humemai/mmdbbench/issues/618)): on a host with performance (P) and efficiency (E) cores, does untimed work on the E cores slow timed cells on the P cores? The answer decides whether untimed work may run beside a timed pass on that host.

Each arm runs the same copies of one key-value cell (SQLite, YCSB C, one client, small size) at once on the P cores, with the E cores idle (QUIET) or running an untimed DuckDB neighbour (LOADED), in interleaved blocks. The rule was written in each kit's `README.md` before any run.

| host | verdict | where it is |
|---|---|---|
| laptop | untimed E-core work may run beside timed P-core cells | `laptop/en/verdict.md` |
| mini | it may not: the E cores stay idle during a timed pass | `mini/en/verdict.md` |

On the mini the slowdown was not the reason: in unthrottled blocks the ratio passed the rule, but thermal throttling voided too many LOADED blocks for the run to be complete (per-block table in the comment on #378). The decision is recorded in `docs/decisions.md`.

Layout: `laptop/` and `mini/` each hold the kit exactly as it ran (`README.md`, `config.env`, `run_ab.sh`, `nb_loop.sh`, `e_neighbour.py`, `SHA256SUMS`; `sha256sum -c SHA256SUMS` passes) and its outputs: `en/` is the run the verdict comes from (`blocks.jsonl`, `verdict.json`, `verdict.md`, `run.log`, `run-evidence.json`, neighbour logs in `nb-logs/`), and `night.log` is the kit's own log across all its labels. On the laptop, `probe/` is the probe run before the study (never data), `en-void-20261212b/` the first run, whose 9 blocks were all voided by a fault in the kit's own foreign-CPU accounting (amendment 2026-12-12b in `laptop/README.md`), and `en-stopped-20261212c/` the first rerun, which resumed from those void blocks and was stopped after block B11 (same amendment); both are kept as recorded and neither feeds the verdict. The smoke runs are left out.

The kit READMEs still say they live in a private notes tree and are never pushed: that was their place while they ran. They moved here unchanged on 2026-12-13, once the verdicts were posted, so that the figures on #378 can be checked against the raw files.
