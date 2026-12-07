from mkdraft import *
made = []
LEX = 'engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLLexer.g4'
PAR = 'engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLParser.g4'

# 1 ---------------------------------------------------------------- `//` comments
n1, u1, q1 = quote('reference/sql/sql-introduction.adoc', r'^Use `//` for single line comments', 1)
_, u1b, q1b = quote('reference/sql/sql-match.adoc', r'RETURN a, b  //is allowed', 1)
_, u1c, q1c = quote('reference/sql/sql-custom-functions.adoc', r'^// Simple arithmetic function', 1)
_, _t, lu = el(LEX, r'^LINE_COMMENT')
_, _t2, lu2 = el(LEX, r"'--' ' '")
made.append(build(1, 'sql-slash-comments', 'Docs: the SQL reference says `//` starts a single line comment, but the lexer only accepts `-- ` and `/* */`', dict(
 intro=['The SQL introduction page tells the reader to write `//` for a single line comment. A statement that contains one is a syntax error. The same `//` comments are written inside the SQL examples of the MATCH page and the user functions page, so those examples are rejected as printed too.',
        'The comments the lexer does accept are `/* ... */` and `-- ` (two dashes and a space; `--` followed by a non-space is also an error).'],
 quotes=['The page ([sql-introduction.adoc line %d](%s)) says:' % (n1, u1), q1, 'The MATCH page ([sql-match.adoc](%s)) writes the comment on the statement line, and the user functions page ([sql-custom-functions.adoc](%s)) starts each of its SQL examples with one:' % (u1b, u1c), q1b, q1c],
 cause=['The SQL lexer defines two comment tokens, [LINE_COMMENT](%s) (which needs `-- `, see also [this line](%s)) and BLOCK_COMMENT. There is no rule for `//`.' % (lu, lu2)],
 expected=['Either the page should say `-- ` and the examples that use `//` should be rewritten, or the lexer should also accept `//`. I think the page is wrong: the line comment was added for #1835 as `--`.'],
 related=['#1835 (closed) added `--` comments, #570 (closed) asked for comment tokens to be documented, #9045 (open) is about a comment between ORDER and BY. None of them is about `//`.']), 'SqlLineComment'))

# 2 ---------------------------------------------------------------- settings
GC = 'engine/src/main/java/com/arcadedb/GlobalConfiguration.java'
rows = [('ha.appendBufferSize', r'^\|`ha.appendBufferSize`', 'HA_APPEND_BUFFER_SIZE\\(', '32MB'),
        ('ha.writeBufferSize', r'^\|`ha.writeBufferSize`', 'HA_WRITE_BUFFER_SIZE\\(', '40MB'),
        ('serverMetrics.logging', r'^\|`serverMetrics.logging`', 'SERVER_METRICS_LOGGING\\(', 'false'),
        ('gremlin.engine', r'^\|`gremlin.engine`', 'GREMLIN_ENGINE\\(', 'java'),
        ('gremlin.timeout', r'^\|`gremlin.timeout`', 'GREMLIN_COMMAND_TIMEOUT\\(', '30000'),
        ('dateImplementation', r'^\|`dateImplementation`', 'DATE_IMPLEMENTATION\\(', 'java.time.LocalDate')]
tbl = ['| Setting | Documented default ([settings.adoc](%s)) | Engine default ([GlobalConfiguration](%s)) |' % ('https://github.com/ArcadeData/arcadedb-docs/blob/%s/src/main/asciidoc/reference/settings.adoc' % DOCS_SHA, 'https://github.com/ArcadeData/arcadedb/blob/%s/%s' % (ENG_SHA, GC)), '|---|---|---|']
docdef = {'ha.appendBufferSize': '4MB', 'ha.writeBufferSize': '8MB', 'serverMetrics.logging': 'true', 'gremlin.engine': 'auto', 'gremlin.timeout': '8000', 'dateImplementation': 'class java.util.Date'}
for key, dre, ere, eng in rows:
    dn, _t, du = dl('reference/settings.adoc', dre)
    en, _t2, eu = el(GC, ere)
    tbl.append('| `%s` | %s ([line %d](%s)) | %s ([line %d](%s)) |' % (key, docdef[key], dn, du, eng, en, eu))
names = []
for key, dre in (('ssl.keyStorePass', r'^\|`ssl.keyStorePass`'), ('ssl.trustStorePass', r'^\|`ssl.trustStorePass`'), ('server.httpTxExpireTimeout', r'^\|`server.httpTxExpireTimeout`'), ('flushOnlyAtClose', r'^\|`flushOnlyAtClose`')):
    dn, _t, du = dl('reference/settings.adoc', dre)
    names.append('[`%s`](%s) (line %d)' % (key, du, dn))
