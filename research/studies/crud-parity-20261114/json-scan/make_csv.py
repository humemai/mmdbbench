"""Build raw-hits.csv (mechanical grep hits) and uses.csv (classified JSON data paths, anchors resolved by script)."""
import csv
import re
import sys
from pathlib import Path

ROOT = Path.home() / "build-scratch" / "json-scan-src"
OUT = Path(__file__).resolve().parent
PY = "src/arcadedb/"
NL = "native/src/main/java/org/humemai/nativelib/"
BR = "src/java/com/arcadedb/python/"

# ---- 1. raw hits -----------------------------------------------------------------------------------------------
cat_rules = [
    ("python_json_call", re.compile(r"json\.(loads|dumps|load|dump)\b|orjson|object_hook")),
    ("java_json_tree", re.compile(r"JSONObject|JSONArray|toJSON|JsonSerializer")),
    ("java_json_parse", re.compile(r"Json\.(parse|rows|object)")),
    ("error_reply", re.compile(r"errorJson|\"ok\\\":false")),
    ("reply_builder", re.compile(r"replyOf|\"\{\\\"|\bquote\(")),
    ("native_text_read", re.compile(r"string_at|_take\(")),
    ("builder_other", re.compile(r"StringBuilder")),
]
raw_rows = []
for line in (OUT / "raw-hits.txt").read_text().splitlines():
    path, num, text = line.split(":", 2)
    cat = "other"
    for name, rx in cat_rules:
        if rx.search(text):
            cat = name
            break
    raw_rows.append((path, int(num), cat, text.strip()[:220]))
