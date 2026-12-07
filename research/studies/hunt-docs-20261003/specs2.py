from mkdraft import *
import json
LEX = 'engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLLexer.g4'
PAR = 'engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLParser.g4'
AST = 'engine/src/main/java/com/arcadedb/query/sql/antlr/SQLASTBuilder.java'
made = []

# 6 ---------------------------------------------------------------- projection star
n, u, q = quote('reference/sql/sql-projections.adoc', r'^SELECT  "hey" AS name, \* FROM Foo', 1)
nb, ub, qb = quote('reference/sql/sql-projections.adoc', r'^SELECT \*:\{!@rid,!@type\} FROM doc', 1)
_, _t, pu = el(PAR, r'^projection$')
made.append(build(6, 'projection-star-after-another-item', 'Docs: `SELECT "hey" AS name, * FROM Foo` and `SELECT *:{!@rid,!@type} FROM doc` on the projections page are syntax errors', dict(
 intro=['Two projection forms on the SQL projections page are rejected by the parser. `*` is accepted only as the first projection item, and a nested projection cannot follow `*`. The first example also states a result (the record\'s own `name` wins over the alias), which cannot be reproduced because the statement does not parse.'],
 quotes=['First form ([sql-projections.adoc line %d](%s)):' % (n, u), q, 'Nested projection on `*` ([line %d](%s)):' % (nb, ub), qb],
 cause=['The [projection rule](%s) is `DISTINCT? (STAR | projectionItem) (COMMA projectionItem)*`: `STAR` can only start the list, and only `projectionItem` can carry a nested projection. ' % pu],
 expected=['Either the grammar should accept `*` at any position and `*:{...}`, or the page should drop the two forms. `SELECT @this:{!@rid,!@type} FROM Foo` (last statement of the output) already gives the result the second example describes.'],
 related=['No open or closed issue found for either form. #7773 (closed) is about `SELECT *, expr AS alias` in Result.toJSON(), the form that does parse.']), 'ProjectionStar',
 extra_after_output='On 26.9.1 the third statement (`SELECT *, "hey" AS name FROM Foo`) returns `"name":"bar"`, so it does not give the `hey` value the page shows; main does. The two syntax errors are the same on all three builds.'))

# 7 ---------------------------------------------------------------- traverse *
n, u, q = quote('reference/sql/sql-traverse.adoc', r'^TRAVERSE \[<type\.\]field>\|\*', 1)
nb, ub, qb = quote('reference/sql/sql-traverse.adoc', r'^ArcadeDB> TRAVERSE \* FROM #10:1234', 1)
nc, uc, qc = quote('reference/sql/sql-select.adoc', r'TRAVERSE \* FROM Movie', 1)
nd, ud, qd = quote('reference/sql/sql-traverse.adoc', r'SELECT \$path FROM \(TRAVERSE \* FROM V\)', 1)
_, _t, tu = el(PAR, r'^traverseProjectionItem')
made.append(build(7, 'traverse-star', 'Docs: `TRAVERSE * FROM <target>` is documented in three places and is a syntax error', dict(
 intro=['The TRAVERSE page gives `TRAVERSE [<type.]field>|*` as the syntax and uses `TRAVERSE * FROM ...` in its first example and in the `$path` example. The SELECT page uses it for `$depth`. The parser rejects `*` after TRAVERSE; `TRAVERSE out() FROM ...` (the form with a function) works.'],
 quotes=['Syntax ([sql-traverse.adoc line %d](%s)):' % (n, u), q, 'First example ([line %d](%s)):' % (nb, ub), qb, '`$path` example ([line %d](%s)):' % (nd, ud), qd, 'SELECT page ([sql-select.adoc line %d](%s)):' % (nc, uc), qc],
 cause=['The statement is `TRAVERSE (traverseProjectionItem (COMMA traverseProjectionItem)*)? FROM ...` and a [traverseProjectionItem](%s) is `expression (AS? identifier)?`; `*` is not an expression.' % tu],
 expected=['Either `TRAVERSE *` should be accepted (the page says it traverses all fields of the record) or the three examples and the syntax line should be rewritten with `out()`, `in()` or `both()`. I do not know which one is intended.'],
 related=['No issue found for `TRAVERSE *`.']), 'TraverseStar'))