kp, _t, kpu = el(GC, r'"arcadedb.ssl.keyStorePassword"')
tp, _t, tpu = el(GC, r'"arcadedb.ssl.trustStorePassword"')
hs, _t, hsu = el(GC, r'"arcadedb.server.httpSessionExpireTimeout"')
made.append(build(2, 'settings-wrong-defaults-and-names', 'Docs: settings.adoc lists six wrong defaults and four setting names that do not exist', dict(
 intro=['The settings reference disagrees with `GlobalConfiguration` on the default of six settings, and four settings it lists are not in `GlobalConfiguration` at all (a `-D` property or `ALTER DATABASE` with such a name has nothing to set).',
        'Defaults that differ (the engine value is what `GlobalConfiguration.findByKey(key).getDefValue()` returns):', '\n'.join(tbl),
        'Names the page lists that the engine does not have: ' + ', '.join(names) + '. The engine has [`ssl.keyStorePassword`](%s), [`ssl.trustStorePassword`](%s) and [`server.httpSessionExpireTimeout`](%s) ("Timeout in seconds for a HTTP session (managing a transaction) to expire", default 5, where the page lists `httpTxExpireTimeout` with default 30). I found no `flushOnlyAtClose` or equivalent.' % (kpu, tpu, hsu),
        'The `gremlin.engine` row also describes the old behavior in its text ("By default the `auto` setting uses the legacy `groovy` engine ..."), while the engine description says `java` is the default and `auto` is not recommended for security-critical deployments. `gremlin.timeout` is marked `@Deprecated` in the engine.'],
 quotes=[], cause=[], expected=['The page rows should carry the engine defaults and the real setting names. These are plain documentation edits.'],
 related=['The open issues in the docs repository (#452, #462, #463, #465, #468) are about settings that are missing from the page, not about wrong values. #7121 (closed) was an earlier sweep of GlobalConfiguration against its documentation (`txWalFiles`).']), 'SettingsDocs',
 extra_after_output='The `-D` and `ALTER DATABASE` forms of the missing names were not run; the statement here is only that `GlobalConfiguration.findByKey` has no such key.'))

# 3 ---------------------------------------------------------------- timeseries DDL
n3, u3, q3 = quote('concepts/timeseries.adoc', r'^  BLOCK_SIZE 65536', 1)
n3b, u3b, q3b = quote('concepts/timeseries.adoc', r'^\| `BLOCK_SIZE`', 1)
n3c, u3c, q3c = quote('concepts/timeseries.adoc', r'^DROP TIMESERIES TYPE IF EXISTS', 1)
cn, _t, cu = el(PAR, r'^createTimeSeriesTypeBody')
dn_, _t, du_ = el(PAR, r'^dropTypeBody')
made.append(build(3, 'timeseries-block-size-and-drop-if-exists', 'Docs: CREATE TIMESERIES TYPE ... BLOCK_SIZE and DROP TIMESERIES TYPE IF EXISTS <name> are rejected by the parser', dict(
 intro=['Two forms on the TimeSeries concepts page do not parse. The first example of `CREATE TIMESERIES TYPE` ends with `BLOCK_SIZE 65536`, and the options table lists `BLOCK_SIZE` with default 65536 as an option of the statement. The drop example puts `IF EXISTS` before the type name; the grammar takes it after the name (as `DROP TYPE <type> IF EXISTS` does on the SQL types page).'],
 quotes=['The page ([timeseries.adoc line %d](%s)) has the first example end with:' % (n3, u3), q3, 'and lists it as an option ([line %d](%s)):' % (n3b, u3b), q3b, 'The drop forms ([line %d](%s)):' % (n3c, u3c), q3c],
 cause=['The statement body is [createTimeSeriesTypeBody](%s): it accepts IF NOT EXISTS, the TIMESTAMP, TAGS and FIELDS members, SHARDS, RETENTION, COMPACTION_INTERVAL and DOWNSAMPLING POLICY, and no BLOCK_SIZE. `DROP TIMESERIES TYPE` uses [dropTypeBody](%s), `(identifier | inputParameter) (IF EXISTS)? UNSAFE?`.' % (cu, du_)],
 expected=['The page should drop the `BLOCK_SIZE` line and table row (or the engine should add the option, if the block size is meant to be configurable per type) and should write `DROP TIMESERIES TYPE SensorReading IF EXISTS`. I think the docs are wrong.'],
 related=['No open or closed issue found that mentions BLOCK_SIZE for time series, and none for the DROP form.']), 'TsDocs',
 extra_after_output='On 26.9.1 the two DROP statements print a row without the `dropped` flag and, for an absent type, no row at all, which is the behavior the SQL types page says changed in 26.10.1; the parse errors are the same on all three builds.'))

