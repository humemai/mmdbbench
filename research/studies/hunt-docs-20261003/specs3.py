from mkdraft import *
import json
LEX = 'engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLLexer.g4'
PAR = 'engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLParser.g4'
made = []

# 15 --------------------------------------------------------------- trigger multi-line strings
n, u, q = quote('reference/sql/sql-triggers.adoc', r"^EXECUTE SQL 'INSERT INTO AuditLog SET action = \"user_created\",", 3)
nb, ub, qb = quote('reference/sql/sql-custom-functions.adoc', r'a literal line break inside the quotes is not allowed', 1)
ln_, _t, lu = el(LEX, r"SQUOTE \( STRING_ESCAPE_SEQ")
made.append(build(15, 'trigger-examples-multiline-string', 'Docs: 18 trigger examples write a SQL string literal across several lines, which the lexer rejects', dict(
 intro=['The trigger pages write the body of `EXECUTE SQL` and `EXECUTE JAVASCRIPT` as a single quoted string that spans several lines. The lexer does not allow a line break inside a quoted string, so the `CREATE TRIGGER` statement fails with `token recognition error`. This holds for 14 examples of the triggers page and 4 of the trigger DDL page (the code blocks that start at these lines: sql-triggers.adoc 73, 101, 119, 165, 177, 200, 226, 241, 422, 435, 457, 470, 489, 609 and sql-triggers-ddl.adoc 64, 76, 86, 107). The same body written on one line is accepted (fourth statement of the output). The user functions page states the rule for DEFINE FUNCTION and tells the reader to use `\\n` instead; the trigger pages do not.',
        'I found the 18 by running every SQL code block of the two pages; the saved run is not the repro below, which has the first example only.'],
 quotes=['The first example ([sql-triggers.adoc line %d](%s)):' % (n, u), q, 'The user functions page ([sql-custom-functions.adoc line %d](%s)):' % (nb, ub), qb],
 cause=['The string literal rule excludes `\\r` and `\\n` in both quote styles ([line %d](%s)).' % (ln_, lu)],
 expected=['The trigger examples should write the body on one line, or with `\\n` escapes as the user functions page says, or the lexer should accept line breaks inside a string literal. I think the lexer rule is deliberate (the user functions page documents it), so the trigger pages need the change.'],
 related=['No issue found for the trigger examples.']), 'TriggerMultilineString'))

# 16 --------------------------------------------------------------- match examples
n1, u1, q1 = quote('reference/sql/sql-match.adoc', r'^\t\t\twhere: \(\$matched\.person != \$currentMatch\) while: \(\$depth < 6\)\}', 1)
n2, u2, q2 = quote('reference/sql/sql-match.adoc', r'^          \{as: friend, while: \(\$depth < 2\) where: \(\$depth > 0\)\}', 1)
n3, u3, q3 = quote('reference/sql/sql-match.adoc', r'^          \{as: ancestor, while: \(true\) where:', 1)
n4, u4, q4 = quote('reference/sql/sql-match.adoc', r"^ArcadeDB> SELECT FROM \(SELECT BOTH\('Friend'\) FROM Person WHERE name", 2)
made.append(build(16, 'match-examples-missing-comma-and-operator', 'Docs: four MATCH page examples are syntax errors (`where:` followed by `while:` without a comma, and `WHERE name \'John\'` without `=`)', dict(
 intro=['Three examples on the MATCH page list the `where:` and `while:` properties of a node filter with no comma between them, and one example writes `WHERE name \'John\'` with no operator. All four are syntax errors. With the comma added, the filter parses (second statement of each pair in the output).'],
 quotes=['[Line %d](%s):' % (n1, u1), q1, '[Line %d](%s):' % (n2, u2), q2, '[Line %d](%s):' % (n3, u3), q3, '[Line %d](%s):' % (n4, u4), q4],
 cause=['A MATCH node filter is `{prop: value, prop: value, ...}` and the properties are comma separated, so a missing comma is a syntax error.'],
 expected=['Add the comma in the three filters and `=` in the fourth example.'],
 related=['The `//is allowed` examples of the same page are in the separate report about `//` comments.']), 'MatchDocExamples',
 extra_after_output='The statement that ends in `RETURN a, b  //is allowed` fails because of the `//` comment and the one after it is the same statement without the comment, which parses. The `-->-->` form is rejected, as the page says it should be.'))