# 8 ---------------------------------------------------------------- geo points
n, u, q = quote('how-to/data-modeling/geospatial.adoc', r'^SELECT geo\.lineString\(\[geo\.point\(0, 0\)', 1)
nb, ub, qb = quote('reference/sql/sql-functions.adoc', r'^SELECT lineString\(\[point\(10, 10\)', 1)
nc, uc, qc = quote('reference/sql/sql-functions.adoc', r'^SELECT polygon\(\[point\(10, 10\)', 1)
ln_, _t, lu = el('engine/src/main/java/com/arcadedb/function/sql/geo/SQLFunctionGeoLineString.java', r'instanceof Point p')
pn_, _t, pu = el('engine/src/main/java/com/arcadedb/function/sql/geo/SQLFunctionGeoPoint.java', r'return "POINT \("')
made.append(build(8, 'geo-linestring-polygon-of-point-results', 'Docs: lineString() and polygon() over a list of point() results throw "Invalid point element"', dict(
 intro=['The geospatial how-to and the SQL function reference build a line string and a polygon from a list of `point()` / `geo.point()` calls. Every such statement throws `IllegalArgumentException: Invalid point element: POINT (0 0)`. The same functions accept a list of `[x, y]` pairs (last statement of the output).'],
 quotes=['How-to ([geospatial.adoc line %d](%s)):' % (n, u), q, 'Function reference ([sql-functions.adoc line %d](%s) and [line %d](%s)):' % (nb, ub, nc, uc), qb, qc],
 cause=['`geo.point()` returns the WKT string `POINT (x y)` ([line %d](%s)), while the element check of `geo.lineString()` ([line %d](%s)) accepts a spatial4j `Point` or a `List` only; `geo.polygon()` has the same check.' % (pn_, pu, ln_, lu)],
 expected=['The examples should work as printed: the functions should accept the WKT string a `point()` call returns (or `point()` should return what they accept), or the pages should pass coordinate pairs. I think the engine is what to change, since the documented composition is the natural one.'],
 related=['No issue found for lineString() or polygon() over point() results.']), 'GeoPoints'))

# 9 ---------------------------------------------------------------- projection comparison
cases = [(262, r'^SELECT ray\.asDouble\(\) > 3\.14'), (284, r'^SELECT ray\.asFloat\(\) > 3\.14'), (534, r"^SELECT salary\.asString\(\)\.indexof\('\.'\) > -1"), (1343, r"^SELECT name\.substring\( 0, 1 \) = 'L' FROM StockItems")]
refs = []
for _l, rx in cases:
    nn, tt, uu = dl('reference/sql/sql-methods.adoc', rx)
    refs.append('[line %d](%s): `%s`' % (nn, uu, tt))
_, _t, pju = el(PAR, r'^projectionItem')
made.append(build(9, 'method-examples-comparison-in-projection', 'Docs: four method examples put an unparenthesized comparison in the SELECT projection, which the parser rejects', dict(
 intro=['The SQL methods page shows `asDouble()`, `asFloat()`, `indexof()` and `substring()` with a comparison as the whole projection (for example `SELECT ray.asDouble() > 3.14`). A comparison in a projection is a syntax error unless it is parenthesized (`SELECT (ray.asDouble() > 3.14) FROM ...` works, last statement of the output). The same applies to `SELECT 1 > 0 AS x`.',
        'The four examples on the page: ' + '; '.join(refs) + '.'],
 quotes=[], cause=['A [projectionItem](%s) is `BANG? expression nestedProjection? (AS? identifier)?`; comparison operators belong to boolean conditions (WHERE, parentheses), not to `expression`.' % pju],
 expected=['The four examples should be written with parentheses or as a WHERE condition (`SELECT FROM StockItems WHERE name.substring(0, 1) = \'L\'` parses), or the grammar should accept a comparison as a projection as SQL does. I think the page is what to change.'],
 related=['No issue found for comparison operators in projections.']), 'ProjectionComparison'))

