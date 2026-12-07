# MMDBBench #118: adversarial methodology review of the pre-registration draft (2026-12-01)

Private working notes. Not for public text. Written by a review agent in a 25-minute window (04:29Z to 04:54Z).

## Outputs

- Comment on humemai/mmdbbench#118: https://github.com/humemai/mmdbbench/issues/118#issuecomment-7300937562 (id 7300937562). The posted text is copied at the end of this file.
- Docs PR humemai/mmdbbench#252, branch `docs/prereg-draft-consistency-118`, head `d7f67f9bd589e3d1d55a52cf22dee40ad744a30f`, label `documentation`, assignee `tae898`. Not merged by me; CI not waited for. Worktree: `~/build-scratch/mmreview/wt` (remove after merge, with the local branch).
- Reviewed: `docs/preregistration-draft.md` at origin/main `af583ab`, `docs/query-selection.md` (rule, outcomes, neutrality sections), `experiments/PROTOCOL.md` (first lines of each rule in sections 2, 3, 7), issue #118 with its 12 comments, and the memory sub-index `index-benchmark-validity-and-method.md` with ten of its notes (first paragraphs only).

## What I read only partly or not at all (unfinished)

- `experiments/PROTOCOL.md` sections 1, 4, 5, 6 not read; sections 2, 3, 7 skimmed at about 330 characters per rule. A rule there may already close part of threats 2, 3, 9. The comment says "by reference only" and "partly" for that reason.
- `experiments/PAGE-SPEC.md` (page generator rules) not read. The bold rule and coverage display were taken from `docs/query-selection.md`, which summarises it.
- `docs/query-selection.md` parts 1 and 3, "The strongest case against", and "Credibility flags" not read. Threats in the comment may repeat points made there (thread comments were checked, the document's own case-against section was not).
- `docs/preregistration/count_memory_ops.py` not read; the 143 `other` call sites come from the draft's table.
- `uv run mkdocs build --strict` (the repo's docs gate) NOT run locally: the laptop was held by a timed study. PR #252's CI is the first run of it. One new in-page link: `#dense-vectors`.
- YCSB wiki not readable today (curl returned nothing). From memory: the wiki's order is load, A, B, C, F, D, then delete and reload before E. The draft says "load once". Left as unverified in the comment; check before freeze.
- TPC-H index rule (PK, FK, date columns; Clause 1.5.x) cited from memory, marked "to be read before freeze".
- LongMemEval `S` size per tenant (about 500 histories, about 50 sessions each, a few hundred turns) from memory, marked "to be counted".
- No measurement was made. Every magnitude in the comment is an estimate from reasoning.

## Verified today

- TSBS `cmd/tsbs_generate_queries/databases` on the default branch lists: akumuli cassandra clickhouse cratedb influx mongo questdb siridb timescaledb timestream victoriametrics. No plain PostgreSQL, no DuckDB. So "both run the suite's SQL text" was false for TSBS (fixed in #252).
- PROTOCOL.md section 2, host condition: one LadybugDB cell x1.56 (hold 10) and x1.61 (no hold) the CPU time of the October pass. Quoted in the comment as "about 1.6 times".
- Query column count from the overview: 24+5+6+37+28+9+2+3+1+15+28+16 = 174 ("about 170" in the comment).
- Thread had 12 comments right before posting; last was 7282137587 (HumemDB as a planned arm).

## Ranked threats (one line each)

1. In-process vs served under one serial client; rule 6 does not say which arm ranks. 10-50x on point ops; favours both of our engines (ArcadeDB embedded, HumemDB).
2. Dependent variable undefined: warm-up, iterations, statistic, cache state, result materialisation; C2's "iteration count" undefined. 2-10x.
3. Config: as shipped vs fitted, durability classes, read-back of engine and host settings. 2-10x joins, 10-100x single-row writes.
4. Query texts, types, indexes by one author; no index or type rule in the draft; harness audit not pre-registered. 2-100x per cell.
5. No roster rule; coverage is a de facto score that multi-model engines win by construction.
6. C2 budgets depend on the roster (HumemDB joining tightens them); `>budget` hides the size of the gap; C3.
7. Our engines: HumemDB developed with the list visible, memory lane written by its author, DuckDB is both reference and HumemDB's analytics backend. Procedure, since N7 is dropped.
8. n=3, bold winners over 174 columns x 2 sizes, no difference rule, no claim rule for prose.
9. One host: heat, run order, drift, long pass vs engine release cadence.
10. Answer checks: PG+DuckDB not independent (PROTOCOL says so itself), BEIR match check weak and per-engine analyzers, 12 of 16 memory queries unchecked.
11. Memory lane inputs: framework inclusion rule unwritten, 143 `other` call sites, 5 of 16 candidates exist only at threshold two.
12. Data sources that move; NC data a vendor may not use; engine licences with benchmark clauses.

## How the earlier lessons map (private; memory notes named here only)

- audit-harness-before-blaming-engine -> threat 4 edit (written audit for err/wrong/>cap/10x cells before publishing).
- index-decisions-are-measured -> threat 4 (index choice on validation bindings, per suite rule). A critic can call "measured per engine" tuning on the test set unless the bindings differ from the timed ones.
- benchmark-memory-confounds -> not in the comment as its own threat: the draft publishes no memory figure. If the new instrument prints memory, the anon-vs-cache and client/server split rules have to be pre-registered too. OPEN.
- repetitions-scale-with-the-claim, timed-study-standard -> threat 8 (2x: n=3; 1.3-2x: n>=5; under 1.3x: n>=10 with interval; claims by script).
- a-setting-written-is-not-a-setting-in-force, record-the-config-profile, read-engine-version-before-concluding -> threat 3 and 9 (read back every setting, profile, version, host hold value into the row; a mismatch is `not run`). The idle-hold value that differed between passes is why host settings are in the edit.
- knob-free-for-them-decisive-for-us -> threat 2 (cold vs warm must be fixed before data; print both).
- jpype-overhead-findings -> threat 1 (client-side materialisation; null-operation row; client-bound mark).
- fixed caps and censored cells -> threat 6.

## Points left out of the comment for length

- Decimal vs float in TPC-H: folded into "type map".
- X2's recall has no defined exact answer (BM25 differs per analyzer), so C4 on X2 is undefined until the analyzer spec exists.
- M8 "set equality" needs exact seeds as parameters; with approximate seeds it fails by construction. X5's check is on what? Not defined.
- TPC-C serial with no concurrency never exercises isolation; the 12 consistency conditions cannot catch an isolation defect. Say so on the table.
- External validity: a 64 GB host holds SF10 in memory; no larger-than-memory regime.
- A vendor-requested rerun policy (once per instrument, all engines' latest in a new pass) was not proposed in the comment; only "an update reruns all of that engine's cells".
- N7: I proposed marking rows of a release tagged after the freeze "under the table" as a method disclosure. I left that out of the posted text to avoid reopening N7; only the tagged-release rule is in threat 3.

## Edits made in PR #252 (12 anchored replacements, one file)

Sizes exception in "The answer", the sizes sentence, and rule 2; TSBS reference texts; overview memory row and Answers paragraph (4 of 16 checks defined); C4 list plus X3 and X4; `not reached` and the 0.93-0.95 band as open decision 11 (recommendation: count as `over cap`); C3 limited to same-data sizes; C5 canary cells; one line in "Not verified". The block between the `memory-ops` markers is untouched.

## The posted comment (copy)

I reviewed the [draft pre-registration](https://github.com/humemai/mmdbbench/blob/main/docs/preregistration-draft.md) the way a hostile but competent reader would: a database researcher, or the maintainer of an engine that looks bad in a table. These are my review notes: the threats ranked by how much each could change a conclusion, each with the edit I would make, then the plain contradictions (fixed in #252), then the three changes I would make first. The sizes in the table are my estimates from reasoning, not measurements, unless a source is named. Decisions already made on this issue are not reopened.

| # | Threat | Could move | Draft covers it today |
|---|---|---|---|
| 1 | in-process against served engines under one serial client, and which arm ranks | 10 to 50 times on point operations; the order of whole tables | no |
| 2 | the measured quantity is not defined (warm-up, iterations, statistic, cache state, "result out") | 2 to 10 times per engine | no |
| 3 | configuration: as shipped against fitted, durability, settings read back | 2 to 10 times on joins, 10 to 100 times on single-row writes | by reference only |
| 4 | query texts, types, and indexes all written by me | 2 to 100 times in single cells | partly (N3) |
| 5 | no roster rule; coverage works as a score | who is bold in every column | no |
| 6 | budgets that depend on the roster, and what a censored cell hides | a number or a mark for cells near 3 times the median | partly |
| 7 | the engines I maintain: HumemDB built with the list in view, DuckDB as a reference | whether any of their rows is believed | no |
| 8 | n = 3, bold winners, about 170 query columns, no rule for a difference | every lead under about 1.3 times | no |
| 9 | one host: heat, run order, drift, versions ageing during a long pass | 1.05 to 1.6 times | partly |
| 10 | answer checks that can pass a wrong answer | a wrong answer shown as a fast time | partly |
| 11 | the memory lane's inputs (which frameworks, what the script cannot parse) | 5 of its 16 queries | disclosed, not closed |
| 12 | data that moves or that a company may not use | no number; whether a lane can be rerun | partly |

<details>
<summary>Threats 1 to 4, in full</summary>

**1. In-process against served, one serial client.** A critic would say: "With one client and no think time, an in-process engine skips the round trip every served engine pays, and both of the author's engines have an in-process arm." This is right. Rule 6 lets one arm per engine rank but does not say which, and rule 4 removes concurrency, which is what a served engine is built for. A loopback round trip costs tens of microseconds and an in-process call about one, so on YCSB, the TPC-C statements, IS1 to IS7, M2, and M9 the gap is 10 to 50 times and decides the order. On TPC-H and BI it is under 1 percent. The memory lane is the worst case: one LongMemEval `S` tenant holds a few hundred turns (to be counted before freeze), so every memory query is far under a millisecond and the table would rank round trips. Edit: rule 6 splits every table by deployment class (in-process, served over loopback), bolds and counts coverage only inside a class, and names each engine's arm per class. Rule 4 says on every transactional table that it measures single-stream latency and nothing about concurrency, or adds one pre-registered run at fixed client counts. Every sub-millisecond table gets a "null operation" row per engine (its cheapest round trip), and a cell where that is over 20 percent of the latency is marked client-bound. The same section names the client per engine (the method's shortfall 5 leaves this open: the vendor's client for every engine, or one minimal client for all).

**2. The measured quantity.** "A pre-registration that fixes the queries but not the warm-up, the iterations, the statistic, the cache state, or what counts as 'result out' leaves every choice that moves a number open." Right: the draft says it fixes what is measured, and C2 uses an "iteration count" that is defined nowhere. Cold against warm is several times for an engine that reads its index from disk and nothing for one that holds it in memory. A JVM engine timed over 30 bindings without warm-up runs partly interpreted (2 to 10 times), which now cuts in favour of a native engine such as HumemDB. A lazy cursor that is not drained hides most of a large result. Edit: a section "What a cell measures": the headline is the median over the K bindings of the warm latency, after one untimed pass over all K, with W timed runs per binding (fixed numbers); the first execution is printed beside it as cold; a p99 only where at least 1,000 samples exist; "result out" means every row fetched and converted to Python built-in types, with the answer digest taken from the timed execution's own rows and hashed outside the timer; one cache-state rule before every cell; and one sentence that `experiments/PROTOCOL.md` sections 2, 3, and 7 hold unless this document changes them.

**3. Configuration.** "'As shipped' favours engines whose defaults size themselves to the machine (DuckDB, and so HumemDB) over engines with conservative defaults (PostgreSQL's `shared_buffers` and `work_mem`)." Mostly right. The protocol's "resource fitting" covers it in principle, but the draft lists no values, so how each engine is fitted is still my choice. I expect 2 to 10 times on join-heavy TPC-H queries for PostgreSQL, and 10 to 100 times between a commit that waits for the device and one that does not, in TPC-C, YCSB, the SNB updates, and M3 to M6. Edit: an appendix frozen with the draft, one table per engine: every non-default setting, its formula with a link to the vendor's documentation, and the durability setting per class. Each value is read back from the running engine into the row, and a cell whose read-back differs is `not run`. Both durability classes for every write query. Host settings (the CPU idle-state hold, the governor, the temperature gate) are fixed numbers in the document and stored per row, because a host setting that differs between two passes is invisible otherwise. The engines I maintain run only the defaults of a tagged public release.

**4. Texts, types, indexes.** "The author wrote my engine's queries and chose its indexes, and he knows his own engines far better." Right, and the draft has no index rule and no type rule. One missing index, a float where others use a decimal, or a clumsy join is 2 to 100 times in a cell, and it is the likeliest source of a wrong `>cap`. Edit: indexes follow each suite's own rule (TPC-H limits them to primary keys, foreign keys, and date columns; to be read before freeze) and are listed per engine; a measured index choice uses validation bindings at the small size, never timed ones; a type map per engine; texts come from the suite's repositories or the vendor's published implementation where one exists, with the source cited per text; and any cell that is `err`, `wrong`, `>cap`, or over 10 times the column median gets a written harness audit (text, plan, index used, version read back) before it is published.

</details>

<details>
<summary>Threats 5 to 8, in full</summary>

**5. Roster and coverage.** "You left out the specialist that wins this column, and you print `n/e` rows and a coverage count that only a multi-model engine scores well on." Right that no roster rule is written. Coverage per engine is a summary score in practice, although rule 5 says there is none. This decides who is bold, so it changes a ranking, not a percentage. Edit: a roster rule before freeze (per data kind: the suite's reference implementations, engines by a dated public criterion, and every engine whose documentation claims that model). An engine is on a lane only if its documentation claims the model, `n/e` rows are for those engines only, and coverage is printed per lane and never summed across lanes.

**6. Censoring.** "Whether my engine gets a number or `>budget` depends on how fast the others are, the author's included, and the mark hides whether I was 4 or 400 times slower." Right. C2 takes the median over all engines, so a fast engine that joins later tightens every budget. Edit: budgets come from a pilot on the frozen roster, leave the arms I maintain out of the median, and do not change when an engine joins. A `>budget` cell prints what was measured (iterations done and their median) as a lower bound. C3 applies to the cell cap only, and a maintainer may ask for the large cell to be run.

**7. The engines I maintain.** "HumemDB is built by the person who wrote the memory lane, with the queries in view, and its analytics run on DuckDB, which is one of the two reference implementations." Right on all three. The selection was fixed without HumemDB in mind, but the engine is developed afterwards with the list visible. N7 stays dropped, so what has to carry this is procedure. Edit: a section "Engines I maintain" with these rules. One issue per engine before the runs, with its configuration, schema, indexes, and texts, inviting its maintainers to correct them in a fixed window, and a log of what changed; the same review for ArcadeDB and HumemDB by someone outside, if anyone accepts. Failing cells go to the maintainer with logs before publication, with the same window I give myself to fix my own engines. HumemDB joins every lane its documentation claims, is not withdrawn from a lane after its first run, and its rows are published at the first landing after they are measured, whatever they show (`n/e`, `wrong`, and `>cap` included). A fix is a new version and a full rerun of its cells, and the old rows stay in the archive. DuckDB does not count as an independent reference for HumemDB. The harness, every text, every configuration, and the raw per-execution files ship with the release.

**8. Statistics.** "n = 3 with no interval, a bold winner in each of about 170 query columns at two sizes, and no rule for a difference: many bold cells will be noise." Right. Edit: a rule written now. Two engines differ in a column only if their three runs do not overlap and the ratio of medians is at least 1.3; every engine that does not differ from the best is bold; each cell prints its range over the runs; a claim in prose under 2 times needs n of 5 or more, under 1.3 times n of 10 or more with an interval, or it is not made; and prose claims are generated from the rows by script. The same rule binds the paper, the README, and any talk, so that no summary appears there that the page refuses.

</details>

<details>
<summary>Threats 9 to 12, in full</summary>

**9. One host.** "My engine's cells ran in a hot hour, or weeks after the others, and the versions were months old at publication." Right as a risk. The 2026 protocol has a temperature gate and compares only inside one pass (it records one cell that took about 1.6 times its October CPU time in a November run), but the draft carries neither, and it has no run-order rule. About 170 query columns in 12 data kinds, two sizes, three repetitions, and caps of 2 and 6 hours is weeks to months alone on one host. Edit: each repetition is one block, and engine order inside a block is shuffled with a published seed; the canary cells already decided get a drift band that invalidates a block; kernel, microcode, and firmware are frozen for the pass and read back; versions are pinned at a stated date and read back into every row; an engine update reruns all of that engine's cells and never mixes versions in one table. One line under every table says the large size fits in memory on this host, so nothing here measures larger-than-memory behaviour.

**10. Answer checks.** "PostgreSQL and DuckDB agreeing is weak evidence, the BEIR match check accepts any document that shares one term with the query, and twelve memory queries have no check." Right. `PROTOCOL.md` section 2 already says that engines sharing a SQL dialect can agree on a shared defect. Stop words alone change posting-list lengths by 2 to 10 times, so BM25 under each engine's own analyzer is not one workload. Edit: each reference text is first checked at SF1 against the suite's own answer set, and a third implementation in another language family confirms the large size where one exists. For BEIR, one analyzer specification (case, a named stop list or none, a named stemmer or none), `k1` and `b` recorded, and a check that compares the top 10 with a reference BM25 under that specification at a stated overlap. My comment of 2026-11-22 above already asked for the same analyzer settings across engines; the draft says "the engine's declared analyzer".

**11. Memory lane inputs.** "Five frameworks picked by the author, a threshold set after seeing that only two expand a graph, and a script that files 143 call sites under `other`, 101 of them Letta's." Partly right. The threshold is disclosed and decided, and it stays. Not written: why these five, and what the unparsed share hides (`other` is larger than any class). Five of the 16 candidates exist only at threshold two (M8, M9, X5, X6, X7). Edit: write the inclusion rule for the frameworks as a dated public criterion and show that the five follow from it; mark the five rows in the table and print coverage with and without them; classify a published sample of `other` by hand, or print the unparsed share per framework beside the counts.

**12. Data.** "I cannot rerun the lane: the download moved, or my company may not use the non-commercial data." Right as a risk, and the decision (kept, credited, never re-hosted) stays. Edit: the release lists for every file its source URL, retrieval date, SHA-256, size, and licence; if a source disappears, the lane's cells become `not run` with the reason, never a silent mirror; lanes on non-commercial data are marked on the page. Before the roster freezes, I would also read each engine's licence for a clause on publishing benchmark results.

</details>

**Plain contradictions, fixed in #252** (no decision and no number changes there):

- "every suite at a small and a large size" against the filtered and out-of-distribution tracks, which have one size, and against ANN-Benchmarks and BEIR, where small and large are different datasets; C3 cannot apply across different datasets.
- PostgreSQL and DuckDB "both run the suite's SQL text": TSBS generates text for neither.
- The overview says all 16 memory queries are checked exactly; the section defines a check for four.
- C4's list of vector queries leaves out X3 and X4.
- `not reached` is an eighth outcome beside the seven of rule 5, and a recall of 0.93 to 0.95 is below the "at least 0.95" target but printed (now open decision 11).
- C5 cites the decision of 2026-11-23 without its canary cells.

**Still inconsistent, and needing a decision, so not in #252:**

- The draft does not say on which host or when each size runs. Decided already: no rows this year, only small sizes until the new host arrives in February 2027, and one host for all of 2027. C5 should name that.
- M7 takes depth 60 from mem0's formula with a limit of 10, while M1 lists mem0's own default as 20, which gives 80.
- YCSB "load once": as I remember the YCSB wiki, the data is reloaded before workload E. I could not read the wiki today, so this is unverified, like the draft's own note.
- "Two independent implementations" against the protocol's own caution about engines that share a SQL dialect (threat 10).

**The three changes I would make first:**

1. Split every table by deployment class and name the ranked arm per engine and class, with the null-operation row (threat 1). Without it the tables with point operations rank the round trip, and they rank it in favour of the engines I maintain.
2. Add "What a cell measures" and the per-engine configuration appendix with read-back (threats 2 and 3). These are the choices that can still move a number after the data is seen.
3. Add the section "Engines I maintain" with the review issue per engine and the difference rule (threats 7 and 8). It says in advance what is published when HumemDB loses, and what counts as losing.