# 17 --------------------------------------------------------------- index forms
a_n, a_u, a_q = quote('how-to/operations/performance-tuning.adoc', r'^CREATE INDEX ON Session \(token\) UNIQUE HASH', 1)
b_n, b_u, b_q = quote('how-to/operations/performance-tuning.adoc', r'^CREATE INDEX ON Order \(customerId, orderDate\)', 1)
c_n, c_u, c_q = quote('reference/cypher/cypher-tutorial.adoc', r'^CREATE INDEX ON Person \(name\)', 1)
d_n, d_u, d_q = quote('reference/sql/sql-indexes.adoc', r'^ArcadeDB> CREATE INDEX ON Movie \(actors\.name BY ITEM\) NOTUNIQUE', 1)
e_n, e_u, e_q = quote('reference/sql/sql-indexes.adoc', r'^ArcadeDB> CREATE INDEX `mostRecentRecords` UNIQUE DATE', 1)
f_n, f_u, f_q = quote('reference/sql/sql-indexes.adoc', r'^<index-type> \[<key-type>\]|^<index-type> \[<key-type>\]', 1) if False else (0, '', '')
ci_n, _t, ciu = el(PAR, r'^createIndexBody')
ct_n, _t, ctu = el('engine/src/main/java/com/arcadedb/query/sql/parser/CreateIndexStatement.java', r'Index type is required', 1)
made.append(build(17, 'index-examples-rejected', 'Docs: five CREATE INDEX examples are rejected (`UNIQUE HASH`, no index type, `actors.name BY ITEM`, a manual index with a key type)', dict(
 intro=['Five CREATE INDEX forms printed on the docs pages do not run: the performance tuning page spells the hash index `UNIQUE HASH` (the keyword is `UNIQUE_HASH`) and creates a composite index with no index type; the Cypher tutorial creates an index with no type; the SQL indexes page indexes a path (`actors.name BY ITEM`) and creates a manual index with a key type (`UNIQUE DATE`).',
        'Without a type the statement fails with `Index type is required (UNIQUE | NOTUNIQUE | FULL_TEXT | ...)`. In the output the types the statements need (`Session`, `Order` with its properties, `Movie.actors`, `Person.name`) are created first, as the pages imply.'],
 quotes=['Performance tuning ([line %d](%s) and [line %d](%s)):' % (a_n, a_u, b_n, b_u), a_q, b_q, 'Cypher tutorial ([line %d](%s), an SQL block):' % (c_n, c_u), c_q, 'SQL indexes ([line %d](%s) and [line %d](%s)):' % (d_n, d_u, e_n, e_u), d_q, e_q],
 cause=['[createIndexBody](%s): an index property is `propertyName (BY KEY|VALUE|ITEM)? (COLLATE identifier)?` (no path), the manual-index form takes an index type only (no key type), and `CreateIndexStatement` [requires a type](%s).' % (ciu, ctu)],
 expected=['The pages should use `UNIQUE_HASH`, name an index type (`NOTUNIQUE`) in the two composite/plain examples, and drop the path and key-type forms (or the engine should support them). For `actors.name BY ITEM` the page says it indexes "the `actors.name` list of embedded document (or map) property"; if that is a supported feature the parser does not accept it.'],
 related=['No issue found for these forms.']), 'IndexDocExamples'))

# 18 --------------------------------------------------------------- hash null strategy
n, u, q = quote('concepts/indexes.adoc', r'^Two modes are available: `UNIQUE_HASH`', 1)
l1, _t, lu1 = el('engine/src/main/java/com/arcadedb/index/lsm/LSMTreeIndexAbstract.java', r'cannot be NULL')
h1, _t, hu1 = el('engine/src/main/java/com/arcadedb/index/hash/HashIndexBucket.java', r'LSMTreeIndexAbstract\.NULL_STRATEGY nullStrategy;')
made.append(build(18, 'hash-index-null-strategy-error', 'A HASH index accepts NULL_STRATEGY ERROR and then stores null and missing keys without an error', dict(
 intro=['The indexes page says a hash index supports the same null strategies as an LSM index (SKIP, ERROR, INDEX). With `NULL_STRATEGY ERROR`, an LSM index fails the commit of a record whose indexed property is null or missing; a `NOTUNIQUE_HASH` or `UNIQUE_HASH` index created the same way accepts both records. The CREATE INDEX statement itself is accepted. In the output, inserting two records into `L` (LSM) fails twice and inserting the same two into `H` (hash) succeeds; `U` shows the same with `UNIQUE_HASH`.'],
 quotes=['The page ([indexes.adoc line %d](%s)):' % (n, u), q],
 cause=['The LSM index enforces the strategy [at commit](%s) ("Indexed key ... cannot be NULL"). The hash index keeps the strategy as a [field of its bucket](%s) and writes it to its metadata page; a search of the hash index package for `nullStrategy` finds only that storage, getters and setters, and (de)serialization, no check on insert.' % (lu1, hu1)],
 expected=['A HASH index created with NULL_STRATEGY ERROR should reject null and missing keys as an LSM index does (or the statement should be refused for a hash index and the page corrected). I think the engine is wrong, since the page promises the behavior.'],
 related=['No issue found about hash indexes and null strategies. #4475 (closed) is about FULL_TEXT reporting ERROR through getNullStrategy().']), 'HashNullStrategy',
 extra_after_output='I did not run NULL_STRATEGY INDEX or SKIP on a hash index in the saved output; the claim is only about ERROR.'))

