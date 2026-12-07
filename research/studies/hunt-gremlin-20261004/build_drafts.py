import re, os, subprocess
H = os.path.dirname(os.path.abspath(__file__))
SHA = "33605b752ae0237576b64622ac8975743c96bcb0"
BASE = f"https://github.com/ArcadeData/arcadedb/blob/{SHA}/"
GP = "gremlin/src/main/java/com/arcadedb/gremlin/"
DOCS = "https://github.com/ArcadeData/arcadedb-docs/blob/dd1e4abaaaafe63bdc1918e645c4986d7e12b919/src/main/asciidoc/"

def out(name, jdk):
    t = open(f"{H}/out/{name}.{jdk}.txt").read().splitlines()
    return "\n".join(l for l in t if "[stderr]" not in l)

def stderr(name, jdk):
    t = open(f"{H}/out/{name}.{jdk}.txt").read().splitlines()
    return "\n".join(l for l in t if "[stderr]" in l)

def java(name):
    return open(f"{H}/{name}.java").read().rstrip("\n")

ENV = ("The jars are the HA-free engine and Gremlin plugin jars built from upstream main at 33605b752a (26.10.1-SNAPSHOT), run on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21 without it. "
       "The oracle is Apache TinkerGraph 3.8.2 (`tinkergraph-gremlin` from Maven Central, the same TinkerPop version the Gremlin module ships).")

def cmds(cls, extra_cp=True, jopts=""):
    cp = "'lib/*:tg/*'" if extra_cp else "'lib/*'"
    return ("```bash\n"
            f"javac -cp {cp} -d cls {cls}.java\n"
            f"java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED {jopts}-cp {cp[:-1]}:cls' {cls} ./db\n"
            "```\n\n"
            "`lib/` holds the engine, Gremlin plugin and server jars with their dependencies, `tg/` holds `tinkergraph-gremlin-3.8.2.jar`. On Temurin 21 drop `-XX:+UseCompactObjectHeaders`.")

def block(text, lang=""):
    return f"```{lang}\n{text}\n```"

drafts = []

# ---------------------------------------------------------------- 1
d = []
d.append("# Gremlin: a `V().hasLabel(X).count()` that is not at the start of a traversal is rewritten into a step that ignores everything before it, so the count misses the incoming traversers and an earlier `addV()` never runs")
d.append("`ArcadeTraversalStrategy` replaces a `GraphStep`, a label `HasStep` and a `CountGlobalStep` with one `ArcadeCountGlobalStep`, and it does so also when the `GraphStep` is a mid-traversal `V()`. The new step never reads the traversers that arrive from the steps in front of it, and those steps are removed from the result. On a graph with three `person` and two `software` vertices (the repro below), `g.inject(1, 2, 3).V().hasLabel('person').count()` returns 3 on ArcadeDB and 9 on TinkerGraph 3.8.2, `g.V().has('name', P.neq('zz')).V().hasLabel('software').count()` returns 2 against 10, and `g.addV('person').property('name', 'd').V().hasLabel('person').count()` returns 3 against 4 and leaves 3 persons in the graph where TinkerGraph ends with 4, because the `addV()` is never executed. The control `g.V().hasLabel('person').V().hasLabel('software').count()` answers 6 on both: the first `V().hasLabel()` pair is rewritten into a filter step that keeps its place in the chain, and the strategy loop stops after that first rewrite.")
d.append("It matters because the answer is silently wrong and, for the `addV()` form, a write is silently lost: a traversal that adds an element and then counts the elements of its type reports a count without the new element and does not create it. The Gremlin documentation lists the label shortcuts under [Known Limitations](" + DOCS + "reference/gremlin/gremlin.adoc#L312): \"A `hasLabel('X')` that directly follows `g.V()` or `g.E()` is answered from the type `X` polymorphically\". A `V()` after other steps is not that case, and TinkerPop semantics (one full scan per incoming traverser) are what the unrewritten traversal returns.")
d.append(f"Code, all at 33605b752a: the rewrite in [`ArcadeTraversalStrategy`]({BASE}{GP}ArcadeTraversalStrategy.java#L176-L184) removes the `GraphStep` and the `HasStep` and installs `ArcadeCountGlobalStep` without looking at `prevStepGraph.isStartStep()`, while the filter and index rewrites a few lines below pass `isStartStep()` to the step they create ([L186-L193]({BASE}{GP}ArcadeTraversalStrategy.java#L186-L193)). [`ArcadeCountGlobalStep.processNextStart`]({BASE}{GP}ArcadeCountGlobalStep.java#L52-L104) computes the total from `countType`/`countBucket` and never touches `this.starts`. The loop stops after the first rewrite at [L206]({BASE}{GP}ArcadeTraversalStrategy.java#L206).")
d.append("This is not a regression: the count rewrite was added in 1c1605df88 (2023-12-09, \"perf: speeded up gremlin `count()`\", #1372), and the repro gives the same four differences on the older jar sets built from 417314c18, b22b5e9954 and 9c4e2646d2. Near misses in the tracker: #8250 (count against the polymorphic iteration), #8258 (labels lost by the same rewrite) and #5223 (element kind), all closed; none mentions the traversers in front of the rewritten `V()`.")
d.append("Ours: none, the published benchmark does not run Gremlin.")
d.append("## Repro")
d.append(ENV)
d.append(cmds("Repro5"))
d.append(block(java("Repro5"), "java"))
d.append("Output on Temurin 25 (the Temurin 21 output is identical, checked with `diff`):")
d.append(block(out("repro5", 25)))
drafts.append(("count-rewrite-drops-upstream-steps", d))

