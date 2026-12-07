REMOVE WHEN: the candidates are filed or dropped.

# SQL differential hunt, 2026-10-17 (ArcadeDB main 8bebc13f6b, 26.11.1-SNAPSHOT, embedded, vs DuckDB and SQLite)

Folder: `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/sql-diff-20261017/`. Nothing filed, nothing committed.
Rerun: `./rerun.sh` (cores 12-15, nice 10, scratch in `~/build-scratch/sql-diff/`; the steps were each run, the script itself was not run end to end; about 45 min). One repro: `./repro.sh repro/CANDIDATE_h_not_in_subquery_null.json 2`. All repros again: `taskset -c 12-15 nice -n 10 uv run --no-project --with duckdb python -I recheck.py repro` (last run `log/recheck.log`: 49 of 49 stable over 2 runs, 48 CANDIDATE + 1 NOTE).
Inspect: `show.py out/main <id|CLASS|template> [N]`, `brief.py`, `tags.py out/main CANDIDATE`, `showrepro.py repro/*.json`.

## Method
- Data (identical in all three engines): `T` (id, i INTEGER, l LONG, d DOUBLE, s STRING, b BOOLEAN, g INTEGER) and `U` (id, k, v, w). Nulls in every column (8-15 percent), duplicates, negatives, zero, ints at +-2^31, longs at 2^53, 2^53+1, 2^62, +-(2^63-1), strings: empty, spaces, case variants, leading/trailing spaces, accents, `ß`, `İ`, CJK, emoji (supplementary plane), fullwidth `Ａ`, `% _ ? \`, digit strings. Doubles are binary fractions, so sums are exact and summation order cannot differ. DuckDB `i`,`g` are INTEGER (32 bit like ArcadeDB), SQLite is 64 bit.
- ArcadeDB runs every query on 7 database states: typed (declared properties, no index), idx (NOTUNIQUE index on every column, UNIQUE on id, created before load), idxpost (indexes created after load), bk4 (4 buckets, no index), bk4idx (4 buckets + indexes), idxchurn (indexes; every row first stored with another row's values, then updated, 400 junk rows added then deleted), schemaless (no declared properties). Compared with each other (INDEX-SELF) and with the oracles. EXPLAIN confirmed the index is used (`FETCH FROM INDEX`, `MIN FROM INDEX`, `CALCULATE USERTYPE SIZE`).
- Queries: seeded generator (`gen_queries.py`, 28 templates: WHERE atoms with = <> < <= > >= IS NULL IN/NOT IN (with and without null) BETWEEN LIKE (prefix, suffix, infix, `?`, `_`), AND/OR/NOT depth 3, arithmetic, count(*)/count(col)/count(DISTINCT)/sum/avg/min/max with and without GROUP BY, HAVING emulated through `FROM (SELECT .. GROUP BY ..) WHERE`, ORDER BY with tie-break + SKIP/LIMIT, DISTINCT, CASE, coalesce, abs, string methods, `IN (SELECT ..)`, `FROM (SELECT ..)`, LIMIT inside a subquery) with a template `idx_focus` that puts 1-2 atoms on one column and picks ids / count / min,max / DISTINCT / GROUP BY / ORDER BY LIMIT; plus `gen_extra.py` (586 fixed optimizer-shortcut shapes: plain min/max/count per column, GROUP BY / DISTINCT per column, id lookups and ranges, OR-unions of two indexed columns). NULL order: ASC nulls first, DESC nulls last in all three (DuckDB set with `default_null_order`).
- Compare (`compare.py`): canonical multisets (rows sorted), ordered only with a unique tie-break; integers exact, floats rel 1e-9 / abs 1e-9, int vs float by value, null equals null, bool equals 0/1. Classes: INDEX-SELF (any index/bucket/churn state differs from typed), CANDIDATE (DuckDB == SQLite, ArcadeDB differs or errors), NOTE (oracles differ, or one oracle errors), UNSUP (ArcadeDB parse error), AGREE, SKIP (over 20,000 rows).

## Counts (5 data sets, 21,172 queries, each on 7 ArcadeDB states)
| set | queries | AGREE | CANDIDATE | NOTE | INDEX-SELF | SKIP |
| main (3000 rows) | 9000 | 8276 | 267 | 457 | 0 | 0 |
| big (30,000 rows) | 5000 | 4264 | 150 | 199 | 0 | 387 |
| edge (40 rows, i and d all NULL, U empty) | 2500 | 2458 | 32 | 10 | 0 | 0 |
| dup (12,000 rows, 2-6 distinct values) | 3500 | 3405 | 72 | 23 | 0 | 0 |
| extra (fixed shortcut shapes, 3000 / 30,000 rows) | 586 + 586 | 586 + 583 | 0 | 0 | 0 | 0 + 3 |
| total | 21,172 | 19,572 | 521 | 689 | 0 | 390 |
UNSUP 0 (the generator only emits syntax found to parse). ArcadeDB errors (64 in main) are long/int overflow only; they are CANDIDATE group 6 or NOTEs.
Tags of the 521 CANDIDATEs (regex on the query, then every tag minimized to a one-row case): NOT LIKE 182, utf16 string methods 154, NOT IN subquery 124, NULL arithmetic 51, long overflow 5, Unicode case mapping 5.

## Distinct CANDIDATE groups (DuckDB == SQLite != ArcadeDB; all 7 states give the same wrong answer, so none is index-related)
1. NOT LIKE / NOT (x LIKE p) is true for NULL: `SELECT count(*) FROM T WHERE NOT (s LIKE 'a%')` with s NULL: ArcadeDB 1, oracles 0 (`repro/CANDIDATE_h_not_like_null.json`, `CANDIDATE_q00862.json`). Already known from `like-matcher-20261014` (two-valued logic); `s NOT IN ('a')` and `NOT (s = 'a')` handle NULL correctly.
2. `x NOT IN (SELECT k FROM U)` ignores a NULL in the subquery result: T.i = 3, U.k = {null, 4}: ArcadeDB 1, oracles 0 (`CANDIDATE_h_not_in_subquery_null.json`, `q00140`, `q00832`). A NULL in the subquery is dropped; `NOT IN [3, null]` literal lists and a NULL on the left side are right.
3. NULL is 0 in `+`, `-` and unary minus: `-i`, `1 - i`, `i + 1`, `l - 1`, `d + i` (with d NULL) with i NULL give 0, 1, 1, -1, i; oracles NULL. `*`, `%`, `/` and `i + i` are NULL. So `WHERE (i - 4) < 6` keeps NULL rows: ArcadeDB 1, oracles 0 (`CANDIDATE_h_null_minus.json`, `q06726`, `q05081`, `q04340`, `q02523`).
4. `s.length()` of NULL is 0 (oracles NULL), so `s.length() = 0` matches NULL rows (`CANDIDATE_h_null_length.json`).
5. String methods use UTF-16 units: `'a😀'.length()` is 3 (oracles 2), `s.left(2)` / `s.substring(0,2)` cut the surrogate pair and return a lone surrogate (`a<U+D83D>`), and `s.substring(0,1) = '?'` is true for '😀' (the lone surrogate compares equal to '?': probably a lossy conversion) (`CANDIDATE_q01057.json`, `q01567`, `q01936`, `q08045`).
6. `l + 1` with l = 2^63-1 raises `ArithmeticErrorException: long overflow` (also `l * 2`, `sum(l + 1)`); DuckDB widens (9223372036854775808), SQLite goes to REAL. Arguably correct (`CANDIDATE_q00410.json`, `q01826`).
7. Full Unicode case mapping (`'ß'.toUpperCase()` = `SS`, `'İ'.toLowerCase()` = `i̇`): differs from both oracles when they leave the character alone (5 CANDIDATEs; `repro` `NOTE_h_case_mapping.json` is the three-way NOTE form).

## INDEX-SELF groups
None. Across 21,172 queries and 6 non-typed states (single column LSM indexes before/after load, 4 buckets with and without indexes, update/delete churn) the answer never differed from the typed no-index answer, including `count(*)` with and without GROUP BY, min/max on indexed columns, `IS NULL` (index default null strategy is SKIP), IN lists, BETWEEN, LIKE prefixes, ORDER BY + SKIP/LIMIT, DISTINCT, OR-unions of two indexed columns, id ranges at 30,000 rows.

## NOTE groups (oracles differ, or one oracle errors; 689)
- DuckDB INTEGER overflow errors (`i * i`, `i + 2147483647`, `abs(-2147483648)`) where SQLite and ArcadeDB answer (ArcadeDB promotes to long except `abs`): about 490 of the NOTEs. `abs(i)` with i = -2147483648 raises `integer overflow` on the declared INTEGER property but answers 2147483648 schemaless: the only typed vs schemaless difference (17 queries in main, 9 in big, all `abs(i)`).
- `d % 2` on doubles: SQLite truncates to integer, ArcadeDB equals DuckDB. `i / 2`: ArcadeDB returns an integer when exact else a double (equals DuckDB by value, SQLite truncates). `toUpperCase/toLowerCase` of non-ASCII: all three differ (`ß`, `İ`). `sum(i * i)` over long range: ArcadeDB answers a larger-than-long number, both oracles overflow.

## Skipped (ArcadeDB lacks the form, recorded by probe, `out/probe*.txt`)
`HAVING` (parse error: emulated with a subquery), `OFFSET` (uses `SKIP`), SQL functions `upper() lower() length() trim() substring() round() if()` (methods `s.toUpperCase()` etc. used), bare boolean `WHERE b` / `NOT b` (`b = true` used), `i.abs()`, general JOIN (not tested), `ILIKE` (SQLite has none), `NULLS FIRST/LAST`. Not covered: updates as queries, composite or full-text indexes, parameters, LIST/MAP columns, transactions.

## Files
`gen_data.py gen_data_edge.py gen_queries.py gen_extra.py` (data, queries) | `src/Sql.java arc.sh` (ArcadeDB runner, `run` and `serve` modes, docker eclipse-temurin:25-jdk, cores 12-15, 6 GB) | `run_oracles.py` | `compare.py` | `run_all.sh` | `minimize.py` (ddmin on rows + WHERE parts / ORDER BY / select items) `mkrepro.py recheck.py repro.py repro.sh` | `out/*.class.jsonl` per-query class, `out/*.{arct,arci,arcp,arcb,arcx,arcc,arcs,duck,lite}.jsonl` raw answers | `repro/*.json` (data rows, both SQL texts, every engine's answer from 2 ArcadeDB runs with Java classes) | `log/arcadedb.log.*` are ArcadeDB's own logs.