# 19 --------------------------------------------------------------- alter type bucket id
n, u, q = quote('reference/sql/sql-types.adoc', r'^ArcadeDB> ALTER TYPE Account BUCKET -34', 1)
n2, u2, q2 = quote('reference/sql/sql-types.adoc', r'^\| `BUCKET` \| Identifier or Integer', 1)
n3, u3, q3 = quote('how-to/operations/performance-tuning.adoc', r'^ALTER TYPE HighWriteType BUCKET \+4', 1)
n4, u4, q4 = quote('how-to/operations/performance-tuning.adoc', r'^ALTER TYPE LookupTable BUCKET -2', 1)
_, _t, au = el(PAR, r'^alterTypeItem')
bl, _t, bu = el(PAR, r'\| BUCKET \(\(PLUS \| MINUS\) identifier\)\+')
made.append(build(19, 'alter-type-bucket-with-a-number', 'Docs: ALTER TYPE ... BUCKET -34, BUCKET +4 and BUCKET -2 are syntax errors; only bucket names are accepted', dict(
 intro=['The types page removes a bucket "with the ID 34" with `ALTER TYPE Account BUCKET -34` and says the attribute value is "Identifier or Integer". The performance tuning page says `ALTER TYPE HighWriteType BUCKET +4` increases the bucket count and `ALTER TYPE LookupTable BUCKET -2` reduces it. A number after `+` or `-` is a syntax error. A name works (`BUCKET +account2` adds the bucket `account2` and `BUCKET -account2` removes it; see the output).'],
 quotes=['Types page ([line %d](%s) and [line %d](%s)):' % (n, u, n2, u2), q, q2, 'Performance tuning ([line %d](%s) and [line %d](%s)):' % (n3, u3, n4, u4), q3, q4],
 cause=['The [ALTER TYPE item](%s) is `BUCKET ((PLUS | MINUS) identifier)+` and an integer literal is not an identifier.' % bu],
 expected=['Either numeric bucket ids should be accepted as documented (and a count form `+4` would be a new feature the tuning page implies), or the pages should show bucket names, and the tuning page should say how to add buckets by name.'],
 related=['No issue found.']), 'AlterTypeBucketId'))

# 20 --------------------------------------------------------------- numbers
a1, au1, aq1 = quote('reference/sql-syntax.adoc', r'^The instantiation of BigDecimal can be done explicitly', 1)
a2, au2, aq2 = quote('reference/sql-syntax.adoc', r'^Use the `bigDecimal\(<number>\)` function', 1)
b1, bu1, bq1 = quote('reference/sql-syntax.adoc', r'then the result is `NULL`', 1)
c1, cu1, cq1 = quote('reference/sql-syntax.adoc', r'^the overflow follows Java rules', 1)
made.append(build(20, 'sql-syntax-bigdecimal-and-overflow', 'Docs: sql-syntax.adoc names a bigDecimal() function that does not exist and misdescribes number overflow', dict(
 intro=['Three statements of the SQL syntax page do not match the engine. (1) The page says to create a BigDecimal with `bigDecimal(124.4)` or `bigDecimal("124.4")`; there is no such function (`Unknown function name \'bigDecimal\'`). `\'124.4\'.asDecimal()` works. (2) A literal beyond the Long range is documented as evaluating to NULL; it is a parsing error, `Invalid integer`. (3) "The overflow follows Java rules": `2147483647 + 1` returns 2147483648 (promoted to long, where Java int arithmetic wraps) and `9223372036854775807 + 1` throws `ArithmeticErrorException: long overflow` (where Java wraps).'],
 quotes=['[Line %d](%s) (also [line %d](%s) and a third mention):' % (a1, au1, a2, au2), aq1, aq2, '[Line %d](%s):' % (b1, bu1), bq1, '[Line %d](%s):' % (c1, cu1), cq1],
 cause=['No function of that name is registered. I did not look at the arithmetic code; the behavior (promote, then raise) is what the page text should describe.'],
 expected=['The page should name an existing way to build a DECIMAL (`.asDecimal()`), say that a literal outside the Long range is an error, and describe the int-to-long promotion and the long overflow exception.'],
 related=['#8974 (open) is about sum() and avg() over LONG values wrapping on overflow, a different path; #9052 (open) is about hexadecimal and octal literals on the same page.']), 'SqlSyntaxNumbers'))

# 21 --------------------------------------------------------------- date_format
n, u, q = quote('reference/sql/sql-custom-functions.adoc', r"^DEFINE FUNCTION utils\.currentYear", 2)
made.append(build(21, 'custom-function-example-date-format', 'Docs: the utils.currentYear example of the user functions page calls date_format(), which does not exist', dict(
 intro=['The last SQL example of the user functions page defines a function whose body calls `date_format(sysdate(), "yyyy")`. The DEFINE FUNCTION succeeds and the call fails with `Unknown function name \'date_format\'`. `sysdate().format(\'yyyy\')` and `format(\'%tY\', sysdate())` return the year.'],
 quotes=['The page ([sql-custom-functions.adoc line %d](%s)):' % (n, u), q],
 cause=['There is no `date_format` SQL function.'],
 expected=['The example should use `sysdate().format(\'yyyy\')` (or another function that exists).'],
 related=['No issue found.']), 'CustomFunctionDocs'))

