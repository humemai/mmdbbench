# The MMDBBench page: spec (v2)

This file says what the results page shows and how it is built. It replaces the page layout of `PAGE-SPEC.md`, which stays as the rule book of the cells of run 26.12 (`refresh_web_page.py`, the gates and their tests read it) and is retired when that run's tooling is. Of `PAGE-SPEC.md`, the parts about lane pages and `lanes.ts` no longer apply: the site has no lane pages and no `lanes.ts`; the tables a page shows are the `lane_tables` of the run.

## Addresses

- `/research/mmdbbench/YY.MM` is that run, frozen as published. Only broken links are fixed there. It links the newer run when one exists.
- `/research/mmdbbench` is the latest run and moves to each new run when it is published. It links every earlier run. Until the first run of the new design lands, it shows run 26.12 with one line that the next design is in progress.
- A run is named `YY.MM` (`YY.MM.N` for a second run in a month). Each figure carries its run name, engine version and host. Numbers never move.

## One page, in this order

1. **About**: what MMDBBench is, in two short paragraphs, said once.
2. **Run**: the stamp (instrument, engine release, date), the release of the rows, one sentence on whether the run compares with earlier ones, the list of lanes with their status in this run (`rows in this run` or `not run yet`), and the machine.
3. **Method**: the eight rules, said once. Two `details` blocks: the conditions that hold for every table, and the notes shared by several tables. A sentence that two or more tables carry appears once, there, with the tables it applies to.
4. **One section per lane**, in this order: table OLTP, table OLAP, document OLTP, document OLAP, graph OLTP, graph OLAP, vector, text search, time series, key-value, cross-model, lifecycle. Lanes are never ranked against each other and never combined in one table.
5. **Who runs it, and how to correct it**, and **Cite**.

## The lane component

Every lane section is built by the same code from the same parts:

1. What is measured: one or two sentences (`page_lanes.py`).
2. Data and queries, for a lane with rows; the run may override them (`lane_overrides` in `run.json`), because a run says what it used.
3. The tables of the lane, each from the payload: title, dataset, rows with direction arrows, the best value of a column in bold. In a table with `best_marked` (a run built by `run_payload.py`) the page bolds exactly the cells the payload marks `"best": true` (the best value and its ties; never a recall or relevance score) and chooses none itself. Under a table: its source files, the exact builds (`details`), its gaps (a cell that did not finish, a query the engine cannot express, with the reason) and a `details` element with its other notes. Settings, such as durability as configured, are notes of the table or shared notes of the method; they are never typed on the page.
   A lane with write cells also has the two durability tables of `docs/next-design.md` section 3.0, after "Size and cost", not collapsed and with nothing in bold: durability as configured (engine, setting as read back, loss window, within 1 s, flag) and what strict costs (the check cell's median at `bounded` and at `strict`, their ratio, and the runs of each). The `strict` cells are in that second table only. Every write row carries the engine's flag in a column (`stricter than the class`, `class unreachable`, `none`, or `not recorded`). The vector lane has no `strict` cell, so it has the settings table only, and only when its changing test ran. These facts come from the rows through the verdict (`bounded_class.durability_of`), so a verdict file made before this must be made again from its rows.
4. A lane with no table of rows says `Not run yet in run YY.MM.` with its planned data and queries. It shows no table and no zero. A table the payload names as pending says so in one line.

Per-engine notes appear only where they say something new: a note that the payload carries under two tables is moved to the shared notes and dropped from both.

## Columns

Only measured columns are drawn. A run of the new design has no solo pass, so no solo column appears (`page_model_check.py` fails a run that has one and does not declare `"solo": true`). Where a parallel verdict exists, it is a column of its own with the bound it was judged against.

## How it is built

- `experiments/runs/<YY.MM>/run.json` names the run, its payload, the tables of each lane, per-lane overrides and the comparability sentence.
- `experiments/run_payload.py` writes the payload of a run of the new design from the verdict files of its pass (`--results WORK_ROOT --run YY.MM`); the run's `run.json` names the host and, per lane, the data sets and queries. It copies every number (the median over the counted runs, with the lowest and highest), lays each lane out as an overview of operations by database (embedded and server apart), a size and cost table, and then the per-operation and ArcadeDB version tables collapsed (the version tables hold all four, speeds, size and cost, and the changing top 10), shows an outcome without a speed as its word, and fails on a registered cell without a verdict, an unknown cell, or an unknown outcome. Its payload names the tables of each lane, so `run.json` does not.
- `experiments/page_build.py` builds `runs/<YY.MM>/page.json` (the page model and the payload the tables read). No sentence of the page holds a number; the figures are read from the payload.
- `experiments/page_model_check.py` fails on: a repeated section id or title, a dead in-page link, a link that is not https, a paragraph of 80 characters or more that appears twice (a condition that a table keeps under itself, `kept_conditions`, may stand under several tables), a table a lane names that the payload lacks, a solo column, an em dash. `tools/check_live_page.py` asks the live links once a day.
- CI (`Page Model`) runs the builder in `--check` mode, so a committed `page.json` that is not what the run's files build fails.
- The site (`humemai/humem.ai`) vendors `page.json` as `src/data/dbbench/<YY.MM>.json` and renders it; it types no number and no lane text.

## Landing new rows into a run

`land_stage.py` and `refresh_web_page.py` publish into one run (`--run`, default the newest folder of `experiments/runs`). The 26.12.1 rows land into run 26.12: the payload `experiments/results/web_benchmarks.json` is the run's payload, so a landing updates it, and the page of run 26.12 changes with it. The steps, all inside `refresh_web_page.py` (called by `land_stage.py` step 4):

1. the gates run on the exporter's payload;
2. every table a lane names in `run.json` `lane_tables` must be in the payload or declared in its `pending_tables`, and every table the payload carries must be named by a lane;
3. `page_build.py --run <run>` writes `runs/<run>/page.json`, then `page_model_check.py` checks it;
4. `page.json` is copied to the site as `src/data/dbbench/<run>.json` and the copy is compared byte for byte.

`land_stage.py --apply --branch NAME` commits `runs/<run>/` (with `page.json`), the payload, the freeze and the generated tables in this repository, and the one page file in the site, on the new branch of each, and pushes the branches. A new run is a new folder `runs/<YY.MM>/` with its own `run.json` and payload, then `--run <YY.MM>`; the earlier run's page stays as published.

## Layout

The design system decides: about 80 characters per rendered line (median of paragraphs over 250 characters), tables leave the text column on wide screens and stack on a phone, details elements for what a reader does not need first.
