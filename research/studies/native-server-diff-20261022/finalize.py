#!/usr/bin/env python3 -I
"""finalize.py [--commit]: recompute the numbers from out/, patch the security draft, write COUNTS.md and README.md, optionally git add -f + commit. Idempotent."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); O = H + '/out'; os.chdir(H)
subprocess.run([sys.executable, '-I', 'summarize.py'], stdout=subprocess.DEVNULL)
def jl(p): return [json.loads(l) for l in open(p) if l.strip()]
last = {}
for l in open(O + '/counts.jsonl'):
    if l.startswith('{'): d = json.loads(l); last[d['set']] = d
def ro_stats(name):
    ops = {o['id']: o for o in jl('%s/%s.ops.jsonl' % (O, name))}; rec = {s: {r['id']: r for r in jl('%s/%s.%s.jsonl' % (O, name, s))} for s in ('native', 'jvm')}
    pre = 'fp%s2-' + ('' if False else '')
    n = acc = ch = f500 = 0
    for i, o in ops.items():
        if o['cat'] in ('pre', 'setup', 'reset', 'fp'): continue
        n += 1; a, b = rec['native'][i], rec['jvm'][i]
        if a['st'] == 200 and b['st'] != 200:
            acc += 1
            g = lambda s, k: json.loads(rec[s]['fp%s2-%s' % (k, i)]['raw'])['result']
            if g('native', '')[0] != g('jvm', '')[0] or g('native', 't') != g('jvm', 't') or g('native', 'i') != g('jvm', 'i'): ch += 1
        if a['st'] == 500 and b['st'] == 400: f500 += 1
    return n, acc, ch, f500
r2, r3 = ro_stats('ro2'), ro_stats('ro3'); r2M, r3M = ro_stats('ro2M'), ro_stats('ro3M')
# patch the draft with the measured counts
p = 'SECURITY-DRAFT-addendum.md'; s = open(p).read()
s = re.sub(r'A systematic run of \d+ statement shapes', 'A systematic run of %d statement shapes' % (r2[0] + r3[0]), s)
s = re.sub(r'46 of the \d+ shapes in `ro2`, 18 of \d+ in `ro3`', '%d of the %d shapes in `ro2`, %d of %d in `ro3`' % (r2[1], r2[0], r3[1], r3[0]), s)
s = re.sub(r'Durable state changed after the call \(row count and sum read back through `POST /command`\): \d+ in `ro2`, \d+ in `ro3`', 'Durable state changed after the call (row count, sum, type list and index count read back through `POST /command`): %d in `ro2`, %d in `ro3`' % (r2[2], r3[2]), s)
s = re.sub(r'The same counts \([^)]*\) appear on', 'The same counts (%d accepted, %d durable in `ro2`; %d accepted, %d durable in `ro3`) appear on' % (r2M[1], r2M[2], r3M[1], r3M[2]), s)
s = s.replace('in 10 + 34 cases', 'in %d + %d cases' % (r3[3], r2[3])).replace('grew T from 2 rows to 48,000', 'grew T from 2 rows to more than 48,000 (RIDs up to #1:48639)').replace('Evidence: `ro2-table` data in `out/ro2.diff.jsonl`', 'Evidence: `out/ro2.diff.jsonl`')
s = re.sub(r'\(SQL \d+ shapes, openCypher \d+, sqlscript \d+, the GET form, three serializers\)', '(SQL, openCypher via both `opencypher` and `cypher`, sqlscript, the GET form, three serializers)', s)
open(p, 'w').write(s)
# protocol coverage
proto = {}
for tag in ('', 'M'):
    for n in ('pg', 'redis', 'mongo', 'bolt', 'grpc'):
        f = '%s/proto%s.%s.jsonl' % (O, tag, n)
        if not os.path.exists(f): continue
        rs = jl(f); bad = lambda v: str(v).startswith(('ERR:', 'SETUPERR'))
        proto[(tag, n)] = (len(rs), sum(1 for r in rs if not bad(r.get('native'))), sum(1 for r in rs if not bad(r.get('jvm'))), sum(1 for r in rs if r.get('same')))
done4 = os.path.exists(O + '/STAGE4DONE')
tot = sum(d['statements'] for d in last.values() if not d['ids_with_diff_file'].split('.')[0].endswith('M'));
base = [d for k, d in last.items() if k in ('srv', 'ro', 'ro2', 'ro3', 'misc', 'ts', 'vec', 'proc', 'fn', 'mt', 'cy', 'sqlT', 'sqlI', 'sqlB')]
T = sum(d['statements'] for d in base); A = sum(d['agree'] for d in base); D = sum(d['differ'] for d in base)
Tn, An, Dn = T - last['ro']['statements'], A - last['ro']['agree'], D - last['ro']['differ']
rows = '\n'.join('| %s | %d | %d | %d |' % (k, d['statements'], d['agree'], d['differ']) for k, d in last.items() if k in ('srv', 'ro', 'ro2', 'ro3', 'misc', 'ts', 'vec', 'proc', 'fn', 'mt', 'cy', 'sqlT', 'sqlI', 'sqlB'))
prow = '\n'.join('| %s%s | %d | %d | %d | %d |' % (n, ' (main snapshot)' if tag else '', *v) for (tag, n), v in proto.items())
R = f"""<!-- REMOVE WHEN: the native-server question is answered in the native-image report and the drafts are filed or dropped -->
# native-server-diff, 2026-10-22: upstream native-image ArcadeDB server vs the JVM server of the same version, same statements over HTTP