# 22 --------------------------------------------------------------- cypher bridge
n, u, q = quote('reference/cypher/cypher-expressions.adoc', r"^ArcadeDB's OpenCypher implementation includes a bridge to all ArcadeDB SQL functions", 1)
nb, ub, qb = quote('reference/cypher/cypher-expressions.adoc', r'^RETURN pow\(2, 8\) AS result', 1)
nc, uc, qc = quote('reference/cypher/cypher-expressions.adoc', r'^RETURN distance\(point\(0, 0\), point\(3, 4\)\)', 1)
sp, _t, spu = el('engine/src/main/java/com/arcadedb/query/opencypher/executor/CypherFunctionFactory.java', r'SQL_PREFIX = "sql\."')
sp2, _t, spu2 = el('engine/src/main/java/com/arcadedb/query/opencypher/executor/CypherFunctionFactory.java', r'functionName\.startsWith\(SQL_PREFIX\)', 1)
made.append(build(22, 'cypher-sql-function-bridge-examples', 'Docs: the openCypher "SQL Function Bridge" examples pow() and distance(point(0, 0), point(3, 4)) do not work as shown', dict(
 intro=['The expressions page says openCypher "includes a bridge to all ArcadeDB SQL functions" and shows `RETURN pow(2, 8)` (returns 256). `pow` is an SQL function, but openCypher answers `UnknownFunction: Unknown function \'pow\'`. Of the SQL functions I tried unprefixed from openCypher, `uuid`, `ifnull` and `sysdate` fail the same way, while `sqrt`, `date` and `distance` work; `sql.pow(2, 8)` works (the engine reads a `sql.` prefix).',
        'The next example, `RETURN distance(point(0, 0), point(3, 4))`, is documented to return 5.0. It returns 555811.9416947138, also when the points are written `point({x: 0, y: 0})`, which the table on the same page lists as cartesian points. `point(0, 0)` returns a point with `crs` WGS-84 (second to last statement of the output), so the number is consistent with a geodesic distance in meters.'],
 quotes=['The page ([cypher-expressions.adoc line %d](%s)):' % (n, u), q, 'and ([line %d](%s) and [line %d](%s)):' % (nb, ub, nc, uc), qb, qc],
 cause=['The Cypher function factory resolves an SQL function only [with the `sql.` prefix](%s) ([use](%s)) or through its own mapping of Cypher names.' % (spu, spu2)],
 expected=['The page should write `sql.pow(2, 8)` and state the prefix, and should not promise "all" SQL functions without it. The distance example should show the value the engine returns, or `distance()` should honor the cartesian crs the page describes for `point({x, y})`.'],
 related=['No issue found.']), 'CypherSqlBridge',
 extra_after_output='On 26.9.1 the `point({x: 1, y: 2})` result has no `srid` key (see the differing lines); main matches the table of the page.'))

# 23 --------------------------------------------------------------- cypher explain comment
n, u, q = quote('reference/cypher/cypher-clauses.adoc', r'^// Show execution plan for a simple query', 2)
n2, u2, q2 = quote('reference/cypher/cypher-clauses.adoc', r'^// Profile a simple query', 2)
en, _t, eu = el('engine/src/main/java/com/arcadedb/query/opencypher/query/OpenCypherQueryEngine.java', r'upperQuery\.startsWith\("EXPLAIN "\)', 1)
made.append(build(23, 'cypher-explain-profile-after-a-comment', 'openCypher EXPLAIN and PROFILE are not recognized after a leading comment, which is how the documentation writes them', dict(
 intro=['The clauses page shows `EXPLAIN` and `PROFILE` examples that start with a `//` comment line. With the comment, the statement fails with `extraneous input \'EXPLAIN\'`; without it, `EXPLAIN MATCH ...` returns the plan and `PROFILE MATCH ...` the rows. A `/* */` comment before EXPLAIN fails the same way. Six examples on the page are written that way (three EXPLAIN and three PROFILE). A leading comment before a plain `MATCH` is accepted (last statement of the output).'],
 quotes=['The page ([cypher-clauses.adoc line %d](%s) and [line %d](%s)):' % (n, u, n2, u2), q, q2],
 cause=['The openCypher engine looks for the prefix with [`startsWith("EXPLAIN ")`](%s) on the raw query text, before the parser skips comments.' % eu],
 expected=['A statement that starts with a comment should still be explained or profiled: strip leading comments (and whitespace) before the prefix check, or let the grammar handle EXPLAIN and PROFILE.'],
 related=['No issue found.']), 'CypherExplainComment',
))

