// REMOVE WHEN: candidates filed or dropped. PR 10114: createRecord statistic, CREATE PROPERTY (attr null), expression-subquery heap cap.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.DatabaseInternal;
import com.arcadedb.graph.MutableVertex;
import java.util.*;

public class P10114_Stats_Property_Cap {
  static Database db;
  static int bad = 0;
  static void line(String name, Object actual, Object expected) {
    boolean ok = Objects.equals(String.valueOf(actual), String.valueOf(expected));
    if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD"));
  }
  static long stat() { return ((Number) ((DatabaseInternal) db).getStats().get("createRecord")).longValue(); }
  static long records() { long n = 0; for (var t : db.getSchema().getTypes()) n += db.countType(t.getName(), false); return n; }
  static void sql(String s) { db.command("sql", s).close(); }
  static void cy(String s) { db.command("opencypher", s).close(); }
  /** Runs op in a committed transaction; returns {delta of the createRecord stat, delta of stored records}. */
  static String measure(Runnable op) {
    long s0 = stat(), r0 = records();
    try { db.transaction(op::run); } catch (Exception e) { return "EXC " + e.getClass().getSimpleName() + " stat+" + (stat() - s0) + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(90, String.valueOf(e.getMessage()).length())); }
    return (stat() - s0) + "/" + (records() - r0);
  }
  static String propJson(String type, String prop) { return db.getSchema().getType(type).getProperty(prop).toJSON().toString(); }
  static String tryRun(Runnable r) { try { r.run(); return "ok"; } catch (Exception e) { return "EXC " + e.getClass().getSimpleName(); } }

  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    sql("CREATE DOCUMENT TYPE D"); sql("CREATE VERTEX TYPE V"); sql("CREATE EDGE TYPE E"); sql("CREATE PROPERTY E.w LONG");
    sql("CREATE VERTEX TYPE U"); sql("CREATE PROPERTY U.k LONG"); sql("CREATE INDEX ON U (k) UNIQUE");
    sql("CREATE VERTEX TYPE M"); sql("CREATE PROPERTY M.m STRING (mandatory true)");
    final MutableVertex[] vs = new MutableVertex[2];
    db.transaction(() -> { vs[0] = db.newVertex("V").save(); vs[1] = db.newVertex("V").save(); });
    final String r0 = vs[0].getIdentity().toString(), r1 = vs[1].getIdentity().toString();

    // ---- A: createRecord statistic. expected = records the database really stored (second number)
    String[][] ops = {
      {"java newDocument 3", null}, {"sql INSERT 3 docs", null}, {"sql INSERT CONTENT array", null}, {"sql INSERT FROM SELECT", null},
      {"sql CREATE VERTEX", null}, {"sql CREATE EDGE (no props)", null}, {"sql CREATE EDGE (props)", null}, {"java newEdge no props", null},
      {"java newEdge props", null}, {"cypher CREATE 2 vertices+edge", null}, {"cypher UNWIND CREATE 3", null}, {"cypher MERGE new", null},
      {"cypher MERGE existing", null}, {"sql UPDATE UPSERT insert", null}, {"sql UPDATE UPSERT existing", null},
      {"sql INSERT mandatory missing (refused)", null}, {"sql INSERT unique duplicate (refused)", null}, {"sql INSERT unique dup, nothing else", null},
      {"async createRecord 2", null}, {"sql INSERT RETURN", null}, {"sql CREATE VERTEX CONTENT", null}, {"sql MOVE VERTEX", null}, {"db.newVertex().save() twice", null}
    };
    db.transaction(() -> sql("INSERT INTO U SET k = 1"));
    Map<String, Runnable> m = new LinkedHashMap<>();
    m.put(ops[0][0], () -> { for (int i = 0; i < 3; i++) db.newDocument("D").set("x", i).save(); });
    m.put(ops[1][0], () -> sql("INSERT INTO D SET x = 1"));
    m.put(ops[2][0], () -> sql("INSERT INTO D CONTENT [{\"x\":1},{\"x\":2}]"));
    m.put(ops[3][0], () -> sql("INSERT INTO D FROM SELECT x FROM D LIMIT 2"));
    m.put(ops[4][0], () -> sql("CREATE VERTEX V SET n = 1"));
    m.put(ops[5][0], () -> sql("CREATE EDGE E FROM " + r0 + " TO " + r1));
    m.put(ops[6][0], () -> sql("CREATE EDGE E FROM " + r0 + " TO " + r1 + " SET w = 5"));
    m.put(ops[7][0], () -> db.lookupByRID(vs[0].getIdentity(), true).asVertex().newEdge("E", db.lookupByRID(vs[1].getIdentity(), true).asVertex()));
    m.put(ops[8][0], () -> db.lookupByRID(vs[0].getIdentity(), true).asVertex().newEdge("E", db.lookupByRID(vs[1].getIdentity(), true).asVertex(), "w", 7));
    m.put(ops[9][0], () -> cy("CREATE (:V {n:1})-[:E]->(:V {n:2})"));
    m.put(ops[10][0], () -> cy("UNWIND [1,2,3] AS i CREATE (:V {n:i})"));
    m.put(ops[11][0], () -> cy("MERGE (:V {n:9001})"));
    m.put(ops[12][0], () -> cy("MERGE (:V {n:9001})"));
    m.put(ops[13][0], () -> sql("UPDATE V SET n = 777 UPSERT WHERE n = 777"));
    m.put(ops[14][0], () -> sql("UPDATE V SET n = 777 UPSERT WHERE n = 777"));
    m.put(ops[15][0], () -> sql("INSERT INTO M SET other = 1"));
    m.put(ops[16][0], () -> sql("INSERT INTO U SET k = 1"));
    m.put(ops[17][0], () -> sql("INSERT INTO U SET k = 2"));
    m.put(ops[18][0], () -> { for (int i = 0; i < 2; i++) db.newDocument("D").set("x", i).save(); });
    m.put(ops[19][0], () -> { db.command("sql", "INSERT INTO D SET x = 5 RETURN @this").close(); });
    m.put(ops[20][0], () -> sql("CREATE VERTEX V CONTENT {\"n\":5}"));
    m.put(ops[22][0], () -> { var v = db.newVertex("V"); v.save(); v.set("n", 3); v.save(); });
    for (var e : m.entrySet()) {
      String r = measure(e.getValue());
      if (r.startsWith("EXC")) { System.out.println("CASE stat " + e.getKey() + " | actual=" + r + " | expected=n/a"); continue; }
      String[] p = r.split("/");
      line("stat delta vs stored records: " + e.getKey(), p[0], p[1]);
    }
    // async create
    long s0 = stat(), r00 = records();
    try { db.async().createRecord(db.newDocument("D").set("x", 1), x -> {}); db.async().waitCompletion(); } catch (Exception e) { System.out.println("async EXC " + e); }
    line("stat delta vs stored records: async().createRecord", stat() - s0, records() - r00);

    // ---- B: CREATE PROPERTY (attr null) vs ALTER PROPERTY attr null; both must equal a plain property
    String[] attrs = {"readonly", "mandatory", "notnull", "hidden", "external", "compression", "max", "min", "default", "regexp"};
    int n = 0;
    for (String attr : attrs) for (String nul : new String[] {"null", "NULL", "Null"}) {
      String ty = (attr.equals("max") || attr.equals("min")) ? "LONG" : "STRING";
      String plain = "PL" + n, c = "CR" + n, al = "AL" + n; n++;
      sql("CREATE DOCUMENT TYPE " + plain); sql("CREATE PROPERTY " + plain + ".a " + ty);
      sql("CREATE DOCUMENT TYPE " + c); sql("CREATE DOCUMENT TYPE " + al); sql("CREATE PROPERTY " + al + ".a " + ty);
      String rc = tryRun(() -> sql("CREATE PROPERTY " + c + ".a " + ty + " (" + attr + " " + nul + ")"));
      String ra = tryRun(() -> sql("ALTER PROPERTY " + al + ".a " + attr.toUpperCase() + " " + nul));
      String jp = propJson(plain, "a");
      String jc = rc.equals("ok") ? propJson(c, "a") : rc;
      String ja = ra.equals("ok") ? propJson(al, "a") : ra;
      if (rc.equals("ok") && ja.startsWith("EXC")) { System.out.println("CASE CREATE accepts but ALTER refuses " + attr + " " + nul + " | " + ja + " | CREATE json=" + jc); }
      line("CREATE PROPERTY (" + attr + " " + nul + ") equals plain property", jc.replace(c, plain), jp);
      if (!ra.startsWith("EXC")) line("ALTER PROPERTY " + attr + " " + nul + " equals plain property", ja.replace(al, plain), jp);
      else System.out.println("CASE ALTER PROPERTY " + attr + " " + nul + " | actual=" + ra + " | expected=ok (info only)");
    }
    // text literal null stays text: 'null' is a four character value for regexp/default
    sql("CREATE DOCUMENT TYPE TXT"); sql("CREATE PROPERTY TXT.a STRING (regexp 'null', default 'null')");
    System.out.println("INFO TXT json " + propJson("TXT", "a"));
    sql("CREATE DOCUMENT TYPE TXT2"); sql("CREATE PROPERTY TXT2.a STRING"); sql("ALTER PROPERTY TXT2.a REGEXP 'null'"); sql("ALTER PROPERTY TXT2.a DEFAULT 'null'");
    line("CREATE (regexp 'null', default 'null') equals ALTER with the same text", propJson("TXT", "a").replace("TXT", "X"), propJson("TXT2", "a").replace("TXT2", "X"));
    // values: CREATE and ALTER must read the same value
    String[][] vals = {{"STRING", "default", "'abc'"}, {"STRING", "default", "abc"}, {"LONG", "default", "5"}, {"LONG", "default", "1+1"}, {"LONG", "min", "-3"},
        {"LONG", "max", "10"}, {"STRING", "max", "5"}, {"STRING", "min", "2"}, {"STRING", "regexp", "'[a-z]+'"}, {"DATETIME", "default", "sysdate()"}, {"DATE", "max", "'2020-01-01'"},
        {"BOOLEAN", "default", "false"}, {"STRING", "mandatory", "false"}, {"STRING", "mandatory", "true"}, {"STRING", "notnull", "1"}, {"STRING", "readonly", "'true'"}};
    for (String[] v : vals) {
      String c = "VC" + n, al = "VA" + n; n++;
      sql("CREATE DOCUMENT TYPE " + c); sql("CREATE DOCUMENT TYPE " + al); sql("CREATE PROPERTY " + al + ".a " + v[0]);
      String rc = tryRun(() -> sql("CREATE PROPERTY " + c + ".a " + v[0] + " (" + v[1] + " " + v[2] + ")"));
      String ra = tryRun(() -> sql("ALTER PROPERTY " + al + ".a " + v[1].toUpperCase() + " " + v[2]));
      String jc = rc.equals("ok") ? propJson(c, "a").replace(c, "X") : rc, ja = ra.equals("ok") ? propJson(al, "a").replace(al, "X") : ra;
      line("CREATE vs ALTER same value " + v[0] + " " + v[1] + " " + v[2], jc, ja);
    }

    // ---- C: expression subquery vs LET twin at the element cap
    final long cap = 50;
    db.getConfiguration().setValue(GlobalConfiguration.QUERY_MAX_HEAP_ELEMENTS_ALLOWED_PER_OP, cap);
    sql("CREATE DOCUMENT TYPE Inner"); sql("CREATE DOCUMENT TYPE Outer"); sql("CREATE PROPERTY Outer.k LONG");
    db.transaction(() -> sql("INSERT INTO Outer SET k = 0"));
    String[] forms = {
      "SELECT $x.size() AS s FROM Outer LET $x = (SELECT k FROM Inner)",
      "SELECT FROM Outer WHERE k IN (SELECT i FROM Inner)",
      "SELECT (SELECT i FROM Inner).size() AS s FROM Outer",
      "SELECT coalesce((SELECT i FROM Inner), 0) AS s FROM Outer",
      "SELECT $x AS s FROM Outer LET $x = (SELECT i FROM Inner).size()",
      "SELECT FROM (SELECT i FROM Inner)",
      "SELECT expand((SELECT i FROM Inner))",
      "SELECT count(*) FROM (SELECT i FROM Inner)",
      "SELECT (SELECT count(*) FROM Inner) AS s FROM Outer",
      "SELECT i FROM Inner",
      "SELECT i FROM Inner ORDER BY i",
      "SELECT i FROM Inner GROUP BY i",
      "SELECT distinct i FROM Inner",
      "SELECT (SELECT i FROM Inner ORDER BY i).size() AS s FROM Outer",
      "SELECT list((SELECT i FROM Inner)) AS s FROM Outer",
      "SELECT (SELECT i FROM Inner LIMIT 1000).size() AS s FROM Outer",
      "SELECT set(i) AS s FROM Inner",
      "SELECT list(i) AS s FROM Inner",
    };
    Map<String, String> thresholds = new LinkedHashMap<>();
    for (long rows : new long[] {cap - 1, cap, cap + 1, cap + 2}) {
      db.transaction(() -> sql("DELETE FROM Inner"));
      db.transaction(() -> { for (long i = 0; i < rows; i++) db.newDocument("Inner").set("i", i).save(); });
      for (String q : forms) {
        String r;
        try (var rs = db.query("sql", q)) { int c = 0; while (rs.hasNext()) { rs.next(); c++; } r = "ok"; }
        catch (Exception e) { r = e.getClass().getSimpleName().contains("Heap") ? "HEAP" : "EXC " + e.getClass().getSimpleName(); }
        thresholds.merge(q, rows + "=" + r, (x, y) -> x + " " + y);
      }
    }
    String control = thresholds.get(forms[0]);
    Set<String> streaming = Set.of(forms[5], forms[7], forms[8], forms[9]);
    String uncapped = "49=ok 50=ok 51=ok 52=ok";
    for (String q : forms) line("heap cap rows(" + (cap - 1) + "," + cap + "," + (cap + 1) + "," + (cap + 2) + ") " + q, thresholds.get(q), streaming.contains(q) ? uncapped : control);
    db.getConfiguration().setValue(GlobalConfiguration.QUERY_MAX_HEAP_ELEMENTS_ALLOWED_PER_OP, GlobalConfiguration.QUERY_MAX_HEAP_ELEMENTS_ALLOWED_PER_OP.getDefValue());
    // ---- D: what does `default null` store, and what does an insert then write
    for (String ty : new String[] {"STRING", "LONG", "BOOLEAN", "DATETIME"}) for (String how : new String[] {"create", "alter"}) {
      String t = "DN" + ty + how;
      sql("CREATE DOCUMENT TYPE " + t);
      String r;
      if (how.equals("create")) r = tryRun(() -> sql("CREATE PROPERTY " + t + ".a " + ty + " (default null)"));
      else { sql("CREATE PROPERTY " + t + ".a " + ty); r = tryRun(() -> sql("ALTER PROPERTY " + t + ".a DEFAULT null")); }
      String v;
      final String[] box = new String[1];
      try { db.transaction(() -> { try (var rs = db.command("sql", "INSERT INTO " + t + " SET b = 1")) { box[0] = rs.next().toJSON().toString(); } }); v = box[0]; }
      catch (Exception e) { v = "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " "); }
      String shown = v.length() > 200 ? v.substring(0, 200) : v;
      boolean hasA = !v.startsWith("EXC") && v.contains("\"a\"");
      line("default null then INSERT without a (" + how + " " + ty + "), schema " + r + ", default=" + db.getSchema().getType(t).getProperty("a").getDefaultValue() + ", result " + shown, hasA || v.startsWith("EXC") ? "property a present or insert failed" : "property a absent", "property a absent");
    }
    // INFO: a refused unique duplicate and a rolled back insert, createRecord delta
    long q0 = stat(); db.begin(); sql("INSERT INTO D SET x = 99"); db.rollback(); System.out.println("INFO rollback of 1 insert: stat+" + (stat() - q0));
    q0 = stat(); db.begin(); sql("INSERT INTO U SET k = 1"); long mid = stat() - q0; try { db.commit(); } catch (Exception e) { db.rollback(); } System.out.println("INFO duplicate unique insert: stat+" + mid + " before commit, +" + (stat() - q0) + " after");
    System.out.println("SUMMARY bad=" + bad);
    db.close();
  }
}