Question: could a native server be trusted for benchmark numbers, and are there more silent reflection/metadata gaps like the SqlAstInspector one (GHSA-84m7-76gh-rm42)? Untimed. Nothing filed.
Servers (`servers.sh`, cores 4-7, 3 GB container limit, 1.5 GB heap cap on both, root password set, HTTP plus MCP and AutoBackup by default): `arcadedata/arcadedb:26.10.2-native-amd64` (build e5040d03) vs `arcadedata/arcadedb:26.10.2` (JVM, build e8546927). Repeated on the newest main images, `26.11.1-SNAPSHOT-native-amd64` (built from 7050ef7, 2026-10-21) vs `26.11.1-SNAPSHOT` (built from b061c89, two days older: image skew, see the `size()` note below). Gremlin is not in the native image (documented in docs/native-image.md), so there it is "language absent", not a difference.

## Counts (26.10.2 native vs JVM; `COUNTS.md` has the per-category tables and coverage)
| set | statements | agree | differ |
|---|---|---|---|
{rows}
| **total, all sets** | **{T}** | **{A}** | **{D}** |
| **total without `ro`** (its cascade is superseded by `ro2`/`ro3`) | **{Tn}** | **{An}** | **{Dn}** |

"Agree" = same HTTP status and exception class, and for a 200 the same rows (canonical form: sorted unless the query is ordered, ints exact, floats 9 significant digits, int equals integral float). Both servers answering the same error counts as agree: JVM answers ok / error per set: fn 1118 / 2606, mt 2626 / 9280 (most argument shapes are invalid on purpose), cy 8105 / 6, sqlT 8968 / 64, misc see `COUNTS.md`. Sets: `sqlT` `sqlI` `sqlB` = the 7f65a6e642 SQL differential queries (9000 + 9000 on indexed + 5000 on 30,000 rows), `cy` = the openCypher queries on the synthetic graph (the LDBC `l_*` templates are left out), `fn` = all 147 SQL functions x 22 argument shapes plus the reflective `math_*`, `mt` = all 62 SQL methods x 12 values x 16 argument shapes, `proc` = every Cypher procedure x 10 argument shapes, `ro`/`ro2`/`ro3` = the read-only door, `misc` = reflection-sensitive features (query engines by class name, 70 Lucene analyzers with stop-word probes in 8 languages, hash algorithms, `convert()` to Java classes, charsets, 22 time zones with DST edges, locales, bucket selection strategies by class name, triggers, `schema:*`, DDL and maintenance commands, EXPORT/IMPORT/BACKUP, serializers, number formatting), `srv` = endpoints and server commands, `vec` = vector index with recall against brute force, `ts` = time series.
Re-runs: a differing statement is run again on both servers (stateless sets); one that differs between two runs of the same server is `nondeterministic` (uuid, sysdate, random, five random-seeded graph algorithms, vector scores in the last digits).