# 24 --------------------------------------------------------------- misc syntax
n, u, q = quote('concepts/basics.adoc', r"^CREATE BUCKET 'Customer_Europe_Italy'", 1)
n2, u2, q2 = quote('how-to/data-modeling/graph-olap.adoc', r'^CREATE GRAPH ANALYTICAL VIEW social IF NOT EXISTS', 1)
bb, _t, bbu = el(PAR, r'^createBucketBody')
gb, _t, gbu = el(PAR, r'^createGraphAnalyticalViewBody')
made.append(build(24, 'create-bucket-quoted-name-and-gav-if-not-exists', 'Docs: `CREATE BUCKET \'name\'` (basics page) and `CREATE GRAPH ANALYTICAL VIEW <name> IF NOT EXISTS` (graph OLAP page) are syntax errors', dict(
 intro=['Two statements on the docs pages are rejected. The basics page creates two buckets with the name in single quotes. The graph analytical view page puts `IF NOT EXISTS` after the view name; the grammar takes it before the name (`CREATE GRAPH ANALYTICAL VIEW IF NOT EXISTS social ...` works).'],
 quotes=['[basics.adoc line %d](%s):' % (n, u), q, '[graph-olap.adoc line %d](%s):' % (n2, u2), q2],
 cause=['[createBucketBody](%s) takes an `identifier` (a quoted string is not one; backticks are), and [createGraphAnalyticalViewBody](%s) is `(IF NOT EXISTS)? viewName=identifier ...`.' % (bbu, gbu)],
 expected=['The pages should write the bucket name without quotes (or in backticks) and `IF NOT EXISTS` before the view name.'],
 related=['No issue found.']), 'MiscSyntaxDocs'))

# 25 --------------------------------------------------------------- unregistered functions
n1, u1, q1 = quote('reference/sql/sql-functions.adoc', r'^SELECT traversedEdge\(-1\) FROM', 1)
n2, u2, q2 = quote('reference/sql/sql-functions.adoc', r'^SELECT traversedElement\(-1\) FROM', 1)
n3, u3, q3 = quote('reference/sql/sql-functions.adoc', r'^SELECT traversedVertex\(-1\) FROM', 1)
n4, u4, q4 = quote('reference/sql/sql-functions.adoc', r"^SELECT vectorNeighbours\('Document\[embedding\]'", 1)
made.append(build(25, 'sql-functions-documented-but-not-registered', 'Docs: sql-functions.adoc documents traversedVertex(), traversedElement(), traversedEdge() and vectorNeighbours(), which are not registered', dict(
 intro=['Four SQL functions that have an entry (syntax and examples) on the SQL functions page are unknown to the engine: `traversedVertex`, `traversedElement`, `traversedEdge` and `vectorNeighbours`. Each call fails with `Unknown function name \'...\'`. `vectorNeighbors` (American spelling) is registered (the last statement fails only because the type is missing).',
        'I got the list by calling every function heading of the page (`SELECT `name`()`) and reading the error: these four were the only SQL functions answered with "Unknown function name". The other 102 headings are registered. Searching the engine sources at the commit below for the three traversal names finds nothing, so they are not registered under another spelling.'],
 quotes=['Examples ([line %d](%s), [line %d](%s), [line %d](%s), [line %d](%s)):' % (n1, u1, n2, u2, n3, u3, n4, u4), q1, q2, q3, q4],
 cause=['No registration for these names in the SQL function factory or the unified function registry.'],
 expected=['Either register the functions (the page describes `traversedVertex(<index> [,<items>])`, which is the OrientDB function) or remove the three entries and rename `vectorNeighbours` to `vectorNeighbors` (the page for the vector functions already uses `vector.neighbors`).'],
 related=['docs #375 (closed) is about the output shape of `vectorNeighbors()` on another page; #3816 (closed) is about filtering in vectorNeighbours. Neither is about the unregistered names.']), 'UnregisteredFunctions',
 extra_after_output='The sweep over the 106 function headings used a second small program (a loop over the heading names that runs `SELECT `name`()` and prints the ones answered with an unknown-function error); it printed exactly the four names above and is not reproduced here.'))