# ---------------------------------------------------------------- 2
d = []
d.append("# Gremlin through `graph.gremlin(...)` and `POST /api/v1/command`: result map keys are turned into strings, so `elementMap()` and `valueMap(true)` lose the element's id and label to a property named `id` or `label`, `groupCount()` merges keys of different types, and a `null` key throws `NullPointerException`")
d.append("`ArcadeGremlin` converts every `Map` result with `entry.getKey().toString()` and keeps the last value on a collision. `T.id` and `T.label` print as `id` and `label`, so a vertex with the properties `id = 'user-42'` and `label = 'VIP'` returns `{\"id\":\"user-42\",\"label\":\"VIP\",\"name\":\"a\",\"val\":1}` for `g.V().has('name','a').elementMap()` over HTTP: the vertex's own RID and its type `person` are gone. TinkerGraph returns all six entries, `{id=0, label=person, val=1, name=a, id=user-42, label=VIP}`, because `T.id` is a different key from the string `\"id\"`. An edge with a property `id = 'e-1'` loses its own id the same way (`g.E().elementMap()` answers `\"id\":\"e-1\"` where every other id in the response is a RID), and `valueMap(true)` behaves alike.")
d.append("The same conversion merges keys that print alike. With `val` holding `1` (Integer), `1L`, `1.0`, `\"1\"`, `true` and `BigDecimal 1.0`, `g.V().hasLabel('person').groupCount().by('val')` returns six entries on TinkerGraph and on ArcadeDB's own fluent API, and `{1=1, 1.0=1, true=1}` through `graph.gremlin(...)` (over HTTP with the first four of those values, `{\"1.0\":1,\"1\":1}`: two entries for four distinct keys). And `g.V().hasLabel('person').group().by(constant(null)).by(count())`, which returns `{null=6}` on TinkerGraph and on the fluent API, fails through `graph.gremlin(...)` with `NullPointerException: Cannot invoke \"Object.toString()\" because the return value of \"java.util.Map$Entry.getKey()\" is null`, and over HTTP with `{\"error\":\"Internal error\",...}`.")
d.append("It matters because `elementMap()` is the standard way to get an element with its identity in one map, a property called `id` is very common, and the HTTP response gives no sign that anything was overwritten. The counts of `groupCount()` and `group()` are silently lost when the keys differ only by type.")
d.append(f"Code at 33605b752a: the `Map` branch of [`ArcadeGremlin.execute`]({BASE}{GP}ArcadeGremlin.java#L97-L98) and [`getStringObjectMap`]({BASE}{GP}ArcadeGremlin.java#L205-L212):")
d.append(block("  public static Map<String, Object> getStringObjectMap(final Map<Object, Object> originalMap) {\n    // TRANSFORM TO A MAP WITH STRINGS AS KEYS\n    final Map<Object, Object> map = originalMap;\n    final Map<String, Object> stringMap = new LinkedHashMap<>(originalMap.size());\n\n    for (Map.Entry<Object, Object> entry : map.entrySet())\n      stringMap.put(entry.getKey().toString(), entry.getValue());\n    return stringMap;", "java"))
d.append("Near misses in the tracker: #9011 (datetimes inside a list or map over HTTP) and #9003 (parameter arrays) are about values, not keys; searches for `elementMap`, `getStringObjectMap` and Gremlin map keys found nothing.")
d.append("Ours: none, the published benchmark does not run Gremlin.")
d.append("## Repro")
d.append(ENV + " Two programs: `Repro7` runs `graph.gremlin(...).execute()` embedded, `Repro7b` posts the same traversals to `/api/v1/command` of an in-process server.")
d.append(cmds("Repro7"))
d.append(block(java("Repro7"), "java"))
d.append("Output on Temurin 25 (Temurin 21 identical):")
d.append(block(out("repro7", 25)))
d.append(cmds("Repro7b", extra_cp=False))
d.append(block(java("Repro7b"), "java"))
d.append("Output on Temurin 25:")
d.append(block(out("repro7b", 25)))
d.append("Output on Temurin 21:")
d.append(block(out("repro7b", 21)))
drafts.append(("result-map-keys-stringified", d))