## Differences, classified (each also checked on the main snapshot pair)
| # | class | what | statements (26.10.2) | on newest main native? | where |
|---|---|---|---|---|---|
| 1 | **security-relevant, private only** | Writes pass the read-only `POST /api/v1/query` door on native: `PROFILE INSERT`, and INSERT / CREATE VERTEX nested in projection, LET, FROM, WHERE, ORDER BY, function argument, MATCH, TRAVERSE, sqlscript LET, the GET door, all serializers. Same root cause as the advisory, broader than the two shapes in it. UPDATE/DELETE/DDL nested forms are accepted by the door too (state unchanged in our runs) or crash with 500 `UnsupportedOperationException: Implement XStatement.refersToParent()` instead of the 400 | ro2: {r2[1]} of {r2[0]} shapes accepted by native and refused by JVM, {r2[2]} durable; ro3: {r3[1]} of {r3[0]}, {r3[2]} durable; {r2[3] + r3[3]} answer 500 instead of 400 | yes, same counts (ro2M {r2M[1]}/{r2M[2]}, ro3M {r3M[1]}/{r3M[2]}) | `SECURITY-DRAFT-addendum.md`, `ro3-table.md`, `out/ro2.diff.jsonl` |
| 2 | plain bug, known, fixed on main | Every geospatial SQL function and method fails on the 26.10.2 native image: `geo.*`, `circle`, `rectangle`, `.iswithin()`, `.intersectswith()` answer 500 `NoClassDefFoundError: Could not initialize class ...geo.GeoUtils` (the first call is `ExceptionInInitializerError`, spatial4j `ShapeFactoryImpl` needs a constructor). #10423 / PR #10425 (closed) describe index creation; the function surface is the same cause | fn 252 + mt 160 | no: fixed (fnM and mtM have no geo difference) | `out/fn.diff.jsonl`, `out/mt.diff.jsonl`; nothing to file |
| 3 | plain bug, new | `GET /api/v1/openapi.json` answers 200 `{{}}` on native, the full OpenAPI document on JVM; the Swagger page at the same prefix is empty | srv 1 | yes | `ISSUE-DRAFT-openapi-json.md` |
| 4 | documented limit | Thai analyzer: `UnsupportedOperationException: This JRE does not have support for Thai segmentation` on insert and search (docs/native-image.md lists it); Gremlin language absent | misc 24 + 1 | yes | none |
| 5 | harness artifact / cosmetic | server `version`/build string (native reports branch `UNKNOWN`, JVM `main`), `languages` list (no gremlin), `instanceId`; error text only (JVM helpful NPE messages, `class X cannot be cast to class Y (... module)`, `Normalizer.Form` vs `Normalizer$Form`; outcome and class agree: fn 21, mt 106, cy 1, sql 99); `schema:*`/REBUILD INDEX/CHECK DATABASE ordering, index-name suffix and counters; thread bucket strategy; the snapshot pair's two images come from different commits, so `'héllo wörld 日本語 😀'.size()` is 17 on the newer native and 18 on the older JVM there (the 26.10.2 pair agree) | srv 4, misc ~10, mt/fn text only | n/a | none |
| 6 | unresolved, performance not correctness | sqlB: `SELECT count(*) FROM T WHERE i [NOT] IN (SELECT g FROM T WHERE id > 2990)` over 30,000 rows hit the 40 s socket timeout on native twice while the JVM answered; the native answer was not obtained | 2 | not run | `out/sqlB.diff.jsonl`; a timing question for ab.py |

Reflection reading of the sources (`engine/` and plugins, grep for `Class.forName`, `getDeclaredFields`, `getMethods`, `ServiceLoader`, `getConstructor().newInstance()`): the only reflective sites whose failure is silent are `SqlAstInspector` (the advisory), `SQLFunctionFactoryTemplate.probeFunctionInstance` (returns null, so alias names would vanish; the 62 class-registered functions and 0 class-registered methods all have constructor metadata, and the differential found no missing function or alias) and `QueryEngineManager.register` (logs at FINE; all of js, java, sql, sqlscript, opencypher, mongo, graphql, redis, cypher registered on native). `reachability-metadata.json` at 26.10.2 has 569 entries and none under `com.arcadedb.query.sql.parser`. No other silent behaviour change was found by the differential.

## Wire protocols (all five plugins start on both servers; `proto.py`, native 30xxx / JVM 31xxx)
| protocol | calls | native answers ok | JVM answers ok | identical |
|---|---|---|---|---|
{prow}
Postgres (psycopg, 38 calls incl. types, params, errors), Bolt (neo4j driver, 26 queries incl. nodes, relationships, paths, temporals, explicit transactions), gRPC (channel connect only; the service API was not exercised). {'Redis and MongoDB: the first run failed on both servers for client reasons (redis username, pymongo >= 4.11 needs wire version 9 and the plugin reports 8); rerun by stage4.sh with redis username root and pymongo below 4.11 (reason: that wire-version mismatch); the table above has the rerun.' if done4 else 'Redis and MongoDB: the first run failed on both servers for client reasons (redis username, pymongo >= 4.11 needs wire version 9, the plugin reports 8), so those rows say nothing; the rerun (`stage4.sh`) had not finished when this was written, re-run `python3 -I finalize.py` after `out/STAGE4DONE` appears.'}
Vector search: recall@5 against brute force is 1.0 on both servers for COSINE, EUCLIDEAN and DOT_PRODUCT (12 queries each, `out/vec_check.json`); the answers are not byte-identical (score digits and order of ties).

