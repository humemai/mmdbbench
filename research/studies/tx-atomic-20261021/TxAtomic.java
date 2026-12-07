// REMOVE WHEN: the tx-atomicity hunt of 2026-10-21 is read and any finding filed or dropped
// java TxAtomic.java DBDIR CASES.jsonl OUT.jsonl [START]   (engine jars on the classpath; cases from gen_tx.py)
// Differential for statement atomicity inside the caller's transaction (upstream #10379, fixed by PR #10413 in LocalDatabase.command/query).
// Per case: reset, setup, begin, [A ok, B fails halfway, (C ok)], then commit / rollback / continue-and-commit / commit by db.transaction(lambda); read the graph back.
// Oracle: the same case run again WITHOUT B (same engine) gives the expected final graph (setup + A + C); for action "rollback" it is the setup graph.
// Classes: ok | half-statement (B's partial effects survive) | lost-good (A or C missing, no abort signalled) | commit-refused (the engine refused the commit
// and the rollback restored the setup graph) | b-no-error (B did not fail, nothing to compare) | error (setup, A or C failed, or harness trouble).
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Document;
import com.arcadedb.event.BeforeRecordCreateListener;
import com.arcadedb.event.BeforeRecordDeleteListener;
import com.arcadedb.event.BeforeRecordUpdateListener;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.google.gson.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

public class TxAtomic {
  // schema declared once (errors are reported in the first output line, they do not stop the run)
  static final String[] PRELUDE = {
    "CREATE VERTEX TYPE A IF NOT EXISTS", "CREATE VERTEX TYPE B IF NOT EXISTS", "CREATE VERTEX TYPE C IF NOT EXISTS", "CREATE VERTEX TYPE M IF NOT EXISTS",
    "CREATE VERTEX TYPE F IF NOT EXISTS", "CREATE VERTEX TYPE Q IF NOT EXISTS", "CREATE VERTEX TYPE T IF NOT EXISTS", "CREATE VERTEX TYPE U IF NOT EXISTS",
    "CREATE VERTEX TYPE V IF NOT EXISTS", "CREATE EDGE TYPE R IF NOT EXISTS", "CREATE EDGE TYPE S IF NOT EXISTS", "CREATE EDGE TYPE E2 IF NOT EXISTS",
    "CREATE PROPERTY U.u INTEGER", "CREATE PROPERTY U.w INTEGER", "ALTER PROPERTY U.w MAX 5", "CREATE INDEX ON U (u) UNIQUE",
    "CREATE PROPERTY V.p STRING", "ALTER PROPERTY V.p MANDATORY true", "CREATE PROPERTY V.q INTEGER",
    "CREATE INDEX ON E2 (`@out`, `@in`) UNIQUE" };
  static final String NQ = "MATCH (n) RETURN labels(n) AS l, properties(n) AS p";
  static final String RQ = "MATCH (a)-[r]->(b) RETURN labels(a) AS al, properties(a) AS ap, type(r) AS t, properties(r) AS rp, labels(b) AS bl, properties(b) AS bp";

  // ---- listener veto: throws (or returns false) on the nth matching record of the armed op/type, only while B runs
  static volatile boolean armed; static volatile String vOp = "", vType = ""; static volatile int vNth; static volatile boolean vFalse;
  static final AtomicInteger vCnt = new AtomicInteger();
  static boolean veto(String op, com.arcadedb.database.Record r) {
    if (!armed || !op.equals(vOp) || !(r instanceof Document)) return true;
    if (!vType.equals(((Document) r).getTypeName())) return true;
    if (vCnt.incrementAndGet() != vNth) return true;
    if (vFalse) return false;
    throw new IllegalStateException("VETO " + op + " #" + vNth);
  }

  static String opt(JsonObject o, String k, String d) { return o.has(k) ? o.get(k).getAsString() : d; }
  static String fmt(Throwable t) {
    Throwable root = t; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
    String m = String.valueOf(t.getMessage()).replace('\n', ' ');
    if (m.length() > 200) m = m.substring(0, 200);
    return t.getClass().getSimpleName() + (root != t ? "<" + root.getClass().getSimpleName() : "") + ": " + m;
  }