# ---------------------------------------------------------------- 3
d = []
d.append("# Gremlin cannot see the edges of a LIGHTWEIGHT edge type: `outE()`, `inE()`, `bothE()`, `g.E()` and `drop()` skip them, and `out('X').count()` returns 0 while `out('X')` returns the neighbours")
d.append("With an edge type declared `LIGHTWEIGHT` and three edges (1->2, 1->3, 2->3), SQL and openCypher count 3, and Gremlin counts 0 by the paths that return or count the edge elements: `g.E().hasLabel('Light').count()` 0, `g.V().outE('Light').count()` 0, `g.V().inE('Light').count()` 0, `g.V().bothE('Light').count()` 0, `g.V().has('n',1).outE('Light').count()` 0 (vertex 1 has two), and `g.E().count()` counts only the 3 edges of a regular type created beside it (the repro creates 6). `g.E().hasLabel('Light').drop()` and `g.V().outE('Light').drop()` delete nothing: `SELECT count(*) FROM Light` is still 3. The same traversals on the regular edge type `Reg` with the same three edges answer 3, 3, 3, 6 and delete all three.")
d.append("The neighbour paths are inconsistent with that. `g.V().has('n',1).out('Light').values('n')` and `g.V().has('n',1).outE('Light').inV().values('n')` both return `[3, 2]`, but `g.V().has('n',1).out('Light').count()` returns 0 (and `.toList().size()` 2), because TinkerPop's `CountStrategy` rewrites `out('Light').count()` into `outE('Light').count()` (the `explain()` output shows `VertexStep(OUT,[Light],edge)`), and `outE` returns nothing. So the most common degree query, `g.V(x).out('Light').count()`, is 0 on a vertex that has two such neighbours.")
d.append(f"Cause, as far as the code and the output show: [`ArcadeVertex.edges()`]({BASE}{GP}ArcadeVertex.java#L220-L233) keeps an edge only if `graph.getDatabase().existsRecord(edge.getIdentity())`, and a lightweight edge has no record: the repro prints `edge #4:-1 existsRecord(#4:-1) = false` for the edges the engine returns. The documentation says the same ([\"No records, therefore no usable RID\"]({DOCS}reference/lightweight-edges.adoc#L69)). `g.E().hasLabel('Light')` iterates and counts the type's own records (`ArcadeFilterByTypeStep` calls `database.iterateType`, [L95]({BASE}{GP}ArcadeFilterByTypeStep.java#L95), and `ArcadeCountGlobalStep` calls `countType`, [L82]({BASE}{GP}ArcadeCountGlobalStep.java#L82)), and a lightweight type has none; the SQL side was fixed in PR #7478 (\"scan the vertices for a LIGHTWEIGHT edge type, not its empty bucket\").")
d.append(f"The documentation promises more than this: it says the storage shape is declared on the edge type and that every way of creating an edge (it names SQL, Cypher, Gremlin, the Java API, `GraphBatch` and the async executor) \"produces the shape the schema asks for\" ([L6]({DOCS}reference/lightweight-edges.adoc#L6)). Gremlin creates them (the last lines of the output: `addE('Light')` raises the SQL count from 3 to 4) but then neither lists nor deletes them. Searches for `lightweight edge gremlin`, `LIGHTWEIGHT edge type outE` and `lightweight edges Gremlin g.E()` found no issue.")
d.append("Ours: none, the published benchmark does not run Gremlin.")
d.append("## Repro")
d.append(ENV)
d.append(cmds("Repro10", extra_cp=False))
d.append(block(java("Repro10"), "java"))
d.append("Output on Temurin 25 (Temurin 21 identical, checked with `diff`):")
d.append(block(out("repro10", 25)))
drafts.append(("lightweight-edges-invisible", d))