# 26 --------------------------------------------------------------- vector global settings
n, u, q = quote('how-to/data-modeling/vector-embeddings.adoc', r'^ALTER DATABASE `arcadedb\.vectorIndex\.storeVectorsInGraph` false', 1)
n2, u2, q2 = quote('reference/java-api/java-vectors.adoc', r'^ALTER DATABASE `arcadedb\.vectorIndex\.storeVectorsInGraph` false;', 1)
n3, u3, q3 = quote('reference/java-api/java-vectors.adoc', r'^SELECT FROM information_schema\.settings', 2)
n4, u4, q4 = quote('reference/java-api/java-vectors.adoc', r'^- \*Global setting\*: `arcadedb\.vectorIndex\.storeVectorsInGraph`', 1)
made.append(build(26, 'vector-store-vectors-in-graph-global-setting', 'Docs: the global setting arcadedb.vectorIndex.storeVectorsInGraph and the information_schema.settings query do not exist', dict(
 intro=['The vector pages document `arcadedb.vectorIndex.storeVectorsInGraph` as a global setting (one of the "global defaults" set with `ALTER DATABASE` in three examples) and tell the reader to list the settings with `SELECT FROM information_schema.settings`. The setting is not in `GlobalConfiguration` (`ALTER DATABASE` answers `Database setting ... not found`) and there is no `information_schema` type. The other four settings of the same lists (`locationCacheSize`, `graphBuildCacheSize`, `mutationsBeforeRebuild`, `inactivityRebuildTimeoutMs`) exist and `ALTER DATABASE` accepts them (first statement of the output). The settings of a database are in the `settings` array of `SELECT FROM schema:database` (the last two statements read it: the existing key is listed, `storeVectorsInGraph` is not).'],
 quotes=['[vector-embeddings.adoc line %d](%s):' % (n, u), q, '[java-vectors.adoc line %d](%s), [line %d](%s) and [line %d](%s):' % (n2, u2, n3, u3, n4, u4), q2, q3, q4],
 cause=['`ALTER DATABASE` looks the key up in the engine settings and `GlobalConfiguration` has no `vectorIndex.storeVectorsInGraph` entry. The same pages also describe `storeVectorsInGraph` as an index METADATA key; I did not test that form.'],
 expected=['The pages should drop the global `storeVectorsInGraph` line (or the engine should add the setting) and should use `SELECT FROM schema:database` to list settings.'],
 related=['The docs settings page does not list the setting either (its vectorIndex rows match the engine), so only these pages promise it. No issue found.']), 'VectorGlobalSettings',
 ))

# 27 --------------------------------------------------------------- RID typos
n, u, q = quote('reference/sql/sql-insert.adoc', r"^ArcadeDB> INSERT INTO Employee \(name, boss\) VALUES \('jack', #11:09\)", 1)
n2, u2, q2 = quote('reference/sql/sql-update.adoc', r'^ArcadeDB> UPDATE .7:0 SET gender=\'male\' RETURN AFTER @rid', 1)
made.append(build(27, 'rid-typos-in-insert-and-update-examples', 'Docs: INSERT example with the RID #11:09 and UPDATE examples written with the character U+266F instead of #', dict(
 intro=['Two typos make examples fail to parse. The INSERT page writes the record id `#11:09`, which is a syntax error (`#11:9` parses). The UPDATE page writes three RETURN examples with `♯7:0` (U+266F, the musical sharp sign) instead of `#7:0`; the lexer reports `token recognition error at: \'♯\'`.'],
 quotes=['[sql-insert.adoc line %d](%s):' % (n, u), q, '[sql-update.adoc line %d](%s) (and the two following lines):' % (n2, u2), q2],
 cause=['Plain typos in the page sources.'],
 expected=['Write `#11:9` and `#7:0`.'],
 related=['No issue found.']), 'SqlInsertRid'))

# 28 --------------------------------------------------------------- function values
n, u, q = quote('reference/extended-functions/date-math.adoc', r'^// Returns: "2024-01-15T10:30:00\+00:00"', 1)
n2, u2, q2 = quote('reference/extended-functions/text.adoc', r'^// Returns: ~0\.96', 1)
n3, u3, q3 = quote('reference/extended-functions/text.adoc', r'^-- Returns: ~0\.96', 1)
made.append(build(28, 'extended-functions-return-values', 'Docs: date.toISO8601() and text.jaroWinklerDistance() return values differ from the page', dict(
 intro=['Two documented return values do not match the engine. `date.toISO8601(1705314600000)` is documented to return `"2024-01-15T10:30:00+00:00"` and returns `"2024-01-15T10:30:00Z"`. `text.jaroWinklerDistance("hello", "helo")` is documented as `~0.96` (twice, SQL and Cypher) and returns 0.9533333333333333. The engine value is the standard Jaro-Winkler result: the Jaro similarity of the two strings is (4/5 + 4/4 + 4/4) / 3 = 0.9333, their common prefix is `hel` (3 characters), so 0.9333 + 3 * 0.1 * (1 - 0.9333) = 0.9533. Only a prefix of 4 would give 0.96.'],
 quotes=['[date-math.adoc line %d](%s):' % (n, u), q, '[text.adoc line %d](%s) and [line %d](%s):' % (n2, u2, n3, u3), q2, q3],
 cause=['The page values are wrong (the ISO form is a matter of formatting; the Jaro-Winkler value follows from the definition above).'],
 expected=['Update the page to `2024-01-15T10:30:00Z` and `~0.953`.'],
 related=['No issue found.']), 'ExtendedFunctionValues'))