  static final class Run { boolean threw; String phase = ""; String err = ""; int rows; }
  static Run run(Database db, JsonObject st) {
    Run o = new Run();
    String lang = st.get("lang").getAsString(), q = st.get("q").getAsString();
    String api = opt(st, "api", "plain"), consume = opt(st, "consume", "drain");
    ResultSet rs = null;
    try {
      o.phase = "command";
      if (api.equals("map")) {
        Map<String, Object> p = new HashMap<>();
        for (Map.Entry<String, JsonElement> e : st.getAsJsonObject("params").entrySet()) p.put(e.getKey(), e.getValue().getAsLong());
        rs = db.command(lang, q, p);
      } else if (api.equals("execute")) rs = db.execute(lang, q);
      else rs = db.command(lang, q);
      o.phase = "iterate";
      if (!consume.equals("none")) while (rs.hasNext()) { rs.next(); o.rows++; if (consume.equals("first") || o.rows > 100000) break; }
      o.phase = "close";
      rs.close(); rs = null;
    } catch (Throwable t) {
      o.threw = true; o.err = fmt(t);
      if (rs != null) try { rs.close(); } catch (Throwable ig) { }
    }
    return o;
  }

  static JsonElement canon(String key, JsonElement e) {
    if (e.isJsonObject()) {
      TreeMap<String, JsonElement> m = new TreeMap<>();
      for (Map.Entry<String, JsonElement> x : e.getAsJsonObject().entrySet()) if (!x.getKey().startsWith("@")) m.put(x.getKey(), canon(x.getKey(), x.getValue()));
      JsonObject o = new JsonObject(); for (Map.Entry<String, JsonElement> x : m.entrySet()) o.add(x.getKey(), x.getValue());
      return o;
    }
    if (e.isJsonArray()) {
      List<JsonElement> l = new ArrayList<>(); for (JsonElement x : e.getAsJsonArray()) l.add(canon(key, x));
      if (key.equals("l") || key.equals("al") || key.equals("bl")) l.sort(Comparator.comparing(JsonElement::toString));
      JsonArray a = new JsonArray(); for (JsonElement x : l) a.add(x);
      return a;
    }
    return e;
  }
  /** The whole graph as sorted canonical strings: nodes by labels + properties, relationships by type, properties and both endpoints (no RIDs). */
  static List<String> graph(Database db) {
    List<String> out = new ArrayList<>();
    try {
      for (String q : new String[]{NQ, RQ}) {
        try (ResultSet rs = db.query("opencypher", q)) {
          while (rs.hasNext()) {
            Result r = rs.next();
            out.add((q == NQ ? "N " : "R ") + canon("", JsonParser.parseString(r.toJSON().toString())));
          }
        }
      }
    } catch (Throwable t) { throw new RuntimeException(t); }
    Collections.sort(out);
    return out;
  }
  static List<String> minus(List<String> a, List<String> b) {
    Map<String, Integer> m = new HashMap<>(); for (String s : b) m.merge(s, 1, Integer::sum);
    List<String> out = new ArrayList<>();
    for (String s : a) { Integer k = m.get(s); if (k != null && k > 0) m.put(s, k - 1); else out.add(s); }
    return out;
  }