# ---------------------------------------------------------------- 4
d = []
d.append("# Gremlin `g.call('arcadedb#vectorNeighbors', ...)` searches only the first bucket of a multi-bucket type, so recall@10 is 0.25 on four buckets where SQL `vectorNeighbors()` is 1.00")
d.append("The Gremlin vector service takes `indexByName.getIndexesOnBuckets()[0]` and searches that one bucket index. A type created with `BUCKETS 4` has one vector index per bucket under its `TypeIndex`, and the recall of 0.25 is what one bucket out of four would give. With 400 random 8-dimensional vectors in `Doc` (`CREATE VERTEX TYPE Doc BUCKETS 4`, an `LSM_VECTOR` index with `EUCLIDEAN` similarity), and k = 10, the mean recall against an exact brute-force top 10 over 20 queries is 1.00 for `select vectorNeighbors('Doc[emb]', ?, 10)` and 0.25 for `g.call('arcadedb#vectorNeighbors', params)`. Every Gremlin call still returns 10 rows, so nothing signals that the rows are the best of one bucket, not of the type. With one bucket (the default) both are 1.00.")
d.append(f"Code at 33605b752a: [`VectorNeighborsFactory`]({BASE}{GP}service/VectorNeighborsFactory.java#L83-L87):")
d.append(block("    if (vectorParam instanceof float[] vector) {\n\n      TypeIndex indexByName = (TypeIndex) graph.getDatabase().getSchema().getIndexByName(indexName);\n      final LSMVectorIndex persistentIndex = (LSMVectorIndex) indexByName.getIndexesOnBuckets()[0];\n      final List<Pair<RID, Float>> neighbors = persistentIndex.findNeighborsFromVector(vector, limit);", "java"))
d.append(f"The SQL function searches all of them: [`SQLFunctionVectorNeighbors.executeWithTypeIndex`]({BASE}engine/src/main/java/com/arcadedb/function/sql/vector/SQLFunctionVectorNeighbors.java#L173-L197) starts from `typeIndex.getIndexesOnBuckets()`, collects every bucket index (L180), and its own comment says \"Search across all matching vector indexes and merge results\" (L197, loop at [L265]({BASE}engine/src/main/java/com/arcadedb/function/sql/vector/SQLFunctionVectorNeighbors.java#L265)). #8958 (closed) is the sub-type version of a similar gap for the SQL function and `db.index.vector.queryNodes`; it does not mention Gremlin, and the Gremlin service has its own copy of the lookup.")
d.append("The same service has three smaller gaps, shown by the second program: a query vector given as `List<Float>`, `List<Double>` or `double[]` returns no neighbours without an error (SQL accepts all three and returns 5), `limit` given as a `Long` throws `ClassCastException` (SQL returns 5), and a missing `limit` fails with `k must be >= 0, got -1`.")
d.append("Searches for `gremlin vectorNeighbors`, `arcadedb#vectorNeighbors` and `vectorNeighbors multiple buckets` found no issue about the service.")
d.append("Ours: none, the published benchmark runs vector search through SQL.")
d.append("## Repro")
d.append(ENV)
d.append(cmds("Repro9", extra_cp=False))
d.append(block(java("Repro9"), "java"))
d.append("Output on Temurin 25 with four buckets (Temurin 21 identical):")
d.append(block(out("repro9", 25)))
d.append("Control with one bucket (`-Dbuckets=1`, Temurin 25; Temurin 21 identical):")
d.append(block(out("repro9-b1", 25)))
d.append("Second program, the smaller gaps (`Repro9b`, same commands):")
d.append(block(java("Repro9b"), "java"))
d.append("Output on Temurin 25 (Temurin 21 identical):")
d.append(block(out("repro9b", 25)))
drafts.append(("gremlin-vector-service-first-bucket-only", d))