with open(OUT / "raw-hits.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "line", "category", "text"])
    w.writerows(raw_rows)

# ---- 2. classified uses ------------------------------------------------------------------------------------------
_cache = {}


def lines_of(rel):
    if rel not in _cache:
        _cache[rel] = (ROOT / rel).read_text(encoding="utf-8").splitlines()
    return _cache[rel]


misses = []


def site(rel, needle, nth=1):
    hits = [i + 1 for i, t in enumerate(lines_of(rel)) if needle in t]
    if len(hits) < nth:
        misses.append((rel, needle))
        return f"{rel}:?"
    return f"{rel}:{hits[nth - 1]}"


S = site
U = []


def use(id, status, wheel, direction, carries, frequency, size, api, sites, typed_route, kept_for, basis, cost, audit,
        rank="", replacement="", rebuild="", risk="", profile=""):
    novelty = "NEW" if audit.startswith("not in audit") or audit.startswith("not found") or audit.startswith("counting convention") else ("-" if audit == "-" else "IN_AUDIT")
    U.append(dict(id=id, status=status, wheel=wheel, direction=direction, carries=carries, frequency=frequency,
                  size_class=size, user_api=api, sites=" ; ".join(sites), typed_route_exists=typed_route,
                  json_kept_for=kept_for, novelty=novelty, cost_basis=basis, cost_note=cost, audit_item=audit, rank=rank,
                  replacement=replacement, rebuild=rebuild, fidelity_risk=risk, profile_first=profile))


# ---- native wheel: Java to Python
use("N01", "ERROR", "native", "J>P", "error text, class, cause chain (errorJson / {\"ok\":false})", "per failed call",
    "control", "any failing call",
    [S(NL + "ArcadeNative.java", "static String errorJson"), S(PY + "_native/database.py", "reply = json.loads(lib.call(name, *args))"),
     S(PY + "_native/database.py", "raise _error(prefix, json.loads(lib.last_error()))")],
    "no", "error report; the cause chain is structured text", "READ", "only on failure", "-")
use("N02", "BULK-ROWS", "native", "J>P", "query and command result rows (property dict per row, plus a meta array per row: rid, type, v/e/d)",
    "first reply up to 256 rows (_FIRST_BATCH), then 2048 rows per crossing (_NEXT_BATCH); per row inside",
    "bulk", "query()/command() then iterate, to_list, iter_dicts, first, to_json_list",
    [S(NL + "NativeCodec.java", "static boolean appendBatch"), S(NL + "NativeCodec.java", "private static void appendRow"),
     S(NL + "ArcadeNative.java", "private static String batchOf"), S(PY + "_native/codec.py", "def loads_tagged"),
     S(PY + "_native/codec.py", "def loads(text"), S(PY + "_native/database.py", "reply, tagged = loads_tagged(raw, floats)"),
     S(PY + "_native/database.py", "lib.call_bin(\"arcadedb_n_next_bin\"")],
    "partly: columnar readers use binary frames (arcadedb_n_next_col, PR #331); float[] of 8 or more elements ride a float32 tail (flag 4); command id returns as a long (arcadedb_n_cmd)",
    "row-wise API (dict per row); tagged values for DATE, DATETIME, DECIMAL, RID, BigInteger, NaN",
    "READ",
    "per row Java: quote every property name again, format every value into a StringBuilder, plus a meta array (NativeCodec.java:126-160); "
    "per row Python: one dict and one meta list from json.loads, a NativeResult when iterated; when a batch holds ANY tagged value the "
    "object_hook runs once per decoded object (every row dict and every tag), codec.py loads() comment; per reply 5 foreign calls (lib.py:351-379)",
    "R1, R5, R22 neighbours", "6", "binary row batches (frame per batch decoded to column lists, rows built by zip) for typed or wide results; keep JSON for narrow plain rows",
    "native image", "dates, decimals, RIDs, NaN, big ints all need a typed column kind; row order and null handling", "yes: json.loads is C, zip-of-columns is Python per row")
use("N03", "BULK-ROWS", "native", "J>P then P>P", "head of a columnar read: up to 256 JSON-decoded rows re-packed into a frame with a Python-written JSON header",
    "once per to_arrow/to_columns/to_dataframe/to_polars call", "small-bulk (<=256 rows)", "to_arrow, to_columns, to_dataframe, to_polars",
    [S(PY + "_native/colframes.py", "def _head_frame"), S(PY + "_native/colframes.py", "header = json.dumps({\"count\": len(rows)")],
    "yes: the remaining frames come binary", "the first reply is a normal JSON row batch, so the head is converted in Python", "READ",
    "per column: a Python list comprehension over up to 256 rows plus a header dict and json.dumps; double conversion (Java JSON, Python dict, Python frame)",
    "R22", "4", "ask Java for frame 1 directly (arcadedb_n_next_col from the first call), retire _head_frame",
    "native image + PY", "type unification across head and later frames", "yes")
use("N04", "BULK-ROWS", "native", "J>P", "row count (count() walks the whole result)", "per count() call; O(rows)", "bulk", "ResultSet.count()",
    [S(PY + "_native/database.py", "def count(self)"), S(PY + "_native/database.py", "for _ in self:")],
    "no on native; the JVM wheel has RowAccess.countAndClose", "nothing: it is the generic iterator", "READ",
    "every row is JSON-encoded in Java, parsed into a dict and wrapped as a NativeResult just to be counted (database.py:648-653)",
    "8 (R12)", "2", "arcadedb_n_count returning a long; PY partial: count len(batch) without building NativeResult", "native image for full",
    "none (an integer)", "no, the loop is the evidence")
use("N05", "SMALL", "native", "J>P", "transaction state {ok, active, depth, commits}", "per begin, commit, rollback, is_transaction_active, stack mark",
    "control (about 60 bytes)", "begin/commit/rollback, `with db.transaction()`, is_transaction_active",
    [S(NL + "ArcadeNative.java", "private static String txState"), S(PY + "_native/database.py", "def _tx_text"),
     S(PY + "_native/database.py", "return json.loads(text)[\"active\"]"), S(PY + "_native/database.py", "def _transaction_stack_mark")],
    "partly: ok replies are recognised by text prefix so no json.loads on the hot path", "returns a state tuple", "READ",
    "3 entries per transaction, each 4 foreign calls (entry, strlen, FromStringAndSize, free); state reads json.loads",
    "5 (T1); PR #384 open", "3", "return one long (active bit, depth, commits packed) from arcadedb_n_tx", "native image",
    "none", "no, counts are the evidence; measure only to size the win")
use("N06", "CONTROL", "native", "J>P", "database handle on open, info(), close/drop acknowledgements", "per open, close, info",
    "control", "Database.open/create/close/drop, info",
    [S(NL + "ArcadeNative.java", "private static String registered"), S(NL + "ArcadeNative.java", "static CCharPointer info"),
     S(PY + "_native/database.py", "\"arcadedb_n_info\"")],
    "no", "control reply", "READ", "once per open or close", "-")
use("N07", "SMALL", "native", "P>J and J>P", "lookup_by_key: keys and values as JSON, one row back as the standard JSON reply", "per point read",
    "small", "Database.lookup_by_key",
    [S(PY + "_native/codec.py", "def encode_lookup"), S(PY + "_native/database.py", "\"arcadedb_n_lookup\""),
     S(NL + "NativeExtras.java", "arcadedb_n_lookup")],
    "no", "shares the row reply of N02", "READ", "1 entry, 4 to 5 foreign calls, json.dumps of keys plus json.loads of the reply (database.py:1042-1058)",
    "R16 (not top 10)")
use("N08", "SMALL", "native", "P>J", "statement parameters (named dict or positional list) with tagged non-JSON values", "per statement that has arguments",
    "small", "query/command with parameters",
    [S(PY + "_native/codec.py", "def encode_params"), S(NL + "ArcadeNative.java", "Json.parse(p, buf.rawValue(), bufFloats)")],
    "yes for float32 vectors of 8 or more (binary side buffer); one int or str parameter is written directly", "everything else (dates, strings, ints)",
    "READ", "one json.dumps pass with a _prep walk and a default hook per non-JSON value, one Json.parse in Java", "-")
use("N09", "BULK-INGEST", "native", "P>J", "insert_many rows the columnar path refuses (heterogeneous keys, nested values, NaN, big int), as one JSON text per chunk, "
    "or one row at a time through exec_many", "per chunk of commit_every (default 1000) rows", "bulk", "Database.insert_many",
    [S(PY + "_native/database.py", "def _insert_rows_json"), S(PY + "_native/database.py", "payload = json_bulk_dumps_tagged(chunk)"),
     S(PY + "_native/database.py", "payload = json.dumps([_prep_row(r) for r in rows], default=row_default)"),
     S(NL + "ArcadeNative.java", "static CCharPointer insertRows"), S(NL + "BulkOps.java", "Json.rows(b, n, row -> {")],
    "yes: homogeneous rows go columnar by address (insert_rows_columnar)", "the shapes a typed column cannot hold", "READ",
    "per row Python: json.dumps walk with tag hook; Java: streaming Json.rows parse; 1 crossing per chunk", "C1, C3 (not top 10)", "",
    "none worth doing: it is the fallback for shapes columns cannot carry; widen the columnar path instead", "native image", "date/decimal inside lists", "yes")
use("N10", "CONTROL", "native", "P>J", "column header (row count, commit interval, [name, kind, dim] per column) and failure-token id for insert_cols/colp", "per chunk",
    "control", "insert_columns, insert_arrow, insert_dataframe, insert_many columnar",
    [S(PY + "_native/columnar.py", "def header_of"), S(NL + "BulkOps.java", "Json.parse(header)")],
    "the data itself is binary by address", "describes the columns", "READ", "one small json.dumps per chunk", "-")
use("N11", "BULK-INGEST", "native", "P>J and J>P", "GraphBatch create_vertices: rows as JSON, RIDs back as a JSON list of text", "per chunk (commit_every rows)",
    "bulk", "db.graph_batch().create_vertices(...)",
    [S(PY + "_native/extras.py", "def _create_chunk"), S(NL + "NativeExtras.java", "a = Json.object(chars.b, chars.n, \"rows\""),
     S(NL + "NativeExtras.java", "\"{\\\"ok\\\":true,\\\"rids\\\":\"")],
    "float32 vector columns only (arcadedb_n_gb_bin side buffer)", "all other property values", "READ",
    "per row Python: dict walk and tag hook in json.dumps; per vertex Java: RID text built and parsed again by Python", "C17 (not top 10)", "7",
    "frame (insert_cols layout) in, packed long[] of RIDs back", "native image", "same as columnar insert", "yes")
use("N12", "BULK-INGEST", "native", "P>J", "GraphBatch new_edges: source and destination RIDs already as ';'-joined text, per-edge props as JSON", "per chunk",
    "bulk", "db.graph_batch().new_edges(...)", [S(NL + "NativeExtras.java", "case \"new_edges\" -> {"), S(NL + "NativeExtras.java", "newEdgesJoined(batch")],
    "partly (RIDs joined text, not JSON)", "per-edge properties", "READ", "RID text parsed in Java; props via Json.parse", "C21 (not top 10)")
use("N13", "SMALL", "native", "J>P", "GraphBatch single ops (create_vertex rid, flush, close, stats)", "per op", "control", "graph_batch single calls",
    [S(NL + "NativeExtras.java", "\"{\\\"ok\\\":true,\\\"rid\\\":\\\"\""), S(NL + "NativeExtras.java", "\"{\\\"ok\\\":true,\\\"total_edges\\\"")],
    "no", "tiny replies", "READ", "one entry per op", "C19")
use("N14", "BULK-INGEST", "native", "P>J", "async create_record: one JSON op {type, kind, props} per record, plus callbacks", "per record", "per row",
    "AsyncExecutor.create_record", [S(PY + "_native/extras.py", "def create_record"), S(NL + "NativeExtras.java", "case \"create_record\" -> {")],
    "no", "single-record async op", "READ", "per record: json.dumps of props, 1 entry, 4 foreign calls, json.loads of the {ok} reply (extras.py:466-472)",
    "C27 (not top 10)", "8", "a create_records batch entry taking a frame; or buffer in Python and use insert_parallel", "native image", "same as columnar",
    "no, crossings are the evidence")
use("N15", "BULK-INGEST", "native", "P>J", "async insert_parallel rows as one JSON text", "per call", "bulk", "insert_many(parallel=True)",
    [S(PY + "_native/extras.py", "def insert_parallel"), S(NL + "NativeExtras.java", "case \"insert_parallel\" -> {")],
    "columnar parallel header exists (fid token)", "rows the columnar path refuses", "READ", "Json.parse of the whole rows list, one doc per row", "not found in audit table")
use("N16", "SMALL", "native", "P>J", "append_samples: column table by address, JSON header with type, ts kind, text columns", "per call", "control+typed",
    "time series append_samples", [S(PY + "_native/extras.py", "arcadedb_n_async_bin")],
    "yes (numpy int and float columns by address)", "text tag columns and the header", "READ", "per call", "C24")
use("N17", "BULK-CALLBACK", "native", "J>P and P>J", "upcall events: record callbacks of async create/scan_type, command rows, one JSON event per record, reply {v} or {error}",
    "per record", "per row", "AsyncExecutor.scan_type, create_record callbacks, async command",
    [S(NL + "NativeExtras.java", "static void fire("), S(NL + "NativeExtras.java", "case \"scan_type\" -> {"), S(PY + "_native/extras.py", "def _dispatch")],
    "no", "the callback message format", "READ", "per record: NativeCodec.append of the record in Java, loads() in Python, _enc(reply) back, 1 ctypes upcall (scan_type NativeExtras.java:877-884)",
    "not in audit (grep: no match)")
use("N18", "SMALL", "native", "J>P and P>J", "SQL function call from the engine: {k:fn,args} event and {v:value} reply", "per function invocation (per row in a query)",
    "small", "db.register_function(...)", [S(NL + "NativeExtras.java", "A SQL function whose body is a Python callable"), S(PY + "_native/extras.py", "_enc(reply).encode")],
    "no", "arbitrary Python callable", "READ", "JSON encode and decode of arguments and result per invocation", "not in audit")
use("N19", "SMALL", "native", "J>P", "record event payload (before/after create, update, delete): appendRecord as a tagged dict with @rid, @type, @cat", "per write when a listener is registered",
    "small", "db.on_event / record events", [S(NL + "NativeExtras.java", "static void appendRecord"), S(PY + "_native/extras.py", "def _dispatch")],
    "no", "callback message format", "READ", "per written record: full property dump to JSON", "not in audit")
use("N20", "CONTROL", "native", "P>J", "callback and function registration, settings (dbset), import/export settings, server config, vindex build/metadata", "per call, rare",
    "control", "register_function, set settings, import/export, server start, vector index metadata",
    [S(PY + "_native/extras.py", "\"arcadedb_n_cb\""), S(PY + "_native/extras.py", "\"arcadedb_n_dbset\""), S(PY + "_native/extras.py", "text = json.dumps({k: _stringify_import_setting"),
     S(PY + "_native/server.py", "body = json.dumps("), S(NL + "NativeExtras.java", "case \"metadata\" -> {")],
    "no", "configuration documents", "READ", "once per call", "-")
use("N21", "BULK-VECTOR", "native", "P>J and J>P", "approximate vector search: the query vector as a JSON list of d numbers, hits as a JSON list of [rid, score]", "per search",
    "small (d 384 to 1536 numbers in)", "vector index approximate / PQ search",
    [S(PY + "_native/schema_objects.py", "def _run_approximate"), S(NL + "NativeExtras.java", "case \"approximate\" -> {")],
    "yes for the SQL vector path (float32 side buffer in arcadedb_n_exec_bin); not for this entry", "nothing: it is the one text vector input left", "READ",
    "Python: tolist() builds d floats, json.dumps writes d float reprs; Java: Json.parse builds d Numbers, loop floatValue (NativeExtras.java:402-407)",
    "not in audit (grep: no match)", "5", "arcadedb_n_vindex_bin taking a float32 pointer and count; hits as one packed buffer",
    "native image", "none (Java already narrows to float32)", "yes: how often approximate is called in the benchmark lanes")
use("N22", "DIAG", "native", "J>P", "diagnostics, sample dump, facets, ISA flags", "one-off", "control", "arcadedb.diag()",
    [S(PY + "_native/lib.py", "return json.loads(call(\"arcadedb_n_diag\"))"), S(NL + "ArcadeNative.java", "static CCharPointer diag")],
    "no", "diagnostic text", "READ", "one-off", "-")
use("N23", "SMALL", "native", "J>P", "FACETS reply (buckets, meta) for a drained FACETS query", "per FACETS query", "small", "result.facets()",
    [S(NL + "FacetsReply.java", "sb.append(\"{\\\"meta\\\"")], "no", "small structured result", "READ", "per facets read", "not in audit")
use("N24", "BULK-ROWS", "both", "J>P", "the json column kind inside binary column frames (nested lists, maps, RIDs, embedded documents, mixed-type columns): one tagged JSON array per column",
    "per frame, per cell of such a column", "bulk for those columns", "to_arrow, to_columns, to_dataframe, to_polars",
    [S(NL + "ColumnFrames.java", "else if (type.equals(\"json\"))"), S(BR + "ColumnBatcher.java", "else if (type.equals(\"json\"))"),
     S(PY + "_columnar.py", "def decode_columns_frame"), S(PY + "results.py".replace("results.py", "results.py"), "def _typed_json_values")],
    "yes for numbers, strings, dates, decimals, float vectors; none for RID, list, map columns", "values no column kind carries",
    "READ", "per cell: Java appends tagged JSON, Python runs json.loads with object_hook once per column (a Python hook per tag)", "not in audit (grep: no match)", "10",
    "add column kinds: rid (two int64), list of int64/float64 (ragged offsets), keep json for the rest", "native image and bridge jar", "RID text equality, list element types", "yes")
use("N25", "CONTROL", "both", "J>P", "column frame header (count, per column name/type/null bytes/bytes/dim)", "per frame", "control", "columnar readers",
    [S(NL + "ColumnFrames.java", "hdr.append(\"{\\\"name\\\":\""), S(PY + "_columnar.py", "def read_header"), S(BR + "ColumnBatcher.java", "final JSONObject header = new JSONObject();")],
    "it describes the binary frame", "frame description", "READ", "one parse per frame", "-")
use("N26", "CONTROL", "both", "P>J", "column selection spec for frames (list of names)", "per read call", "control", "to_arrow(columns=...)",
    [S(PY + "_native/database.py", "spec = json.dumps(list(columns))"), S(PY + "results.py", "spec = json.dumps(list(columns))"), S(BR + "ColumnBatcher.java", "final JSONArray names = new JSONArray(spec);")],
    "no", "tiny", "READ", "one per call", "-")
use("N27", "SMALL", "native", "J>P", "binary-tail marker: the JSON reply ends in ,\"bin\":N} and Python peeks 40 bytes with string_at to find it", "per reply with flag 4",
    "control", "every query/command on native (flag 4 is the default)", [S(PY + "_native/lib.py", "_TAIL_KEY"), S(PY + "_native/lib.py", "peek = ctypes.string_at"), S(NL + "ArcadeNative.java", "private static CCharPointer withFloatTail")],
    "it IS the typed side channel", "carries floats beside JSON", "READ", "1 extra foreign call per reply (string_at) and a rewrite of the marker byte", "counting convention only in audit")
use("N28", "DEAD", "native", "J>P", "legacy arcadedb_command: rows as JSON via Result.toJSON, JSONArray tree", "no caller in src/arcadedb", "-", "none",
    [S(NL + "ArcadeLib.java", "public static CCharPointer command"), S(NL + "ArcadeLib.java", "rows.put(r.toJSON())")],
    "n/a", "unused entry point (grep over src/arcadedb finds no caller)", "READ", "not on any path", "not in audit")
use("N29", "SMALL", "native", "J>P", "declared property types of the target type, read as a SELECT FROM schema:types query (JSON row reply) on every chunk of a vector or float32 column insert",
    "per chunk (1000 rows) of insert_columns with a vector column", "small, grows with schema size", "insert_columns, insert_arrow, insert_dataframe with a vector column",
    [S(PY + "_native/columnar.py", "def _declared_types"), S(PY + "_native/columnar.py", "class Declared")],
    "no", "reuses the generic query reply", "READ", "1 full query and JSON decode of the schema row per chunk (columnar.py:85-105)", "9 (C10); PR #386 open")
# ---- JVM wheel
use("J01", "BULK-ROWS", "jvm", "J>P", "to_list: a batch of rows as JSON text plus a side array of engine objects for untyped values", "per 1000 rows (_TYPED_BATCH_ROWS)",
    "bulk", "ResultSet.to_list()", [S(BR + "TypedRows.java", "public static Object[] nextRows"), S(PY + "results.py", "rows = json.loads(str(java_batch[0]), object_hook=_typed_hook(side))")],
    "no (the alternatives are per-object JPype calls; JSON text is the cheaper container on JPype)", "dict per row", "READ",
    "per batch: 3 JPype reads then one C json.loads; hook called for every decoded object even when no value is tagged (audit R4)", "1 (R4); PR #382 open",
    "-", "skip the hook when the text carries no tag (the same guard _loads_typed_row has)", "none (PY)", "none")
use("J02", "BULK-ROWS", "jvm", "J>P", "iter_dicts: one row per crossing as a one-element JSON array with side array", "per row", "per row", "ResultSet.iter_dicts()",
    [S(PY + "results.py", "rows = json.loads(", 2), S(PY + "results.py", "java_batch = typed_rows.nextRows(self._java_result_set, 1)")],
    "no", "dict per row", "READ", "per row: 1 nextRows crossing, java_batch[0], java_batch[1], a hook closure, json.loads of a one-row array (3 JPype operations)",
    "1 (R6); PR #382 open")
use("J03", "BULK-ROWS", "jvm", "J>P", "Result.to_dict and Document.to_dict: one row or record as typed JSON", "per row or record read with to_dict", "small",
    "Result.to_dict, Document.to_dict, get_property_names",
    [S(PY + "results.py", "def _loads_typed_row"), S(PY + "results.py", "row = _loads_typed_row(reader.rowJson(self._java_result))"), S(PY + "graph.py", "results._loads_typed_row(reader.documentJson")],
    "the typed alternative is RowAccess.namesAndValues (Object[] pair, one JPype read per value): slower for wide rows by the comments in the code", "wide rows", "READ",
    "1 crossing + 1 array read + 1 string read + C json.loads when no tag (results.py:106-122)", "R8, R10 neighbours (not the same item)")
use("J04", "SMALL", "jvm", "J>P", "property names of a row as a JSON array of text", "per row when names are read", "small", "Result.get_property_names, has_property",
    [S(PY + "results.py", "def _loads_names"), S(BR + "ReaderCalls.java", "public static String rowNames")],
    "no", "avoids one JPype read per name", "READ", "1 crossing + str() + json.loads vs k crossings", "not in audit (grep: no match)")
use("J05", "USER-JSON", "jvm", "J>P", "to_json_list / iter_json_batches: JSON-native values via the engine JSONObject, 10,000 rows per batch", "per batch of 10,000",
    "bulk", "ResultSet.to_json_list(), iter_json_batches()", [S(BR + "RowBatcher.java", "public static String nextJsonBatch"), S(PY + "results.py", "batch = _loads_nonfinite(str(java_batch))")],
    "no", "the user asked for JSON-native values", "READ", "JSONObject tree per row in Java, one str() and one json.loads per batch", "R19", "never remove")
use("J06", "USER-JSON", "jvm", "J>P", "Result.to_json: the engine record JSON", "per call", "small", "Result.to_json()",
    [S(PY + "results.py", "return str(self._java_result.toJSON())")], "no", "user-requested", "READ", "1 crossing", "-", "never remove")
use("J07", "USER-JSON", "native", "J>P then P>P", "to_json_list, iter_json_batches, to_json: JSON-native conversion walk over decoded rows", "per batch / per call",
    "bulk", "to_json_list(), iter_json_batches(), Result.to_json()",
    [S(PY + "_native/database.py", "def to_json_list"), S(PY + "_native/database.py", "return json.dumps(out, default=str"), S(PY + "_native/codec.py", "def json_native")],
    "no", "user-requested", "READ", "the walk runs only when a reply restored a tagged value (database.py:503)", "R18", "never remove")
use("J08", "BULK-INGEST", "jvm", "P>J", "insert_many rows as one JSON text per chunk (10,000 rows), tagged values for date, datetime, Decimal, bytes, numpy and pandas scalars; float vectors as a side matrix",
    "per chunk of 10,000 rows", "bulk", "Database.insert_many, parallel insert_many",
    [S(PY + "core.py", "payload = json_bulk_dumps_tagged(split[0] if split else chunk)"), S(PY + "core.py", "batcher.insertManyJson("),
     S(PY + "core.py", "failures = batcher.insertManyJsonParallel("), S(BR + "DocumentBatcher.java", "final JSONArray rows = new JSONArray(jsonRows);"),
     S(BR + "DocumentBatcher.java", "for (final Map.Entry<String, Object> entry : row.toMap().entrySet())"), S(PY + "type_conversion.py", "def json_bulk_dumps_tagged")],
    "yes: insert_columns, insert_arrow, insert_dataframe call DocumentBatcher.insertColumns (typed arrays, StringColumn, FloatVectors.Matrix)",
    "heterogeneous rows, nested lists and maps, rows that carry shapes columns cannot", "READ",
    "Python per row: screen and one json.dumps with a tag hook; Java per row: JSONArray tree node, toMap() copy, untag per value; 1 crossing per chunk (core.py:946-1001, DocumentBatcher.java:63-76,365-372)",
    "3 (C2)", "1", "route homogeneous chunks through rows_to_columns and DocumentBatcher.insertColumns (exists); keep JSON for shapes columns cannot carry",
    "none (PY)", "date/decimal inside lists, key order, null vs missing, big ints, NaN", "yes, plus a stored-type differential test")
use("J09", "BULK-INGEST", "jvm", "P>J and J>P", "GraphBatch create_vertices: rows as JSON text, RIDs back as one ';'-joined text", "per chunk (_BULK_CHUNK rows)", "bulk",
    "graph_batch().create_vertices", [S(PY + "graph_batch.py", "def _create_vertices_json_bulk"), S(BR + "VertexBatcher.java", "final JSONArray rows = new JSONArray(jsonRows);")],
    "yes: the property-matrix path (JPype Object[][], slower, measured about 2.4x per the code comment)", "the fast path on JPype", "READ",
    "Java per row: JSONArray node, a flat Object[], DocumentBatcher.value; RIDs joined text", "C18 (not top 10)", "9",
    "a ColumnBatcher-style typed insert for vertices (DocumentBatcher.insertColumns already builds vertex types)", "none (PY) or bridge jar", "same as J08", "yes")
use("J10", "BULK-INGEST", "jvm", "P>J", "GraphBatch new_edges: edge properties as JSON text per chunk", "per chunk", "bulk", "graph_batch().new_edges",
    [S(PY + "graph_batch.py", "edge_batcher.newEdgesJson("), S(BR + "EdgeBatcher.java", "final com.arcadedb.serializer.json.JSONArray rows")],
    "no", "edge properties", "READ", "JSONArray tree per chunk", "C21 (not top 10)")
use("J11", "CONTROL", "jvm", "P>J", "vector index metadata JSON for index creation", "per index create", "control", "create_vector_index",
    [S(PY + "core.py", "json_cfg = JSONObject(json.dumps(metadata_cfg))")], "no", "engine takes a JSON config", "READ", "once", "-")
use("J12", "SMALL", "jvm", "J>P", "facet bucket extra attributes (parent, depth, orphan) as JSON text", "per hierarchy bucket", "small", "FACETS result",
    [S(PY + "results.py", "extra = json.loads(str(java_bucket.attributes().toString()))")], "no", "tiny", "READ", "1 crossing + str + json.loads per bucket", "not in audit")
use("J13", "NOT-TRANSFER", "both", "-", "AOT compile manifest and cache files", "per build", "control", "arcadedb.aot",
    [S(PY + "aot.py", "tmp.write_text(json.dumps(data)")], "-", "file format, no Java to Python transfer", "READ", "-", "-")

# fix the two awkward anchors above
for u in U:
    pass

if misses:
    print("MISSING ANCHORS:")
    for m in misses:
        print("  ", m)
    sys.exit(2)

cols = ["id", "status", "wheel", "direction", "carries", "frequency", "size_class", "user_api", "sites", "typed_route_exists",
        "json_kept_for", "novelty", "cost_basis", "cost_note", "audit_item", "rank", "replacement", "rebuild", "fidelity_risk", "profile_first"]
with open(OUT / "uses.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for u in U:
        w.writerow(u)

from collections import Counter
print("raw hits:", len(raw_rows), "files:", len({r[0] for r in raw_rows}))
print("uses:", len(U))
print(Counter(u["status"] for u in U))