  static final class V {
    String setupErr; List<String> pre, inTx, fin; Run a, b, c; boolean aborted, bEffects; String commitErr, graphErr;
  }
  static void body(Database db, JsonObject c, boolean withB, String action, V v) {
    try {
      for (JsonElement el : c.getAsJsonArray("stmts")) {
        JsonObject st = el.getAsJsonObject(); String role = st.get("role").getAsString();
        if (role.equals("B") && !withB) continue;
        if (role.equals("C") && action.equals("rollback")) continue;
        if (!db.isTransactionActive()) break;
        if (role.equals("B")) {
          List<String> before = graph(db);
          if (c.has("veto")) {
            JsonObject vt = c.getAsJsonObject("veto");
            vOp = vt.get("op").getAsString(); vType = vt.get("type").getAsString(); vNth = vt.get("nth").getAsInt(); vFalse = vt.get("mode").getAsString().equals("false");
            vCnt.set(0); armed = true;
          }
          v.b = run(db, st);
          armed = false;
          if (!db.isTransactionActive()) { v.aborted = true; break; }
          v.inTx = graph(db); v.bEffects = !before.equals(v.inTx);
        } else {
          Run r = run(db, st);
          if (role.equals("A")) v.a = r; else v.c = r;
        }
      }
    } catch (Throwable t) { armed = false; v.graphErr = fmt(t); }
  }
  static V variant(Database db, JsonObject c, boolean withB) {
    V v = new V();
    try {
      armed = false;
      db.begin(); db.command("opencypher", "MATCH (n) DETACH DELETE n").close(); db.commit();
      for (JsonElement s : c.getAsJsonArray("setup")) { db.begin(); db.command(s.getAsJsonObject().get("lang").getAsString(), s.getAsJsonObject().get("q").getAsString()).close(); db.commit(); }
      v.pre = graph(db);
    } catch (Throwable t) { v.setupErr = fmt(t); while (db.isTransactionActive()) try { db.rollback(); } catch (Throwable ig) { break; } return v; }
    String action = c.get("action").getAsString();
    try {
      if (action.equals("lambda")) {
        try { db.transaction(() -> body(db, c, withB, action, v)); } catch (Throwable t) { v.commitErr = fmt(t); }
      } else {
        db.begin();
        body(db, c, withB, action, v);
        if (action.equals("rollback")) { if (db.isTransactionActive()) db.rollback(); }
        else if (db.isTransactionActive()) { try { db.commit(); } catch (Throwable t) { v.commitErr = fmt(t); } }
      }
    } finally {
      armed = false;
      while (db.isTransactionActive()) try { db.rollback(); } catch (Throwable ig) { break; }
    }
    try { v.fin = graph(db); } catch (Throwable t) { v.graphErr = fmt(t); }
    return v;
  }

  static JsonArray head(List<String> l) { JsonArray a = new JsonArray(); for (int i = 0; i < Math.min(3, l.size()); i++) a.add(l.get(i).length() > 220 ? l.get(i).substring(0, 220) : l.get(i)); return a; }