# ---------------------------------------------------------------- 5
d = []
d.append("# Gremlin: a range predicate on a property whose only index is a HASH index throws `UnsupportedOperationException: ... does not support ordered iterations` where the unindexed property answers")
d.append("With `CREATE INDEX ON P (h) NOTUNIQUE_HASH` (or `UNIQUE_HASH`) and ten vertices `h = 0..9`, `g.V().hasLabel('P').has('h', gt(7))` throws `UnsupportedOperationException: Index 'P[h]' does not support ordered iterations`, and so do `gte`, `lt` and `lte`. The same traversal on a property without an index returns `[8, 9]`, on a property with an LSM_TREE index returns `[8, 9]`, and the SQL `SELECT plain FROM P WHERE h > 7` returns `[8, 9]`. Equality on the hash index works. A traversal that works stops working once a hash index is added to the property.")
d.append(f"[`ArcadeTraversalStrategy`]({BASE}{GP}ArcadeTraversalStrategy.java#L153-L162) offers any index with `isExactKeyLookup()` to a `gt`, `gte`, `lt` or `lte` container (rank 2), and [`ArcadeFilterByIndexStep.openCursor`]({BASE}{GP}ArcadeFilterByIndexStep.java#L107-L116) then calls `index.iterator(...)`, which a hash index refuses. The documentation says a hash index does \"not support range scans (`<`, `>`, `BETWEEN`)\" ([sql-indexes.adoc#L244]({DOCS}reference/sql/sql-indexes.adoc#L244)), which makes the fall back to a type scan the expected behaviour, as it is in SQL. This is the Gremlin twin of #8835 (openCypher, closed by #8839, \"a range on a property whose only index is a hash index throws\"); neither it nor its fix mentions Gremlin.")
d.append("Ours: none, the published benchmark does not run Gremlin.")
d.append("## Repro")
d.append(ENV)
d.append(cmds("Repro13", extra_cp=False))
d.append(block(java("Repro13"), "java"))
d.append("Output on Temurin 25 (Temurin 21 identical, checked with `diff`):")
d.append(block(out("repro13", 25)))
drafts.append(("hash-index-range-throws", d))