# 4 ---------------------------------------------------------------- timeseries INSERT
n4, u4, q4 = quote('tutorials/time-series-tutorial.adoc', r"\('2026-02-20T10:10:00Z', 'sensor-A'", 1)
n4b, u4b, q4b = quote('concepts/timeseries.adoc', r"SET ts = '2026-02-20T10:00:00.000Z'", 1)
mn, _t, mu = el('engine/src/main/java/com/arcadedb/database/MutableDocument.java', r'"Cannot convert type')
made.append(build(4, 'timeseries-insert-iso-timestamp', 'Docs: the SQL INSERT examples for TimeSeries types write the timestamp as an ISO-8601 string, which INSERT rejects', dict(
 intro=['The TimeSeries tutorial ("Step 3: Ingest Data via SQL") and the TimeSeries concepts page ("SQL INSERT") insert rows with the timestamp written as an ISO-8601 string. All three forms the concepts page shows (SET, multi-row VALUES, CONTENT) and the tutorial statement fail with `Cannot convert type String to LONG found in property ts`. The same kind of string works in a WHERE clause (`ts BETWEEN \'2026-02-19T00:00:00Z\' AND ...`, which returns the row stored from `date(...)`), and an epoch value or `date(...)` works in INSERT (the two statements before the last SELECTs of the output).'],
 quotes=['Tutorial ([time-series-tutorial.adoc line %d](%s)):' % (n4, u4), q4, 'Concepts page ([timeseries.adoc line %d](%s)):' % (n4b, u4b), q4b],
 cause=['The `ts` column of a TimeSeries type is a LONG property, and the INSERT path converts the value with [MutableDocument.convertValueToSchemaType](%s), which tries to parse the string as a number.' % mu],
 expected=['The examples should work as printed, so either INSERT into a TimeSeries type should parse an ISO-8601 string (the WHERE side already does) or the pages should use epoch values or `date(...)`. I do not know which one is intended; the docs are what users copy first.'],
 related=['#7661 (merged) says what a TimeSeries append does to the enclosing transaction and is not about the value conversion. No issue found for the string timestamp.']), 'TsInsertTutorial',
))

# 5 ---------------------------------------------------------------- LOCK TYPE example
n5, _t5, u5 = dl('reference/sql/sql-script.adoc', r'^LOCK TYPE Account;')
n5 -= 1
u5 = u5.replace('#L%d' % (n5 + 1), '#L%d' % n5)
q5 = '> ```\n' + '\n'.join('> ' + l for l in docfile('reference/sql/sql-script.adoc')[n5 - 1:n5 + 4]) + '\n> ```'
assert docfile('reference/sql/sql-script.adoc')[n5 - 1] == 'BEGIN;' and docfile('reference/sql/sql-script.adoc')[n5 + 3] == 'COMMIT;'
tn, _t, tu = el('engine/src/main/java/com/arcadedb/database/TransactionContext.java', r'Cannot commit transaction because not all the modified resources were locked', 1)
made.append(build(5, 'lock-type-example-fails-at-commit', 'Docs: the LOCK TYPE example in the SQL script page fails at COMMIT because it also writes a type it did not lock', dict(
 intro=['The LOCK page shows a script that locks `Account`, reads it, and inserts a summary row into `Audit`. Run with the two types it implies, the script fails at COMMIT with `Cannot commit transaction because not all the modified resources were locked: [Audit_0]` and nothing is written. The same script succeeds when `LOCK TYPE Account, Audit` is used (the last two statements of the output).'],
 quotes=['The page ([sql-script.adoc line %d](%s)) says:' % (n5, u5), q5],
 cause=['With an explicit LOCK the commit requires every modified file to be in the locked set, and raises the error [here](%s). The example modifies `Audit` without locking it.' % tu],
 expected=['The example should lock both types (`LOCK TYPE Account, Audit;`), or the page should state that every type written in the transaction has to be locked. I think the page is wrong; the check follows from what LOCK TYPE does (it locks the named type and its index files, PR #5359) and the commit has to find every modified file in that set.'],
 related=['Docs issue #454 (open) is about the atomicity note of the same page (it cites #6990), and PR #5359 (merged) made LOCK TYPE lock every index component file of the named type. I found nothing about this example.']), 'LockTypeExample'))
