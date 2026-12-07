# A positional `?` that gets no value binds NULL when the parameters are a Map

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.

Written 2026-11-01 from code only. Nothing here has run; `run.sh` is queued as one MEASURE line (below). Source of the question: `../native-parity-values-20261101/TRIAGE.md` cause S1.

## Reading (answers 1 to 3)

Engine lines are at upstream `e353330c5c` (the jars in `~/build-scratch/jars-e353330c5c/arcadedb-lib`, which contain the #10721 count check, merge `f8ae3a8e7f`). Bindings lines are `origin/main` (`dd45b53`) of `humemai/arcadedb-python`. Our local `engine/` checkout is older than the jars and has no count check, so read the engine with `git show e353330c5c:<path>`.

### 1. What each build passes to the engine

| Python call | JVM build | native build | Engine overload reached |
|---|---|---|---|
| `command("sql", q, {"a": 1})` | `core.py:152-161` (`_through_bridge`, lone `dict` of str keys: `DbCalls.commandNamed`); plain path `_java_parameters` `core.py:390-398` builds a `HashMap`, wrapped as `java.util.Map` | `codec.py:163` (`encode_params`: `values = args`), `:180-184` (`len(values)==1 and Mapping`) sends `{"named": {...}}` | `command(String, String, Map)`: named map |
| `command("sql", q, [{"a": 1}])` | `core.py:374-376` takes the lone list as `values`, then `:390` / `:399-406` sees one mapping: same `java.util.Map` | `codec.py:163` takes the lone list as `values`, `:180-184`: same `{"named": ...}` | same Map overload |
| `command("sql", q, 1)` or `[1]` | `commandPositional` / `Object[]` | `{"pos": [1]}` | `command(String, String, Object...)` |

There is no Python spelling that binds one dict as one positional value: `d`, `[d]` and `(d,)` all collapse to the named map (a dict among two or more arguments is converted as a value by `_convert_args`, `core.py:314-356`). The Java control `new Object[] { map }` (case B3) does bind a map as the value.

Native: `database.py:512/532` (`_exec`) sends the text from `encode_params`; the native side has the same two overloads behind `"named"` and `"pos"`.

### 2. What the engine does

- `LocalDatabase.command(String, String, Map)` (`LocalDatabase.java:2830`) goes to `SQLQueryEngine.command(query, cfg, Map)` (`SQLQueryEngine.java:227-238`): `lookup.mergeParameters(parameters)`, then `context.setInputParameters(bound)`. There is no count or key check on this path. `query(..., Map)` (`:202-210`) is the same.
- `PositionalParameter.getValue` (`PositionalParameter.java:64-69`) starts with `Object result = null` and returns `params.get(key())` only when `params != null`. `bindFromInputParams` (`:72-77`) does `toParsedTree(params.get(key()))`, and `InputParameter.toParsedTree(null)` builds an `Expression` with `isNull = true`. A missing key is therefore bound as NULL. The default `null` is written into `getValue`, so it reads as a lenient default and not as a decision about this case: no comment, no test names it.
- The #10721 fix (`f8ae3a8e7f`, released as 26.11.1) added `Statement.checkPositionalParameterCount` (`Statement.java:389-415`, bounds from `positionalParameterBounds()` `:430-441`) and called it only from the `Object...` overloads (`SQLQueryEngine.java:219` for `query`, `:270` for `command`). Its javadoc says "Values bound by name are not positional and are not counted", and the test pins that for a Map (`Issue10721PositionalParameterCountTest.java:114-115`, `database.query("sql", "... k = :a", Map.of("a", 1, "unused", 2))`). The Map overloads were left out on purpose because a map binds by name; the case "the statement has a `?` and the map has no key for it" was not considered. So: by accident, in the sense that the silent-null that #10721 removed for `Object...` is still there for `Map`, and the commit message of #10721 names it as a bug ("a placeholder with no value was bound to `null`").
- `{"0": v}` is a working way to bind the first `?` through the Map overload, since the key is `String.valueOf(paramNumber)` (`SQLQueryEngine.positionalParameters`, `:271-279` locally). Case B1 checks it. The HTTP and Studio `params` object reaches the same overload.
- Cypher: no `?` exists; `Object...` is turned into alternating key/value pairs (`OpenCypherQueryEngine.convertPositionalParameters`, `:1760-1778`, and a `$x` missing from the map is read by `ParameterExpression`). Whether a missing `$x` is NULL is not read here; cases D1 and D2 print it. It is a different question (an unbound name, not a position).

### 3. What the docs promise

`docs/modules/ROOT/pages/how-to/databases-and-queries.adoc` (Parameters, `origin/main`) does not promise that a lone dict is wrapped. It says: positional is "one `?` per value ... or from one list or tuple", named is "`:name` in the statement and a dict as the one extra argument". It also says "The engine counts exactly: from 26.11.1 it also refuses fewer values than placeholders" and "`db.query` and `db.command` run the bindings' check". Both sentences are true for list and positional calls, and a reader will take them to cover every call: for a lone dict against a `?` neither the engine nor the bindings refuse. Docstrings: `core.py:359-372` (`_java_parameters`: "A lone mapping is the named-parameter map", "[{...}] is still the named map") and `codec.py:170-174`. So the behaviour is documented as a selection rule, and the result for a `?` statement is undocumented and silent.

What a user should get: an error that names the mismatch ("the statement has 1 positional parameter but the map has no key 0; a dict alone is the named map"), because the two readings of `INSERT ... SET v = ?` with `{"a": 1}` (bind the dict, or bind null) are both wrong for the caller, and NULL is the one that loses data.

## Expected output if the engine binds NULL silently

Per JDK (21 and 25 should match; the engine version line is only printed for the record):

```
WRITE A1 insert Map{a:1} | call: ok | T: [k=1 v=absent]
WRITE A2 insert Map{}    | call: ok | T: [k=1 v=absent]
WRITE A3 insert :v with Map{w:1} ... | call: ok | T: [k=1 v=absent]
WRITE A4 insert CONTENT ? with Map{a:1} | call: EXC ... Invalid value for UPDATE CONTENT: null | T: (no rows)
WRITE B1 insert Map{"0":7} ... | call: ok | T: [k=1 v=7:Integer]
WRITE B2 insert positional 1   | call: ok | T: [k=1 v=1:Integer]
WRITE B3 ... Object[]{Map{a:1}} | call: ok | T: [k=1 v={a=1}:...Map]
WRITE B4 insert Object[0] | call: EXC CommandSQLParsingException: The statement has 1 positional parameter but 0 values were passed ...
WRITE B5 insert with no parameter argument | call: ? (printed, not predicted)
WRITE B6 insert positional null | call: ok | T: [k=1 v=absent or null(present)]
READ C1 query Map{x:1} | rows k=[2]   (or [] : what "v = NULL" matches is printed by C6)
READ C2 query Map{}    | same as C1
READ C3 query Map{"0":1} | rows k=[1]
READ C4 query positional 1 | rows k=[1]
READ C5 query Object[0] | EXC ... 1 positional parameter but 0 values
READ C6 positional null | same rows as C1
RESULT posparam REPRODUCED | A1=NULL-STORED B2(control)=bound | ...
```

NOT-REPRODUCED means A1 raised (the engine already refuses); INCONCLUSIVE means the control B2 did not bind or A1 did something else. B5 and C8, D1, D2 are printed for the record, not predicted.

## Recommendation: both, engine first

1. Engine issue (upstream, Java repro = `Repro.java`): "SQL `?` with a Map parameter and no key for it binds NULL; the #10721 count check skips the Map overloads". Proposed fix, small and exact: in `SQLQueryEngine.command(.., Map)` and `query(.., Map)`, after parsing, for each `PositionalParameter` node require `params.containsKey(key())`, and refuse with a `CommandSQLParsingException` that names the missing positions. Use `containsKey`, so an explicit `{"0": null}` still binds null. Count `PositionalParameter` nodes only, not `NamedParameter`: `sequentialParameterNumber` (`Statement.java:415`) also numbers `:name` nodes, and those bind by name. Risk to check in the engine suite before the PR: internal callers that hand a Map to a statement text with `?` and rely on the lenient null (HTTP `params`, triggers, functions, scripts that pass a parent context). File with measurements, open no PR until the owner says so (design decision on whether the Map form may stay lenient).
2. Bindings check, decidable without parsing SQL, both builds, because the engine fix reaches users only on a new engine and the wheel ships an older one on some channels: in `query`/`command` (JVM `core.py` near `refuse_surplus_positionals`, native `_exec`), when the parameters are a lone dict (or a lone one-element list or tuple holding a dict), the language is `sql` or `sqlscript`, the text contains `?`, contains no `:` and no `$` (so no named placeholder can exist), and no key of the dict is a digit string (the `{"0": v}` engine form), raise `TypeError` with the message above. This is an upper-bound style check like `_params.py:_placeholder_bound`: it can only fail to refuse (a `?` plus a `:` somewhere else), and refuses wrongly only when a `?` sits inside a string literal and the dict is then unused anyway. Add the same shared test as in TRIAGE (`INSERT INTO T SET k = 1, v = ?` with `{"a": 1}` and `[{"a": 1}]` raise on both builds), and a note in the Parameters docs: a dict is always the named map, and a map as a value needs a second argument or `{"0": d}`. Also make the docs sentence "the engine counts exactly" say "for positional values".
3. Do not add a way to bind one dict as one positional value in this change (a decision for the owner: `(d,)` and `[d]` cannot be told from the named form today).

## Queue line

```
posparam-null | 1 | 2 | 3 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/positional-param-null-20261101/run.sh > $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/positional-param-null-20261101/run.log 2>&1
```

Before queueing: `Repro.java` is not compiled yet (no builds allowed when it was written); the first thing the run does is `javac`, so a typo shows as NO-RESULT with the compiler error in `~/build-scratch/positional-param-null-20261101/jdk21.log`. Output and the per-JDK databases go to that folder.