# ---------------------------------------------------------------- 6
d = []
d.append("# Gremlin `drop()` of an element that the traversal reaches twice fails with `RecordNotFoundException`, where TinkerGraph drops it once; the error text sends the user to `CHECK DATABASE FIX`")
d.append("On the graph of the repro (edges a->b twice, a->c, b->d, c->d, and a self-loop on e), `g.V().hasLabel('N').out().drop()` fails on ArcadeDB with `RecordNotFoundException: Record #1:1 not found` and succeeds on TinkerGraph: `out()` reaches `b` and `d` more than once, and the second `remove()` of an element finds its record already gone. The same happens for `g.V().has('name','a').out().drop()` (two parallel edges from `a` to `b`), for `g.V().has('name','e').both().drop()` and `bothE().drop()` on a vertex with a self-loop, and for `g.V().hasLabel('N').bothE().drop()` where every edge is visited from both ends. `javap` of gremlin-core 3.8.2 shows `DropStep` calling `Element.remove()` with no exception handling, and TinkerGraph finishes the same traversals without an error, with every reached element removed once.")
d.append("Through the Gremlin Server a failed drop is rolled back, which is the good part: the graph is unchanged afterwards. The error is the problem. The script path answers `Record #1:1 not found`, and the bytecode path answers `Vertex #1:1 does not exist, so it cannot be deleted: it was reached through a reference to a record that is gone (a stale edge entry, or a RID held past the delete). Retrying cannot make it exist: run CHECK DATABASE FIX ...`. The database is intact (the rolled back state is the starting state): the vertex was removed earlier in the same traversal. Embedded, the failing traversal leaves its first deletions in the open transaction (`[a, d, e] vertices, 1 edges` after the first case in `Repro3`), and `Repro3b` shows that a second thread still sees all four vertices and five edges until the caller decides.")
d.append(f"Code at 33605b752a: [`ArcadeElement.remove`]({BASE}{GP}ArcadeElement.java#L85-L88) calls `graph.deleteElement(this)`, which is [`database.deleteRecord(...)`]({BASE}{GP}ArcadeGraph.java#L617-L619) with no existence check. Related and closed: #8984 (SQL `DELETE` racing a concurrent delete fails with the same exception pair and the same `CHECK DATABASE FIX` advice). This one is deterministic and single-threaded. Searches for `VertexNotFoundException cannot be deleted`, `gremlin drop` and `Gremlin drop idempotent` found no issue about `drop()`.")
d.append("Ours: none, the published benchmark does not run Gremlin.")
d.append("## Repro")
d.append(ENV)
d.append(cmds("Repro3"))
d.append(block(java("Repro3"), "java"))
d.append("Output on Temurin 25 (Temurin 21 identical, checked with `diff`):")
d.append(block(out("repro3", 25)))
d.append("The server side (`Repro3b`, same commands without `tg/`):")
d.append(block(java("Repro3b"), "java"))
d.append("Output on Temurin 25 (Temurin 21 identical):")
d.append(block(out("repro3b", 25)))
drafts.append(("drop-element-reached-twice", d))

