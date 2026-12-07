// REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-graph-20261008 or validity-docs-ts-20261008)
import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.engine.timeseries.ColumnDefinition;
import com.arcadedb.engine.timeseries.TimeSeriesBatch;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.LocalTimeSeriesType;
import com.arcadedb.serializer.json.JSONArray;
import com.arcadedb.serializer.json.JSONObject;
import com.arcadedb.server.ArcadeDBServer;

import java.io.BufferedReader;
import java.io.PrintWriter;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Script-driven differential driver for the validity hunt of the documents and time-series lanes (2026-10-06).
 *   java Hunt <root dir> <script.jsonl> <out.jsonl>
 * The script (one JSON object per line, written by the Python driver) creates the database, loads TSV data the way the lane does (async parallel
 * createRecord for documents, TimeSeriesBatch / appendSamples for native time series), runs SQL (embedded, or over HTTP after "serve"), reopens,
 * settles compaction. Every recorded op writes one JSON line: {id, cols, rows (each value encoded: N, L123, D1.5, S..., B..., M..., O...), err, ms}.
 * The driver is generic: the oracle (DuckDB) lives in the Python side and decides what the answers must be.
 */
public class Hunt {
  static String root, dbPath;
  static Database db;
  static DatabaseFactory factory;
  static ArcadeDBServer server;
  static HttpClient http;
  static String auth;
  static boolean served;
  static PrintWriter out;