  static volatile long caseStart = System.nanoTime(); static volatile String caseId = ""; static PrintWriter PW;
  public static void main(String[] a) throws Exception {
    System.setProperty("java.util.logging.level", "WARNING");
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    int start = a.length > 3 ? Integer.parseInt(a[3]) : 0;
    PW = new PrintWriter(new BufferedWriter(new OutputStreamWriter(new FileOutputStream(a[2], start > 0), StandardCharsets.UTF_8)));
    JsonArray perr = new JsonArray();
    for (String s : PRELUDE) try { db.command("sql", s).close(); } catch (Throwable t) { perr.add(s + " -> " + fmt(t)); }
    db.getEvents().registerListener((BeforeRecordCreateListener) r -> veto("create", r));
    db.getEvents().registerListener((BeforeRecordUpdateListener) r -> veto("update", r));
    db.getEvents().registerListener((BeforeRecordDeleteListener) r -> veto("delete", r));
    JsonObject hdr = new JsonObject(); hdr.addProperty("engine", com.arcadedb.Constants.getVersion()); hdr.add("prelude_errors", perr);
    if (start == 0) { PW.println(hdr); PW.flush(); }
    final long LIMIT = Long.parseLong(System.getenv().getOrDefault("CASE_TIMEOUT_S", "60")) * 1_000_000_000L;
    Thread wd = new Thread(() -> {
      while (true) {
        try { Thread.sleep(1000); } catch (InterruptedException e) { return; }
        if (System.nanoTime() - caseStart > LIMIT) { synchronized (PW) { PW.println("{\"id\":\"" + caseId + "\",\"class\":\"error\",\"note\":\"TIMEOUT\"}"); PW.flush(); } System.exit(3); }
      }
    });
    wd.setDaemon(true); wd.start();
    List<JsonObject> cases = new ArrayList<>();
    try (BufferedReader r = Files.newBufferedReader(Paths.get(a[1]), StandardCharsets.UTF_8)) { String l; while ((l = r.readLine()) != null) if (!l.isBlank()) cases.add(JsonParser.parseString(l).getAsJsonObject()); }
    for (int i = start; i < cases.size(); i++) {
      JsonObject c = cases.get(i); caseId = c.get("id").getAsString(); caseStart = System.nanoTime();
      String action = c.get("action").getAsString(); boolean deferred = c.has("deferred") && c.get("deferred").getAsBoolean();
      JsonObject o = new JsonObject();
      for (String k : new String[]{"id", "tmpl", "mech", "pos", "action"}) o.addProperty(k, opt(c, k, ""));
      V full = variant(db, c, true);
      V base = action.equals("rollback") ? null : variant(db, c, false);   // the oracle: the same case without B
      String cls, note = "";
      List<String> exp = null;
      if (full.setupErr != null || (base != null && base.setupErr != null)) { cls = "error"; note = "setup: " + (full.setupErr != null ? full.setupErr : base.setupErr); }
      else if (full.graphErr != null || (base != null && base.graphErr != null) || full.fin == null || (base != null && base.fin == null)) { cls = "error"; note = "graph: " + full.graphErr + " / " + (base == null ? "" : base.graphErr); }
      else if ((full.a != null && full.a.threw) || (full.c != null && full.c.threw) || (base != null && ((base.a != null && base.a.threw) || (base.c != null && base.c.threw)))) {
        cls = "error"; note = "A or C failed: " + (full.a != null && full.a.threw ? "A " + full.a.err : full.c != null && full.c.threw ? "C " + full.c.err : "base " + (base.a != null && base.a.threw ? base.a.err : base.c.err));
      }
      else if (full.b == null && !full.aborted) { cls = "error"; note = "B did not run"; }
      else if (full.b != null && !full.b.threw && !deferred) { cls = "b-no-error"; }
      else {
        exp = base == null ? full.pre : base.fin;
        if (full.aborted) { cls = full.fin.equals(full.pre) ? "ok" : "half-statement"; note = "aborted the whole transaction"; }
        else if (full.commitErr != null) {
          if (full.fin.equals(full.pre)) { cls = "commit-refused"; if (!full.bEffects && !deferred) note = "spurious: B left nothing visible in the transaction"; }
          else { cls = "half-statement"; note = "commit refused but the graph differs from the setup after rollback"; }
        } else {
          List<String> extra = minus(full.fin, exp), missing = minus(exp, full.fin);
          cls = !extra.isEmpty() ? "half-statement" : !missing.isEmpty() ? "lost-good" : "ok";
          if (!extra.isEmpty()) o.add("extra", head(extra));
          if (!missing.isEmpty()) o.add("missing", head(missing));
          if (!extra.isEmpty() && !missing.isEmpty()) note = "also missing " + missing.size();
        }
      }
      o.addProperty("class", cls); if (!note.isEmpty()) o.addProperty("note", note);
      o.addProperty("aborted", full.aborted);
      if (full.b != null) { o.addProperty("b_threw", full.b.threw); o.addProperty("b_phase", full.b.phase); o.addProperty("b_err", full.b.err); o.addProperty("b_rows", full.b.rows); o.addProperty("b_effects", full.bEffects); }
      if (full.commitErr != null) o.addProperty("commit_err", full.commitErr);
      if (exp != null && full.fin != null) o.addProperty("graph_sizes", "setup " + full.pre.size() + " expected " + exp.size() + " final " + full.fin.size());
      synchronized (PW) { PW.println(o); if (i % 50 == 49) PW.flush(); }
    }
    synchronized (PW) { PW.flush(); }
    db.close(); System.exit(0);
  }
}