# ---------------------------------------------------------------- 7
d = []
d.append("# A BigInteger property value outside the long range is stored as a DOUBLE and reads back with its low digits changed, through Gremlin and through the Document API (12345678901234567890 comes back as 12345678901234567168)")
d.append("`BigInteger` is a valid Gremlin property value and TinkerGraph keeps it. Written to ArcadeDB without a declared property type, a `BigInteger` inside the long range is narrowed to `Integer` or `Long` with its value intact, and one outside the range is stored as `DOUBLE`: `12345678901234567890` reads back as `1.2345678901234567E19`, exactly 12345678901234567168, `9223372036854775808` as 9223372036854775808.0, and `-9223372036854775809` as -9223372036854775808.0 (off by one). Nothing is reported at write time, and SQL `big.type()` says `DOUBLE`.")
d.append("It is not specific to Gremlin: `db.newVertex('Plain').set('big', new BigInteger(\"12345678901234567890\"))` on an undeclared property reads back the same way. #9024 (closed) is the related case of a declared `LONG` property wrapping a `BigInteger`; the undeclared case is different (a silent change to a floating-point type, with the digits lost) and was not covered. The Bolt page documents a conversion of this kind for its own protocol, \"`BigDecimal` and out-of-range `BigInteger` values are down-converted to `double`, which may lose precision\" (bolt.adoc#L152); the pages read here say nothing about it for the Java API or Gremlin.")
d.append(f"Code at 33605b752a: [`Type.java#L162`]({BASE}engine/src/main/java/com/arcadedb/schema/Type.java#L162) maps `BigInteger.class` to `INTEGER` in `TYPES_BY_USERTYPE`. I did not trace where a value outside the range turns into a `Double`.")
d.append("Ours: none, the published benchmark stores no BigInteger values.")
d.append("## Repro")
d.append(ENV)
d.append(cmds("Repro6"))
d.append(block(java("Repro6"), "java"))
d.append("Output on Temurin 25 (Temurin 21 identical, checked with `diff`):")
d.append(block(out("repro6", 25)))
drafts.append(("biginteger-outside-long-becomes-double", d))

# ---------------------------------------------------------------- 8
d = []
d.append("# Gremlin Server: a script request that uses `g` fails when no database existed at plugin start, and it keeps failing after the database is created, although the documentation says `g` is bound to the default database and all databases are available automatically")
d.append("Start a server with the Gremlin plugin and no database, then create a database `mydb` with a vertex. `client.submit(\"g.V().hasLabel('Person').count()\")` fails with `No such property: g for class: Script2` (the default `gremlin-groovy` script language) or, with `language(\"gremlin-lang\")`, with the raw `Cannot invoke \"Object.getClass()\" because \"o\" is null`. Bytecode requests to the same database work: `DriverRemoteConnection.using(cluster, \"mydb\")` and `using(cluster, \"g\")` both count 1, and after they have run the script still fails. If the database exists before the server starts, both script languages return 1.")
d.append(f"The documentation says: \"For script-based Gremlin queries (e.g., via `client.submit()`), the `g` variable is automatically bound to the default database\" ([gremlin.adoc#L180]({DOCS}reference/gremlin/gremlin.adoc#L180)), \"The standard `g` alias automatically maps to the default database\" ([L156]({DOCS}reference/gremlin/gremlin.adoc#L156)) and \"All databases are available automatically\" ([L196]({DOCS}reference/gremlin/gremlin.adoc#L196)). A server that starts the plugin with no database and gets its databases afterwards (Studio, `POST /api/v1/server`, or `getOrCreateDatabase` in an embedded server) never gets `g` for scripts, and the only way out found here is to have the database in place before the start, as the control does.")
d.append("The cause is not traced: the `g` binding of the script engines seems to be fixed when the executor is built (the plugin's `ArcadeGraphManager.getAsBindings()` adds `g` only when a database exists at that time), but I did not read the TinkerPop side to confirm it. Searches for `gremlin g binding`, `gremlin script g not bound new database` and `Gremlin server no database at startup` found nothing.")
d.append("Ours: none, the published benchmark does not run Gremlin.")
d.append("## Repro")
d.append(ENV)
d.append(cmds("Repro2", extra_cp=False, jopts=""))
d.append(block(java("Repro2"), "java"))
d.append("Output on Temurin 25 with the database created after the start (Temurin 21 identical):")
d.append(block(out("repro2", 25)))
d.append("Control, `-Dearly=1` (the database exists before the server starts), Temurin 25 (Temurin 21 identical):")
d.append(block(out("repro2-early", 25)))
drafts.append(("script-g-unbound-without-startup-database", d))

# write
for i, (slug, parts) in enumerate(drafts, 1):
    text = "\n\n".join(parts) + "\n"
    open(f"{H}/draft-{i}-{slug}.md", "w").write(text)
    print(i, slug, len(text))