  public static void main(final String[] args) throws Exception {
    root = args[0];
    dbPath = root + "/databases/hunt";
    out = new PrintWriter(Files.newBufferedWriter(Paths.get(args[2]), StandardCharsets.UTF_8));
    emit("{\"op\":\"engine\",\"version\":" + jstr(com.arcadedb.Constants.getRawVersion()) + ",\"build\":" + jstr(com.arcadedb.Constants.getBuildNumber())
        + ",\"java\":" + jstr(System.getProperty("java.version")) + ",\"vm\":" + jstr(System.getProperty("java.vm.version")) + ",\"procs\":" + Runtime.getRuntime().availableProcessors() + "}");
    try (BufferedReader r = Files.newBufferedReader(Paths.get(args[1]), StandardCharsets.UTF_8)) {
      String line;
      while ((line = r.readLine()) != null) {
        if (line.isBlank())
          continue;
        final JSONObject op = new JSONObject(line);
        try {
          run(op);
        } catch (final Throwable t) {
          emit("{\"id\":" + jstr(op.getString("id", op.getString("op"))) + ",\"op\":" + jstr(op.getString("op")) + ",\"err\":" + jstr(t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage())) + "}");
        }
        out.flush();
      }
    }
    if (server != null)
      server.stop();
    else if (db != null && db.isOpen())
      db.close();
    out.close();
    System.exit(0);
  }

  static synchronized void emit(final String s) {
    out.println(s);
  }

  static void run(final JSONObject op) throws Exception {
    switch (op.getString("op")) {
    case "fresh" -> {
      factory = new DatabaseFactory(dbPath);
      if (factory.exists())
        factory.open().drop();
      db = factory.create();
    }
    case "sql" -> sql(op);
    case "load" -> load(op);
    case "loadts" -> loadts(op);
    case "load_content" -> loadContent(op);
    case "load_lp" -> loadLp(op);
    case "reopen" -> {
      if (served) {
        server.stop();
        server = null;
        served = false;
      } else {
        db.close();
      }
      factory = new DatabaseFactory(dbPath);
      db = factory.open();
    }
    case "settle" -> settle(op);
    case "serve" -> serve();
    case "unserve" -> {
      server.stop();
      server = null;
      served = false;
      factory = new DatabaseFactory(dbPath);
      db = factory.open();
    }
    case "begin" -> db.begin();
    case "commit" -> {
      try {
        db.commit();
      } catch (final Throwable t) {
        if (db.isTransactionActive())
          db.rollback();
        throw t;
      }
    }
    case "rollback" -> db.rollback();
    case "twin", "load_twin" -> { }
    case "ts_compact", "ts_merge", "ts_blocks" -> {
      final com.arcadedb.engine.timeseries.TimeSeriesEngine eng = ((LocalTimeSeriesType) db.getSchema().getType(op.getString("type"))).getEngine();
      if (op.getString("op").equals("ts_compact"))
        eng.compactAll();
      else if (op.getString("op").equals("ts_merge"))
        eng.mergeSmallBlocks(op.getInt("minSaved", 1));
      final StringBuilder sb = new StringBuilder();
      long total = 0;
      for (int i = 0; i < eng.getShardCount(); i++) {
        final int bc = eng.getShard(i).getSealedStore().getBlockCount();
        total += bc;
        sb.append(i > 0 ? "," : "").append(bc);
      }
      emit("{\"op\":" + jstr(op.getString("op")) + ",\"id\":" + jstr(op.getString("id", op.getString("op"))) + ",\"blocks\":[" + sb + "],\"total\":" + total + "}");
    }
    case "sleep" -> Thread.sleep(op.getInt("ms", 1000));
    case "tsstate" -> {
      final String type = op.getString("type");
      String row;
      long n;
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:types WHERE name = '" + type + "'")) {
        row = rs.hasNext() ? rs.next().toJSON().toString() : "null";
      }
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM " + type)) {
        n = ((Number) rs.next().getProperty("n")).longValue();
      }
      emit("{\"op\":\"tsstate\",\"id\":" + jstr(op.getString("id")) + ",\"count\":" + n + ",\"row\":" + jstr(row) + "}");
    }
    case "stress" -> stress(op);
    case "open" -> {
      factory = new DatabaseFactory(dbPath);
      db = factory.open();
    }
    case "halt" -> {
      emit("{\"op\":\"halt\"}");
      out.flush();
      Runtime.getRuntime().halt(9);
    }
    case "note" -> emit("{\"op\":\"note\",\"text\":" + jstr(op.getString("text")) + "}");
    default -> throw new IllegalArgumentException("unknown op " + op.getString("op"));
    }
  }

  static void serve() throws Exception {
    db.close();
    final ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "hunt-password");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, root);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, root + "/databases");
    server = new ArcadeDBServer(cfg);
    server.start();
    db = server.getDatabase("hunt");
    http = HttpClient.newHttpClient();
    auth = "Basic " + Base64.getEncoder().encodeToString("root:hunt-password".getBytes(StandardCharsets.UTF_8));
    served = true;
  }

  /** Over HTTP the typed-parameter wrappers ({"$int": n}) must go out as the plain JSON value, as a real client would send them. */
  static Object unwrapWire(final Object v) {
    if (v instanceof JSONObject o) {
      if (o.keySet().size() == 1) {
        final String k = o.keySet().iterator().next();
        if (k.equals("$int") || k.equals("$short") || k.equals("$float"))
          return o.get(k);
        if (k.equals("$dec"))
          return new java.math.BigDecimal(o.getString(k));
        if (k.equals("$str"))
          return o.getString(k);
      }
      final JSONObject r = new JSONObject();
      for (final String k : o.keySet())
        r.put(k, unwrapWire(o.get(k)));
      return r;
    }
    if (v instanceof JSONArray a) {
      final JSONArray r = new JSONArray();
      for (int i = 0; i < a.length(); i++)
        r.put(unwrapWire(a.get(i)));
      return r;
    }
    return v;
  }

  static Object conv(final Object v) {
    if (v == null || v == JSONObject.NULL)
      return null;
    if (v instanceof JSONObject o && o.keySet().size() == 1) {
      final String k = o.keySet().iterator().next();
      switch (k) {
      case "$int" -> {
        return (int) o.getLong(k);
      }
      case "$short" -> {
        return (short) o.getLong(k);
      }
      case "$float" -> {
        return (float) o.getDouble(k);
      }
      case "$dec" -> {
        return new java.math.BigDecimal(o.getString(k));
      }
      case "$str" -> {
        return o.getString(k);
      }
      default -> {
      }
      }
    }
    if (v instanceof JSONObject o) {
      final Map<String, Object> m = new LinkedHashMap<>();
      for (final String k : o.keySet())
        m.put(k, conv(o.get(k)));
      return m;
    }
    if (v instanceof JSONArray a) {
      final List<Object> l = new ArrayList<>();
      for (int i = 0; i < a.length(); i++)
        l.add(conv(a.get(i)));
      return l;
    }
    if (v instanceof Integer i)
      return i.longValue();
    if (v instanceof Number n && !(v instanceof Long))
      return n.doubleValue();
    return v;
  }

  static Map<String, Object> params(final JSONObject op) {
    final Map<String, Object> m = new LinkedHashMap<>();
    if (!op.has("params"))
      return m;
    final JSONObject p = op.getJSONObject("params");
    for (final String k : p.keySet())
      m.put(k, conv(p.get(k)));
    return m;
  }

  static void sql(final JSONObject op) throws Exception {
    final String id = op.getString("id");
    final String text = op.getString("text");
    final boolean cmd = op.getBoolean("cmd", false);
    final boolean tx = op.getBoolean("tx", false);
    final String lang = op.getString("lang", "sql");
    final Map<String, Object> params = params(op);
    final long t0 = System.nanoTime();
    final StringBuilder sb = new StringBuilder("{\"id\":" + jstr(id));
    try {
      if (served) {
        final JSONObject body = new JSONObject();
        body.put("language", lang);
        body.put("command", text);
        if (!params.isEmpty())
          body.put("params", unwrapWire(op.getJSONObject("params")));
        if (!cmd)
          body.put("limit", -1);
        final HttpRequest rq = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/" + (cmd ? "command" : "query") + "/hunt"))
            .header("Authorization", auth).header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body.toString())).build();
        final HttpResponse<String> resp = http.send(rq, HttpResponse.BodyHandlers.ofString());
        if (resp.statusCode() != 200) {
          sb.append(",\"err\":").append(jstr("HTTP " + resp.statusCode() + " " + resp.body().substring(0, Math.min(300, resp.body().length()))));
        } else {
          final JSONArray res = new JSONObject(resp.body()).getJSONArray("result");
          sb.append(",\"cols\":");
          final List<String> cols = new ArrayList<>();
          if (res.length() > 0)
            cols.addAll(res.getJSONObject(0).keySet());
          sb.append(jlist(cols)).append(",\"rows\":[");
          for (int i = 0; i < res.length(); i++) {
            if (i > 0)
              sb.append(',');
            final JSONObject row = res.getJSONObject(i);
            sb.append('[');
            int c = 0;
            for (final String col : cols) {
              if (c++ > 0)
                sb.append(',');
              sb.append(jstr(enc(row.has(col) ? row.get(col) : null)));
            }
            sb.append(']');
          }
          sb.append(']');
        }
      } else {
        if (tx)
          db.begin();
        try {
          final String up = text.trim().toUpperCase();
          final boolean wrap = cmd && !db.isTransactionActive() && (up.startsWith("INSERT") || up.startsWith("UPDATE") || up.startsWith("DELETE") || up.startsWith("CREATE VERTEX") || up.startsWith("CREATE EDGE"));
          if (wrap)
            db.begin();
          final ResultSet rs;
          try {
            rs = cmd ? db.command(lang, text, params) : db.query(lang, text, params);
          } catch (final Throwable t) {
            if (wrap && db.isTransactionActive())
              db.rollback();
            throw t;
          }
          final List<String> cols = new ArrayList<>();
          final StringBuilder rows = new StringBuilder();
          int n = 0;
          while (rs.hasNext()) {
            final Result r = rs.next();
            if (n == 0)
              cols.addAll(r.getPropertyNames());
            if (n++ > 0)
              rows.append(',');
            rows.append('[');
            int c = 0;
            for (final String col : cols) {
              if (c++ > 0)
                rows.append(',');
              rows.append(jstr(enc(r.getProperty(col))));
            }
            rows.append(']');
          }
          rs.close();
          if (wrap && db.isTransactionActive())
            db.commit();
          sb.append(",\"cols\":").append(jlist(cols)).append(",\"rows\":[").append(rows).append(']');
        } finally {
          if (tx && db.isTransactionActive())
            db.rollback();
        }
      }
    } catch (final Throwable t) {
      sb.append(",\"err\":").append(jstr(t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage())));
    }
    sb.append(",\"ms\":").append((System.nanoTime() - t0) / 1_000_000).append('}');
    emit(sb.toString());
  }

  static String enc(final Object v) {
    if (v == null || v == JSONObject.NULL)
      return "N";
    if (v instanceof Long || v instanceof Integer || v instanceof Short || v instanceof Byte)
      return "L" + v;
    if (v instanceof Double || v instanceof Float)
      return "D" + v;
    if (v instanceof java.math.BigDecimal b)
      return "M" + b.toPlainString();
    if (v instanceof String s)
      return "S" + s;
    if (v instanceof Boolean b)
      return "B" + b;
    return "O" + v.getClass().getSimpleName() + ":" + v;
  }

  static Object parse(final char kind, final String s) {
    if (s.equals("\\N"))
      return null;
    return switch (kind) {
      case 'S' -> s;
      case 'L' -> Long.parseLong(s);
      case 'I' -> Integer.parseInt(s);
      case 'M' -> new java.math.BigDecimal(s);
      case 'D' -> switch (s) {
        case "NaN" -> Double.NaN;
        case "Infinity" -> Double.POSITIVE_INFINITY;
        case "-Infinity" -> Double.NEGATIVE_INFINITY;
        default -> Double.parseDouble(s);
      };
      default -> throw new IllegalArgumentException("kind " + kind);
    };
  }

  /** Loads a TSV (no header; \N is null) into a document type: async parallel createRecord as the lane does, or synchronous with commits. */
  static void load(final JSONObject op) throws Exception {
    final String type = op.getString("type");
    final String kinds = op.getString("cols");
    final JSONArray names = op.getJSONArray("names");
    final boolean async = op.getString("mode", "async").equals("async");
    final boolean explicitNull = op.getString("nulls", "absent").equals("explicit");
    final int par = op.getInt("par", 3);
    final int commit = op.getInt("commit", 10_000);
    final AtomicInteger failures = new AtomicInteger();
    final String[] first = new String[1];
    long n = 0;
    final long t0 = System.nanoTime();
    if (async) {
      db.async().setParallelLevel(par);
      db.async().setCommitEvery(commit);
    } else
      db.begin();
    try (BufferedReader r = Files.newBufferedReader(Paths.get(op.getString("file")), StandardCharsets.UTF_8)) {
      String line;
      while ((line = r.readLine()) != null) {
        final String[] f = line.split("\t", -1);
        final MutableDocument d = db.newDocument(type);
        for (int i = 0; i < kinds.length(); i++) {
          final Object v = parse(kinds.charAt(i), f[i]);
          if (v != null || explicitNull)
            d.set(names.getString(i), v);
        }
        if (async)
          db.async().createRecord(d, (com.arcadedb.database.async.NewRecordCallback) null, (com.arcadedb.database.async.ErrorCallback) e -> {
            failures.incrementAndGet();
            if (first[0] == null)
              first[0] = chain(e);
          });
        else {
          d.save();
          if (++n % commit == 0) {
            db.commit();
            db.begin();
          }
        }
      }
    }
    if (async)
      db.async().waitCompletion();
    else
      db.commit();
    emit("{\"op\":\"load\",\"type\":" + jstr(type) + ",\"failures\":" + failures.get() + ",\"first\":" + jstr(String.valueOf(first[0])) + ",\"s\":" + (System.nanoTime() - t0) / 1_000_000_000.0 + "}");
  }


  /** The served arm's bulk path: one INSERT INTO T CONTENT :rows per batch (rows as a list of maps), embedded or over HTTP when served. */
  static void loadContent(final JSONObject op) throws Exception {
    final String type = op.getString("type");
    final String kinds = op.getString("cols");
    final JSONArray names = op.getJSONArray("names");
    final int batch = op.getInt("batch", 2000);
    final boolean explicitNull = op.getString("nulls", "absent").equals("explicit");
    final List<Object> rows = new ArrayList<>();
    final long t0 = System.nanoTime();
    long n = 0;
    final String[] err = new String[1];
    try (BufferedReader r = Files.newBufferedReader(Paths.get(op.getString("file")), StandardCharsets.UTF_8)) {
      String line;
      while (true) {
        line = r.readLine();
        if (line != null) {
          final String[] f = line.split("\t", -1);
          final Map<String, Object> m = new LinkedHashMap<>();
          for (int i = 0; i < kinds.length(); i++) {
            final Object v = parse(kinds.charAt(i), f[i]);
            if (v != null || explicitNull)
              m.put(names.getString(i), v);
          }
          rows.add(m);
          n++;
        }
        if (rows.size() >= batch || (line == null && !rows.isEmpty())) {
          try {
            if (served) {
              final JSONObject body = new JSONObject();
              body.put("language", "sql");
              body.put("command", "INSERT INTO " + type + " CONTENT :rows");
              final JSONObject p = new JSONObject();
              p.put("rows", new JSONArray(rows));
              body.put("params", p);
              final HttpRequest rq = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/command/hunt")).header("Authorization", auth)
                  .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body.toString())).build();
              final HttpResponse<String> resp = http.send(rq, HttpResponse.BodyHandlers.ofString());
              if (resp.statusCode() != 200)
                err[0] = "HTTP " + resp.statusCode() + " " + resp.body().substring(0, Math.min(300, resp.body().length()));
            } else {
              db.begin();
              try {
                db.command("sql", "INSERT INTO " + type + " CONTENT :rows", Map.of("rows", rows)).close();
                db.commit();
              } catch (final Throwable t) {
                if (db.isTransactionActive())
                  db.rollback();
                err[0] = t.getClass().getSimpleName() + ": " + t.getMessage();
              }
            }
          } catch (final Throwable t) {
            err[0] = t.getClass().getSimpleName() + ": " + t.getMessage();
          }
          rows.clear();
        }
        if (line == null)
          break;
      }
    }
    emit("{\"op\":\"load_content\",\"type\":" + jstr(type) + ",\"rows\":" + n + ",\"err\":" + jstr(String.valueOf(err[0])) + ",\"s\":" + (System.nanoTime() - t0) / 1_000_000_000.0 + "}");
  }


  /** The served TS arm's ingest: InfluxDB line protocol to POST /api/v1/ts/hunt/write?precision=..., floats as Python's float() prints them. */
  static void loadLp(final JSONObject op) throws Exception {
    final String type = op.getString("type");
    final String prec = op.getString("precision", "s");
    final int batch = op.getInt("batch", 100_000);
    final long div = prec.equals("s") ? 1000 : 1;
    final StringBuilder sb = new StringBuilder();
    final String[] err = new String[1];
    int in = 0;
    long n = 0;
    final long t0 = System.nanoTime();
    try (BufferedReader r = Files.newBufferedReader(Paths.get(op.getString("file")), StandardCharsets.UTF_8)) {
      String line;
      while (true) {
        line = r.readLine();
        if (line != null) {
          final String[] f = line.split("\t", -1);
          final long ts = Long.parseLong(f[0]);
          if (ts % div != 0)
            throw new IllegalArgumentException("timestamp " + ts + " not a multiple of the precision");
          final StringBuilder fields = new StringBuilder();
          final String[] fn = { "uu", "us", "ui" };
          for (int i = 0; i < 3; i++) {
            if (f[2 + i].equals("\\N"))
              continue;
            if (fields.length() > 0)
              fields.append(',');
            fields.append(fn[i]).append('=').append(Double.parseDouble(f[2 + i]));
          }
          sb.append(type).append(",host=").append(f[1]).append(' ').append(fields).append(' ').append(ts / div).append('\n');
          in++;
          n++;
        }
        if (in >= batch || (line == null && in > 0)) {
          final HttpRequest rq = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/ts/hunt/write?precision=" + prec)).header("Authorization", auth)
              .header("Content-Type", "text/plain").POST(HttpRequest.BodyPublishers.ofString(sb.toString())).build();
          final HttpResponse<String> resp = http.send(rq, HttpResponse.BodyHandlers.ofString());
          if (resp.statusCode() / 100 != 2)
            err[0] = "HTTP " + resp.statusCode() + " " + resp.body().substring(0, Math.min(300, resp.body().length()));
          sb.setLength(0);
          in = 0;
        }
        if (line == null)
          break;
      }
    }
    emit("{\"op\":\"load_lp\",\"type\":" + jstr(type) + ",\"rows\":" + n + ",\"err\":" + jstr(String.valueOf(err[0])) + ",\"s\":" + (System.nanoTime() - t0) / 1_000_000_000.0 + "}");
  }


  /**
   * Repeats a list of queries for a number of seconds on several threads (embedded, outside a transaction, so the parallel scan is eligible) and records, per
   * query, every distinct answer (a 64-bit digest of its encoded rows) with its count and the first rows of the first time it was seen. The point: answers
   * that must not change while the maintenance scheduler compacts the mutable tail into sealed blocks.
   */
  static void stress(final JSONObject op) throws Exception {
    final JSONArray texts = op.getJSONArray("texts");
    final int seconds = op.getInt("seconds", 60);
    final int threads = op.getInt("threads", 2);
    final int keep = op.getInt("keep", 100);
    final int nq = texts.length();
    final boolean[] unordered = new boolean[nq];
    if (op.has("unordered")) {
      final JSONArray u = op.getJSONArray("unordered");
      for (int i = 0; i < nq; i++)
        unordered[i] = Boolean.TRUE.equals(u.get(i)) || "true".equals(String.valueOf(u.get(i)));
    }
    final Map<Long, Integer>[] counts = new Map[nq];
    final Map<Long, String>[] samples = new Map[nq];
    for (int i = 0; i < nq; i++) {
      counts[i] = new HashMap<>();
      samples[i] = new HashMap<>();
    }
    final long[] iters = new long[nq];
    final String[] firstErr = new String[nq];
    final long deadline = System.currentTimeMillis() + seconds * 1000L;
    final List<Thread> ts = new ArrayList<>();
    final long t0 = System.nanoTime();
    final List<String> settleLog = Collections.synchronizedList(new ArrayList<>());
    for (int t = 0; t < threads; t++) {
      final int tid = t;
      final Thread th = new Thread(() -> {
        int i = tid;
        while (System.currentTimeMillis() < deadline) {
          final int q = i++ % nq;
          try (ResultSet rs = db.query("sql", texts.getString(q))) {
            long h = 1469598103934665603L;
            long rowSum = 0;
            final StringBuilder sb = new StringBuilder("[");
            int n = 0;
            List<String> cols = null;
            while (rs.hasNext()) {
              final Result r = rs.next();
              if (cols == null)
                cols = new ArrayList<>(r.getPropertyNames());
              if (n < keep) {
                if (n > 0)
                  sb.append(',');
                sb.append('[');
              }
              int c = 0;
              long rh = 1469598103934665603L;
              for (final String col : cols) {
                final String e = enc(r.getProperty(col));
                for (int k = 0; k < e.length(); k++)
                  rh = (rh ^ e.charAt(k)) * 1099511628211L;
                rh = (rh ^ '|') * 1099511628211L;
                if (n < keep) {
                  if (c > 0)
                    sb.append(',');
                  sb.append(jstr(e));
                }
                c++;
              }
              if (unordered[q])
                rowSum += rh * 0x9E3779B97F4A7C15L + (rh >>> 29);
              else
                h = (h ^ rh) * 1099511628211L;
              if (n < keep)
                sb.append(']');
              n++;
            }
            if (unordered[q])
              h = rowSum ^ n;
            sb.append(']');
            final String sample = "{\"cols\":" + jlist(cols == null ? List.of() : cols) + ",\"rows\":" + sb + ",\"n\":" + n + "}";
            synchronized (counts[q]) {
              iters[q]++;
              counts[q].merge(h, 1, Integer::sum);
              samples[q].putIfAbsent(h, sample);
            }
          } catch (final Throwable e) {
            synchronized (counts[q]) {
              iters[q]++;
              if (firstErr[q] == null)
                firstErr[q] = e.getClass().getSimpleName() + ": " + e.getMessage();
            }
          }
        }
      });
      th.start();
      ts.add(th);
    }
    for (final Thread th : ts)
      th.join();
    final StringBuilder sb = new StringBuilder("{\"op\":\"stress\",\"id\":" + jstr(op.getString("id")) + ",\"seconds\":" + (System.nanoTime() - t0) / 1_000_000_000.0 + ",\"queries\":[");
    for (int q = 0; q < nq; q++) {
      if (q > 0)
        sb.append(',');
      sb.append("{\"text\":").append(jstr(texts.getString(q))).append(",\"iters\":").append(iters[q]).append(",\"err\":").append(jstr(String.valueOf(firstErr[q]))).append(",\"answers\":[");
      int a = 0;
      for (final Map.Entry<Long, Integer> e : counts[q].entrySet()) {
        if (a++ > 0)
          sb.append(',');
        sb.append("{\"digest\":\"").append(Long.toHexString(e.getKey())).append("\",\"count\":").append(e.getValue()).append(",\"sample\":").append(samples[q].get(e.getKey())).append('}');
      }
      sb.append("]}");
    }
    sb.append("]}");
    emit(sb.toString());
  }

  /** Native TIMESERIES load: columns ts(ms), then the type's tags and fields in declaration order; kinds like load(). */
  static void loadts(final JSONObject op) throws Exception {
    final String type = op.getString("type");
    final String kinds = op.getString("cols"); // first char is the timestamp (L), then tags/fields
    final int chunk = op.getInt("chunk", 100_000);
    final boolean primitive = op.getBoolean("primitive", true);
    final LocalTimeSeriesType lt = (LocalTimeSeriesType) db.getSchema().getType(type);
    final List<ColumnDefinition> columns = lt.getTsColumns();
    final int nc = kinds.length() - 1;
    final List<String[]> rows = new ArrayList<>();
    final long t0 = System.nanoTime();
    try (BufferedReader r = Files.newBufferedReader(Paths.get(op.getString("file")), StandardCharsets.UTF_8)) {
      String line;
      while (true) {
        line = r.readLine();
        if (line != null)
          rows.add(line.split("\t", -1));
        if (rows.size() >= chunk || (line == null && !rows.isEmpty())) {
          flushTs(type, columns, kinds, nc, rows, primitive);
          rows.clear();
        }
        if (line == null)
          break;
      }
    }
    db.async().waitCompletion();
    emit("{\"op\":\"loadts\",\"type\":" + jstr(type) + ",\"s\":" + (System.nanoTime() - t0) / 1_000_000_000.0 + "}");
  }

  static void flushTs(final String type, final List<ColumnDefinition> columns, final String kinds, final int nc, final List<String[]> rows, final boolean primitive) {
    final int n = rows.size();
    final long[] ts = new long[n];
    for (int i = 0; i < n; i++)
      ts[i] = Long.parseLong(rows.get(i)[0]);
    if (primitive) {
      final TimeSeriesBatch b = new TimeSeriesBatch(columns, n);
      for (final long t : ts)
        b.addRow(t);
      for (int c = 0; c < nc; c++)
        for (int i = 0; i < n; i++) {
          final Object v = parse(kinds.charAt(c + 1), rows.get(i)[c + 1]);
          if (v == null)
            continue;
          if (v instanceof Double d)
            b.setDouble(i, c, d);
          else if (v instanceof Long l)
            b.setLong(i, c, l);
          else
            b.setString(i, c, (String) v);
        }
      db.async().appendSamples(type, b);
    } else {
      final Object[][] cols = new Object[nc][n];
      for (int c = 0; c < nc; c++)
        for (int i = 0; i < n; i++)
          cols[c][i] = parse(kinds.charAt(c + 1), rows.get(i)[c + 1]);
      db.async().appendSamples(type, ts, cols);
    }
  }

  static void settle(final JSONObject op) throws Exception {
    final String type = op.getString("type");
    final long deadline = System.currentTimeMillis() + op.getInt("maxs", 150) * 1000L;
    long left = -1;
    while (true) {
      long total = 0;
      boolean seen = false;
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:types WHERE name = '" + type + "'")) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          final Object shards = r.getProperty("shards");
          if (shards instanceof Collection<?> c)
            for (final Object sh : c) {
              final String s = String.valueOf(sh);
              final java.util.regex.Matcher m = java.util.regex.Pattern.compile("mutableSamples\"?\\s*[:=]\\s*(\\d+)").matcher(s);
              if (m.find()) {
                seen = true;
                total += Long.parseLong(m.group(1));
              } else if (sh instanceof Map<?, ?> mm && mm.get("mutableSamples") != null) {
                seen = true;
                total += ((Number) mm.get("mutableSamples")).longValue();
              }
            }
        }
      }
      left = seen ? total : -1;
      if (left == 0 || System.currentTimeMillis() > deadline)
        break;
      Thread.sleep(1000);
    }
    emit("{\"op\":\"settle\",\"type\":" + jstr(type) + ",\"mutableLeft\":" + left + "}");
  }

  static String chain(final Throwable t) {
    final StringBuilder b = new StringBuilder();
    for (Throwable c = t; c != null; c = c.getCause())
      b.append(c.getClass().getSimpleName()).append(": ").append(String.valueOf(c.getMessage()).replaceAll("\\s+", " ")).append(" <- ");
    return b.length() > 600 ? b.substring(0, 600) : b.toString();
  }

  static String jstr(final String s) {
    final StringBuilder b = new StringBuilder("\"");
    for (int i = 0; i < s.length(); i++) {
      final char c = s.charAt(i);
      switch (c) {
      case '"' -> b.append("\\\"");
      case '\\' -> b.append("\\\\");
      case '\n' -> b.append("\\n");
      case '\r' -> b.append("\\r");
      case '\t' -> b.append("\\t");
      default -> {
        if (c < 0x20)
          b.append(String.format("\\u%04x", (int) c));
        else
          b.append(c);
      }
      }
    }
    return b.append('"').toString();
  }

  static String jlist(final List<String> l) {
    final StringBuilder b = new StringBuilder("[");
    for (int i = 0; i < l.size(); i++) {
      if (i > 0)
        b.append(',');
      b.append(jstr(l.get(i)));
    }
    return b.append(']').toString();
  }
}