# 29 --------------------------------------------------------------- ST_ names
n, u, q = quote('concepts/indexes.adoc', r'^\* `ST_Within`, `ST_Contains`, `ST_Intersects`', 1)
n2, u2, q2 = quote('how-to/migration/orientdb-importer.adoc', r'^\. Translate `ST_\*` queries to their `geo\.\*` equivalents', 1)
made.append(build(29, 'indexes-page-st-function-names', 'Docs: the indexes page names ST_Within, ST_Contains and ST_Intersects as the functions a geospatial index accelerates; they are not registered', dict(
 intro=['The geospatial index section of the indexes page (and the "at a glance" table) names `ST_Within`, `ST_Contains` and `ST_Intersects`. The engine has no such functions (`Unknown function name \'ST_Within\'`); the functions are `geo.within`, `geo.contains` and `geo.intersects` (last three statements of the output). The OrientDB importer page already says to translate `ST_*` queries to `geo.*`.'],
 quotes=['[indexes.adoc line %d](%s):' % (n, u), q, 'and [orientdb-importer.adoc line %d](%s):' % (n2, u2), q2],
 cause=['Naming only.'],
 expected=['The indexes page should name `geo.within`, `geo.contains` and `geo.intersects`.'],
 related=['No issue found.']), 'SpatialFunctionNames'))

# 30 --------------------------------------------------------------- default buckets
n, u, q = quote('reference/java-api/java-schema.adoc', r'^If not specified, the number of available cores is used', 1)
n2, u2, q2 = quote('how-to/operations/performance-tuning.adoc', r'^ArcadeDB distributes records across buckets for parallel access', 1)
n3, u3, q3 = quote('reference/sql/sql-types.adoc', r'default is taken from the `arcadedb.typeDefaultBuckets`', 1)
n4, u4, q4 = quote('concepts/basics.adoc', r'^As a default, ArcadeDB creates one bucket per type', 1)
gn, _t, gu = el('engine/src/main/java/com/arcadedb/GlobalConfiguration.java', r'TYPE_DEFAULT_BUCKETS\(')
made.append(build(30, 'default-bucket-count-per-type', 'Docs: two pages say a new type gets one bucket per CPU core; the default is one bucket', dict(
 intro=['The Java schema page says a type created without a bucket count gets "the number of available cores", and the performance tuning page says "the default number of buckets per type equals the CPU core count". The engine default is one bucket (`arcadedb.typeDefaultBuckets` is 1): on a 4 core JVM `createDocumentType`, `createVertexType`, `createEdgeType` and `CREATE DOCUMENT TYPE` each create one. The basics page and the SQL types page already say one.'],
 quotes=['Java schema page ([java-schema.adoc line %d](%s)):' % (n, u), q, 'Performance tuning ([line %d](%s)):' % (n2, u2), q2, 'The SQL types page ([sql-types.adoc line %d](%s)) and the basics page ([basics.adoc line %d](%s)) say:' % (n3, u3, n4, u4), q3, q4],
 cause=['[TYPE_DEFAULT_BUCKETS](%s) defaults to 1.' % gu],
 expected=['The two pages should say one bucket by default, and point to `arcadedb.typeDefaultBuckets` (or a bucket count argument) for more. The performance tuning example that follows (`ALTER TYPE HighWriteType BUCKET +4`, "increase the bucket count") is a separate problem.'],
 related=['No issue found.']), 'DefaultBuckets'))

# 31 --------------------------------------------------------------- java-ref-database examples
refs = []
for rx, what in ((r'^db\.async\(\)\.query\("sql", "select from User", new AsyncResultsetCallback\(\) \{', 'asynchronous query callback'),
                  (r'^  if \(age =! null && age >= 21 \)', '`age =! null`'),
                  (r'^Vertex v = \(Vertex\) db\.lookupByRID\(new RID\(db, "#3:47"\)\);', '`new RID(db, "#3:47")`'),
                  (r'^db\.transaction\( new Database\.TransactionScope\(\) \{', 'anonymous TransactionScope')):
    nn, tt, uu = dl('reference/java-api/java-ref-database.adoc', rx)
    refs.append('[line %d](%s) (%s)' % (nn, uu, what))
n_a, _t, u_a = dl('reference/java-api/java-ref-database.adoc', r'^  if \(age =! null && age >= 21 \)', 2)
made.append(build(31, 'java-ref-database-examples-do-not-compile', 'Docs: four Java examples of the Database reference page do not compile (async callback, `age =! null`, `new RID(db, ...)`, TransactionScope)', dict(
 intro=['Four examples on the Database reference page are rejected by javac against the engine jars. The listing below copies each from the page into one method of a wrapper class (the page shows no imports, so I added the ones the examples need: the engine packages and `com.arcadedb.database.Record`). The compiler output is the result; it is the same on all three builds.',
        'Where they are: ' + ', '.join(refs) + '. The `age =! null` condition appears twice (here and at [line %d](%s)).' % (n_a, u_a),
        'What javac says: the `AsyncResultsetCallback` of the engine has `onComplete(ResultSet)` and a default `onError`, not `onNext(Result)`; `age =! null` is a typo for `!=`; `Record` has no `get(String)` method; there is no `RID(Database, String)` constructor (only `RID(String)` and `RID(int, long)`); and `TransactionScope.execute()` takes no argument.'],
 quotes=[], cause=['Examples copied from older API versions.'],
 expected=['Update the four examples: implement `onComplete(ResultSet)` (or whatever the callback now is), write `age != null`, load the record with `new RID("#3:47")` or `db.lookupByRID(new RID(...))`, and drop the `Database` parameter from `execute()`.'],
 related=['No issue found for this page.']), 'JavaRefDatabaseExamples', evidence_extra=''))