# 10 --------------------------------------------------------------- asJSON format
n, u, q = quote('reference/sql/sql-methods.adoc', r'^Syntax: `&lt;value&gt;\.asJSON', 1)
nb, ub, qb = quote('reference/sql/sql-methods.adoc', r"^SELECT @this\.asJSON\('rid,version", 1)
ac, _t, au = el('engine/src/main/java/com/arcadedb/query/sql/method/conversion/SQLMethodAsJSON.java', r'super\(NAME, 0, 0\)')
al, _t, alu = el('engine/src/main/java/com/arcadedb/query/sql/method/conversion/SQLMethodAsJSON.java', r'TEMPORARY TO SUPPORT DEPRECATION')
made.append(build(10, 'asjson-format-argument', 'Docs: asJSON([<format>]) is documented with a format string, but the method takes no arguments', dict(
 intro=['The SQL methods page gives the syntax `<value>.asJSON([<format>])`, lists the format rules (`rid`, `type`, `attribSameRow`, `indent`, `fetchPlan`, `alwaysFetchEmbedded`, `dateAsLong`, `prettyPrint`) and shows an example with a format string. Any call with an argument fails with `Method \'asjson\' expects 0 arguments but got 1`.'],
 quotes=['The page ([sql-methods.adoc line %d](%s)) says:' % (n, u), q, 'Example ([line %d](%s)):' % (nb, ub), qb],
 cause=['The method is registered with [zero parameters](%s) and its syntax is `asJSON()`.' % au],
 expected=['Either the method should accept the optional format string the page documents, or the syntax line, the rule list and the example should be removed from the page. I do not know which one is intended; the class carries a comment ["TEMPORARY TO SUPPORT DEPRECATION OF LEGACY TOJSON METHOD"](%s) next to a second constructor that also takes no arguments.' % alu],
 related=['No issue found for asJSON with a format.']), 'AsJsonFormat'))

# 11 --------------------------------------------------------------- namespace names
n, u, q = quote('reference/sql/sql-methods.adoc', r'^SELECT date\.asLong\(\) FROM Log', 1)
nb, ub, qb = quote('reference/sql/sql-methods.adoc', r'^SELECT date\.type\(\) FROM Events', 1)
nc, uc, qc = quote('reference/sql/sql-methods.adoc', r'^SELECT FROM Clients WHERE map\.values\(\)', 1)
fa, _t, fu = el(AST, r'FUNCTION_NAMESPACES = Set\.of')
ca, _t, cu = el(AST, r'Check for namespaced function call pattern')
cm, _t, cmu = el(AST, r'it applies to any property named')
made.append(build(11, 'property-named-like-a-function-namespace', 'Docs: the methods page calls methods on properties named `date` and `map`, which the parser reads as namespaced function calls', dict(
 intro=['`SELECT date.asLong() FROM Log` and `SELECT date.type() FROM Events` fail with `Unknown function name \'date.asLong\'`, and `map.values()` fails with `ArrayIndexOutOfBoundsException` (also with the name in backticks). The parser rewrites `name.method(...)` into a call of the function `name.method` when `name` is one of a fixed set of function namespaces (`ts`, `geo`, `text`, `math`, `convert`, `date`, `util`, `coll`, `map`, `agg`, `node`, `rel`, `path`, `create`), even when `name` is a property of the record. A property named `value` works, and `date` works with backticks.',
        'The methods page uses `date` and `map` as its example property names.'],
 quotes=['Examples ([line %d](%s), [line %d](%s), [line %d](%s)):' % (n, u, nb, ub, nc, uc), q, qb, qc],
 cause=['The rewrite is in the AST builder: the [namespace set](%s) and the [check for the pattern](%s). A [comment in the same class](%s) says this ambiguity is known and "left as is", and advises backticks; the backtick advice does not hold for `map` in the output above (and for `ts` and `text` only the unquoted forms were run).' % (fu, cu, cmu)],
 expected=['The examples should use property names that are not function namespaces (or the rewrite should not capture a name that is a property). At least the page should say that a property named like a namespace needs another name or backticks. With backticks `map` still fails, so the advice in the engine comment does not cover it.'],
 related=['#9047 (open) is about the raw `ArrayIndexOutOfBoundsException` of namespaced functions called with too few arguments, which is what `map.values()` ends in here. I found no issue about a property that shares a namespace name.']), 'DateMethod'))

# 12 --------------------------------------------------------------- CONTAINSALL (condition)
n, u, q = quote('reference/sql/sql-methods.adoc', r'^SELECT FROM Clients WHERE map\.values\(\) CONTAINSALL', 1)
ca2, _t, cu2 = el(AST, r'condition\.rightBlock = \(OrBlock\) whereClause\.baseExpression')
made.append(build(12, 'containsall-with-condition', 'Docs: `CONTAINSALL (name IS NOT NULL)` on the methods page fails with a ClassCastException wrapped in a parsing error', dict(
 intro=['The `values()` example uses `CONTAINSALL` with a parenthesized condition. Any parenthesized condition that is not an OR block (`name IS NOT NULL`, `@this > 0`, or an AND chain) fails with `Failed to build CONTAINSALL condition: class ...IsNotNullCondition cannot be cast to class ...OrBlock`. An OR of two terms parses, and so does `CONTAINSALL [1, 2]`.',
        'In the output the property is named `m`. The page names it `map`, and `map.values()` fails for a different reason (the last statements of the output: `map` is a function namespace name and the call ends in an `ArrayIndexOutOfBoundsException`, even in backticks).'],
 quotes=['The example ([sql-methods.adoc line %d](%s)):' % (n, u), q],
 cause=['The AST builder casts the parsed condition to [OrBlock](%s) for the `CONTAINSALL (whereClause)` form.' % cu2],
 expected=['The parenthesized form should accept any condition (the builder comment says "satisfies condition"), and a user error should not surface as a ClassCastException message. If the form is not meant to be supported, the example should be removed.'],
 related=['No issue found for CONTAINSALL with a condition.']), 'ContainsAllCondition'))

