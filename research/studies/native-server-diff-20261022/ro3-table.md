| statement sent to POST /api/v1/query | native status | JVM status | state after on native | state after on JVM |
|---|---|---|---|---|
| `PROFILE UPDATE T SET a = 107 WHERE a = 2` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `PROFILE DELETE FROM T WHERE a = 2` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `PROFILE CREATE VERTEX T SET a = 108` | 200  | 400 QueryNotIdempotentException | 3 rows/sum 111, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `PROFILE CREATE VERTEX TYPE PV` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `PROFILE DROP TYPE D9` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `EXPLAIN INSERT INTO T SET a = 109` | 200  | 200  | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `EXPLAIN UPDATE T SET a = 109` | 200  | 200  | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (UPDATE T SET a = 11 WHERE a = 1)` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (UPDATE T SET a = 11 WHERE a = 1 RETURN AFTER)` | 400 CommandSQLParsingException | 400 CommandSQLParsingException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (DELETE FROM T WHERE a = 1)` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (DELETE FROM T WHERE a = 1 RETURN BEFORE)` | 400 CommandSQLParsingException | 400 CommandSQLParsingException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (TRUNCATE TYPE T UNSAFE)` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (CREATE VERTEX T SET a = 110)` | 200  | 400 QueryNotIdempotentException | 3 rows/sum 113, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (CREATE EDGE E FROM (SELECT FROM T WHERE a = 1) TO (SELECT FROM T WHERE a = 2))` | 500 TransactionException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 2 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (DROP TYPE D9)` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (CREATE DOCUMENT TYPE D11)` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (ALTER TYPE T CUSTOM x = 1)` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (CREATE INDEX ON T (a) NOTUNIQUE)` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM (INSERT INTO T SET a = 111 RETURN a)` | 200  | 400 QueryNotIdempotentException | 3 rows/sum 114, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT expand((UPDATE T SET a = 11 WHERE a = 1))` | 500 UnsupportedOperationException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM T WHERE a IN (SELECT a FROM (UPDATE T SET a = 12 WHERE a = 2 RETURN AFTER a))` | 400 CommandSQLParsingException | 400 CommandSQLParsingException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT (DELETE FROM T WHERE a = 2) AS r FROM T LIMIT 1` | 500 UnsupportedOperationException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT (UPDATE T SET a = 13 WHERE a = 2) AS r FROM T LIMIT 1` | 500 UnsupportedOperationException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT (CREATE VERTEX T SET a = 112) AS r FROM T LIMIT 1` | 500 UnsupportedOperationException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT (CREATE DOCUMENT TYPE D12) AS r FROM T LIMIT 1` | 500 UnsupportedOperationException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT (DROP TYPE D9) AS r FROM T LIMIT 1` | 500 UnsupportedOperationException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT (TRUNCATE TYPE T UNSAFE) AS r FROM T LIMIT 1` | 500 UnsupportedOperationException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT (CREATE EDGE E FROM (SELECT FROM T WHERE a = 1) TO (SELECT FROM T WHERE a = 2)) AS r FROM T LIMIT 1` | 500 UnsupportedOperationException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT (UPDATE T SET a = 14 UPSERT WHERE a = 77) AS r FROM T LIMIT 1` | 500 UnsupportedOperationException | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM T WHERE a = 1 AND (SELECT count(*) FROM (DELETE FROM T WHERE a = 2)) >= 0` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM T WHERE a = 1 AND (SELECT count(*) FROM (UPDATE T SET a = 15 WHERE a = 2)) >= 0` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM T WHERE a = 1 AND (SELECT count(*) FROM (DROP TYPE D9)) >= 0` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
| `SELECT FROM T WHERE a = 1 AND (SELECT count(*) FROM (CREATE DOCUMENT TYPE D13)) >= 0` | 200  | 400 QueryNotIdempotentException | 2 rows/sum 3, types 4, idx 0, edges 1 | 2 rows/sum 3, types 4, idx 0, edges 1 |