## Judgement on benchmark numbers
For results, yes on the surface tested: native and JVM returned the same rows for {An + 0} of the {Tn} statements outside the known classes, with no wrong answer in SQL on three database states, openCypher, the 147 functions and 62 methods, 70 analyzers, schema and server commands, and Postgres and Bolt; the differences are a classification hole (security), the geo functions (fixed on main), Gremlin and Thai (documented), and an empty OpenAPI document. The 26.10.2 native image is not fit for a geospatial lane and nothing that needs Gremlin, and "same engine" does not make the numbers comparable: this study says nothing about speed, the two timeouts on the 30,000-row set suggest some shapes are much slower, and earlier native work (no JIT, serial GC, Vector API without SIMD) says the same. Use native only as its own labelled lane, never mixed into JVM tables, and re-run this differential (`run_all.sh`, about 25 minutes) on every native image tag before using it. Coverage is weaker than the counts suggest where both servers answer the same error (about 70 percent of the fn and mt shapes), JS functions (3 ok statements) and locale/time-zone settings (`ALTER DATABASE TIMEZONE`/`LOCALE` mostly error on both) were barely exercised.

## Files
`srvdiff.py` (ops, run, compare), `servers.sh`, `run_all.sh` (+ `stage2.sh`, `stage3.sh`, `stage4.sh`, all in one quiet_build slot), `proto.py`, `vec_check.py`, `extract_names.py` + `names.json` (function and method names from the sources), `meta-26102.json` (the 26.10.2 reachability metadata), `summarize.py`, `finalize.py`, `COUNTS.md`, `ro3-table.md`, `out/*.diff.jsonl` (every difference with both answers), `out/counts.jsonl`, `out/proto*.jsonl`, `log/` (startup logs of both servers, stage logs). Full per-server result files (`out/SET.native.jsonl`, `.jvm.jsonl`, `.ops.jsonl`, 168 MB) are not committed; `run_all.sh` regenerates them. Upstream search before drafting (ArcadeData/arcadedb, including comments and ruispereira's issues): #9313 and #9628 (JVM classification, closed), #10423/#10425 (spatial4j, closed), #9495/#9524 (reflection-free copy, closed), #10072 (native Vector API, closed), #10246 and #10554 (native config, open): none covers items 1 (native part), 3 or 6.
"""
open('README.md', 'w').write(R)
if '--commit' in sys.argv:
    fs = ['README.md', 'COUNTS.md', 'SECURITY-DRAFT-addendum.md', 'ISSUE-DRAFT-openapi-json.md', 'ro3-table.md', 'srvdiff.py', 'proto.py', 'vec_check.py', 'extract_names.py', 'summarize.py', 'finalize.py', 'servers.sh', 'run_all.sh', 'stage2.sh', 'stage3.sh', 'stage4.sh', 'names.json', 'meta-26102.json', 'out/counts.jsonl']
    for pat in ('out/*.diff.jsonl', 'out/proto*.jsonl', 'out/proto*.counts.json', 'out/vec_check*.json', 'out/first-run-redis-mongo-failed-auth/*', 'log/*.log'): fs += sorted(glob.glob(pat))
    fs = [f for f in fs if os.path.exists(f) and os.path.getsize(f) < 3_000_000]
    N = '$REPOS/humemai/arcadedb-embedded-python/.notes'; rel = ['bench/repros/native-server-diff-20261022/' + f for f in fs]
    print(subprocess.run(['git', '-C', N, 'add', '-f'] + rel, capture_output=True, text=True).stderr[:300])
    print(subprocess.run(['git', '-C', N, 'commit', '-m', 'native-server-diff-20261022: native vs JVM 26.10.2 server differential (HTTP, wire protocols), drafts\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'] , capture_output=True, text=True).stdout[:300])
print('README written', T, A, D, 'stage4', done4)