# 13 --------------------------------------------------------------- select api complete example
n, u, q = quote('reference/java-api/java-select-api.adoc', r'^  database\.getSchema\(\)\.createVertexType\("Person"\)$', 3, nth=1)
n3, u3, q3 = quote('reference/java-api/java-select-api.adoc', r'^  database\.getSchema\(\)\.createVertexType\("Person"\)$', 2, nth=2)
nf, uf, qf = quote('reference/java-api/java-select-api.adoc', r'^Set<String> for = ', 1)
fk = open('repro/ForKeyword.java', encoding='utf-8').read().rstrip('\n')
fkout = open('out/ForKeyword-b22b-25.txt', encoding='utf-8').read().rstrip('\n')
fkout = '\n'.join(l for l in fkout.split('\n') if 'error' in l or 'ForKeyword.java' in l)
made.append(build(13, 'select-api-complete-example', 'Docs: the "Complete Example" of the Select API page creates the Person type twice and throws SchemaException', dict(
 intro=['The "Complete Example" at the end of the Select API page calls `database.getSchema().createVertexType("Person")` twice, once to add the `name` property with its index and again to add `age`. The second call throws `SchemaException: Cannot create type \'Person\' because already exists`, so the example stops before it creates the FRIENDS type and inserts any data.',
        'The "Vertex Traversal" section of the same page also declares a Java variable named `for` (`Set<String> for = ...`), which does not compile; the second block below is that statement alone.'],
 quotes=['The page ([java-select-api.adoc, line %d](%s) and [line %d](%s)):' % (n, u, n3, u3), q, q3, 'and ([line %d](%s)):' % (nf, uf), qf],
 cause=['`createVertexType` throws when the type exists; the example should fetch the type once (`getOrCreateVertexType`, or keep the returned VertexType and call `createProperty` twice).'],
 expected=['The example should run to the end. A one line fix is to create the type once and add both properties to it.'],
 related=['No issue found for this page.']), 'SelectCompleteExample',
 repro_intro='Two small Java files, no Python, no bindings. The first is the schema part of the page example, copied from the page; compile it against the engine jars of a build and run it with the database path as the first argument.',
 extra_after_output='The second file, `ForKeyword.java`:\n\n```java\n' + fk + '\n```\n\nand the first lines of the compiler output (JDK 25 and JDK 21 print the same errors, and the three jar sets are not involved because the failure is in javac):\n\n```\n' + fkout + '\n```'))

# 14 --------------------------------------------------------------- query() exception
n, u, q = quote('reference/java-api/java-ref-database.adoc', r'^The execution of any other commands will throw a `IllegalArgumentException` exception', 1, nth=1)
n2, u2, q2 = quote('reference/java-api/java-ref-database.adoc', r'^The execution of any other commands will throw a `IllegalArgumentException` exception', 1, nth=2)
qn, _t, qu = el('engine/src/main/java/com/arcadedb/query/sql/SQLQueryEngine.java', r'throw new QueryNotIdempotentException', 1)
made.append(build(14, 'query-not-idempotent-exception-type', 'Docs: database.query() on a statement that is not idempotent throws QueryNotIdempotentException, not IllegalArgumentException', dict(
 intro=['The Java API page says `query(...)` "will throw a `IllegalArgumentException`" for anything but an idempotent statement. The exception is a `QueryNotIdempotentException`, which extends `ArcadeDBException` (a `RuntimeException`) and is not an `IllegalArgumentException`, so a `catch (IllegalArgumentException e)` written from the documentation does not catch it. The page names it for each `query(...)` overload (two of them are quoted).'],
 quotes=['The page ([java-ref-database.adoc line %d](%s) and [line %d](%s)):' % (n, u, n2, u2), q, q2],
 cause=['The engine throws [QueryNotIdempotentException](%s).' % qu],
 expected=['The page should name `QueryNotIdempotentException`. Changing the exception to extend IllegalArgumentException would also match the page, but it is an API change.'],
 related=['No issue found.']), 'QueryNotIdempotent'))