# 32 --------------------------------------------------------------- embeddeddoc + policy
e1, _t, eu1 = dl('reference/java-api/java-embeddeddoc.adoc', r'^db\.transaction\( \(tx\) -> \{', 1)[0], None, dl('reference/java-api/java-embeddeddoc.adoc', r'^db\.transaction\( \(tx\) -> \{', 1)[2]
sn, _t, su = dl('reference/java-api/java-embeddeddoc.adoc', r'"state": "CA"', 1)
pn, _t, pu = dl('how-to/operations/policy.adoc', r'^    if\( userPassword\.equals\("12345678"\)', 1)
pe = open('repro/PolicyExample.java', encoding='utf-8').read().rstrip('\n')
pout = '\n'.join(l for l in open('out/PolicyExample-b22b-25.txt', encoding='utf-8').read().rstrip('\n').split('\n') if 'error' in l or 'PolicyExample.java' in l or l.strip().startswith('if(') )
sx = open('repro/EmbeddedDocSyntax.java', encoding='utf-8').read().rstrip('\n')
sxout = '\n'.join(l for l in open('out/EmbeddedDocSyntax-b22b-25.txt', encoding='utf-8').read().rstrip('\n').split('\n') if 'error' in l or 'EmbeddedDocSyntax.java' in l)
made.append(build(32, 'java-examples-embedded-documents-and-policy-do-not-compile', 'Docs: the four Java examples of the Embedded Documents page and the credentials validator example of the policy page do not compile', dict(
 intro=['The Embedded Documents page has four Java examples. They fail to compile for several reasons: the `db.transaction((tx) -> ...)` lambda takes a parameter but `transaction()` runs a scope with none; `db.newDocument("Employee", "firstName", "Jay", "lastName", "Miner")` passes properties to a method that takes only the type name; `jay.newEmbeddedDocument(...).set(...)` returns a `MutableDocument`, not an `EmbeddedDocument`; `result.next()` returns a `Result`, not a `Vertex`; the first example also has a typo (`compamyName`), and the third example writes `"state": "CA"` inside `set(...)` (a syntax error, so javac reports nothing else for that example).',
        'The policy page has a credentials validator whose `if( userPassword.equals("12345678")` lacks a closing parenthesis.',
        'The examples are copied verbatim into wrapper classes (imports added); the compiler output is the result. First file (the three examples that parse):'],
 quotes=['The first example with the `(tx) ->` lambda starts at [java-embeddeddoc.adoc line %d](%s), the `"state": "CA"` form is at [line %d](%s), and the validator is at [policy.adoc line %d](%s).' % (e1, eu1, sn, su, pn, pu)],
 cause=['Examples that were not compiled against the current API.'],
 expected=['Fix the examples against the current API: a `transaction` lambda without a parameter, properties set through `set(...)`, the return types of `newEmbeddedDocument(...)` and `result.next()`, `set("state", "CA", ...)`, and the missing parenthesis.'],
 related=['No issue found for these pages.']), 'EmbeddedDocExamples',
 repro_intro='Three small Java files (the first below; the other two after the output), no Python, no bindings. Each is a copy of page code in a method of a wrapper class. Compile against the engine jars of a build; the javac messages are the output.',
 extra_after_output='Second file, the third example of the page (a syntax error):\n\n```java\n' + sx + '\n```\n\n```\n' + sxout + '\n```\n\nThird file, the policy example:\n\n```java\n' + pe + '\n```\n\n```\n' + pout + '\n```\n\nFor the three files, the compiler messages are identical on the three builds and on JDK 21 and JDK 25.'))

# 33 --------------------------------------------------------------- match optional
n, u, q = quote('reference/sql/sql-match.adoc', r'^\* \*`optional`\* if set to true', 1)
made.append(build(33, 'match-optional-on-a-non-terminal-node', 'Docs: the MATCH page says `optional: true` is allowed only on right terminal nodes, but the engine accepts it on the first and on a middle node without an error', dict(
 intro=['The MATCH page says that "optional nodes are allowed only on right terminal nodes", and gives `{} --> {optional:true}` as allowed and `{optional:true} <-- {}` as not allowed. The first form works (the first MATCH of the output returns a row with `b` null for the persons without a friend). The second form, and `optional: true` on a node in the middle of the pattern, are accepted with no error, so the statement the page calls invalid runs and returns rows (or none) without any sign that `optional` was not applied.'],
 quotes=['The page ([sql-match.adoc line %d](%s)):' % (n, u), q],
 cause=['I did not find where the optional flag of a non-terminal node is dropped or ignored; the output only shows that no error is raised.'],
 expected=['Either the statement should be refused as the page says ("not allowed"), or the page should say that `optional` is supported (or ignored) on other nodes and what it does there. I do not know which one is intended.'],
 related=['No issue found.']), 'MatchOptionalNode'))
