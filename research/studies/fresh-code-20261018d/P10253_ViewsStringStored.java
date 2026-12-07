// REMOVE WHEN: candidates filed or dropped. PR 10253: REFRESH INCREMENTAL view sources (subqueries, subtypes created after the view) and CREATE PROPERTY STRING over stored values, plus NULL string methods. Oracle: the view's own query run as a plain SELECT; Java for stored-value conversions.
import com.arcadedb.database.*;
import java.util.*;

public class P10253_ViewsStringStored {
  static Database db; static int bad = 0, total = 0;
  static void res(String name, Object exp, Object got) {
    total++; boolean ok = Objects.equals(String.valueOf(exp), String.valueOf(got)); if (!ok) bad++;
    System.out.println("RESULT " + name + " | " + exp + " | " + got + " | " + (ok ? "ok" : "BAD"));
  }
  static String ddl(String s) { try { db.command("sql", s).close(); return "ok"; } catch (Throwable e) { return "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(140, String.valueOf(e.getMessage()).length())); } }
  static String tx(String s, Object... p) { try { db.transaction(() -> db.command("sql", s, p).close()); return "ok"; } catch (Throwable e) { return "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(140, String.valueOf(e.getMessage()).length())); } }
  static List<String> rows(String q) {
    List<String> out = new ArrayList<>();
    try (var rs = db.query("sql", q)) { while (rs.hasNext()) { var r = rs.next(); StringBuilder b = new StringBuilder(); for (String n : new TreeSet<>(r.getPropertyNames())) if (!n.startsWith("@")) b.append(n).append('=').append(String.valueOf((Object) r.getProperty(n))).append(','); out.add(b.toString()); } }
    catch (Throwable e) { out.add("EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ")); }
    Collections.sort(out); return out;
  }

  public static void main(String[] args) {
    DatabaseFactory f = new DatabaseFactory(args[0]); if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    ddl("CREATE DOCUMENT TYPE Owner"); ddl("CREATE PROPERTY Owner.name STRING"); ddl("CREATE PROPERTY Owner.active BOOLEAN");
    ddl("CREATE DOCUMENT TYPE Base"); ddl("CREATE PROPERTY Base.id INTEGER"); ddl("CREATE PROPERTY Base.n INTEGER"); ddl("CREATE PROPERTY Base.g STRING"); ddl("CREATE PROPERTY Base.owner STRING");
    ddl("CREATE DOCUMENT TYPE Other"); ddl("CREATE PROPERTY Other.n INTEGER");
    db.transaction(() -> {
      for (int i = 0; i < 4; i++) db.command("sql", "INSERT INTO Owner SET name = ?, active = ?", "o" + i, i % 2 == 0).close();
      for (int i = 0; i < 30; i++) db.command("sql", "INSERT INTO Base SET id = ?, n = ?, g = ?, owner = ?", i, i % 9, "g" + i % 3, "o" + i % 4).close();
    });
    String[][] views = {
      {"v1", "SELECT g, count(*) AS c, sum(n) AS s FROM Base GROUP BY g"},
      {"v2", "SELECT id, n FROM Base WHERE n > 5"},
      {"v3", "SELECT id FROM Base WHERE owner IN (SELECT name FROM Owner WHERE active = true)"},
      {"v4", "SELECT g, count(*) AS c FROM (SELECT * FROM Base WHERE n >= 3) GROUP BY g"},
      {"v5", "SELECT id, (SELECT count(*) FROM Owner) AS oc FROM Base WHERE n < 3"},
      {"v6", "SELECT g, count(*) AS c FROM Base WHERE n IN (SELECT n FROM Other) GROUP BY g"},
      {"v7", "SELECT DISTINCT g FROM Base WHERE n > 6"},
      {"v8", "SELECT g, max(n) AS mx, min(n) AS mn, avg(n) AS av FROM Base GROUP BY g"},
    };
    List<String> live = new ArrayList<>();
    for (String[] v : views) { String r = ddl("CREATE MATERIALIZED VIEW " + v[0] + " AS " + v[1] + " REFRESH INCREMENTAL"); System.out.println("INFO create " + v[0] + ": " + r); if (r.equals("ok")) live.add(v[0]); }
    // DDL refusals
    for (String q : new String[]{"SELECT FROM (TRAVERSE out() FROM #0:0)", "SELECT FROM schema:types", "SELECT FROM ?", "SELECT FROM bucket:Base_0", "SELECT FROM (SELECT FROM Base WHERE n IN (SELECT n FROM Other)) "}) {
      String r = ddl("CREATE MATERIALIZED VIEW vr AS " + q + " REFRESH INCREMENTAL"); System.out.println("INFO incremental over `" + q + "`: " + r); ddl("DROP MATERIALIZED VIEW vr IF EXISTS");
    }
    check("initial", views, live);
    ddl("CREATE DOCUMENT TYPE Sub EXTENDS Base"); ddl("CREATE DOCUMENT TYPE Sub2 EXTENDS Sub");
    String[][] steps = {
      {"insert Base", "INSERT INTO Base SET id = 100, n = 7, g = 'g0', owner = 'o0'"},
      {"insert Base (n<3)", "INSERT INTO Base SET id = 101, n = 1, g = 'g1', owner = 'o2'"},
      {"insert Sub (created after the views)", "INSERT INTO Sub SET id = 102, n = 8, g = 'g2', owner = 'o0'"},
      {"insert Sub2 (grandchild)", "INSERT INTO Sub2 SET id = 103, n = 2, g = 'g0', owner = 'o2'"},
      {"insert Sub2 n>6", "INSERT INTO Sub2 SET id = 104, n = 9, g = 'g3', owner = 'o1'"},
      {"update filter moves rows in", "UPDATE Base SET n = 8 WHERE id < 3"},
      {"update filter moves rows out", "UPDATE Base SET n = 0 WHERE id >= 100 AND id <= 102"},
      {"update Sub row", "UPDATE Sub SET n = 4 WHERE id = 102"},
      {"update group key", "UPDATE Base SET g = 'g9' WHERE id = 5"},
      {"update owner field", "UPDATE Base SET owner = 'o1' WHERE id = 8"},
      {"Owner: activate o1", "UPDATE Owner SET active = true WHERE name = 'o1'"},
      {"Owner: deactivate o0", "UPDATE Owner SET active = false WHERE name = 'o0'"},
      {"Owner: insert", "INSERT INTO Owner SET name = 'o9', active = true"},
      {"Owner: delete", "DELETE FROM Owner WHERE name = 'o2'"},
      {"Other: insert n=1,2", "INSERT INTO Other SET n = 1"},
      {"Other: insert n=2", "INSERT INTO Other SET n = 2"},
      {"Other: delete", "DELETE FROM Other WHERE n = 1"},
      {"delete Base rows", "DELETE FROM Base WHERE id >= 20 AND id < 24"},
      {"delete Sub2 row", "DELETE FROM Sub2 WHERE id = 104"},
      {"delete via Sub", "DELETE FROM Sub WHERE id = 102"},
      {"truncate-like delete all Sub2", "DELETE FROM Sub2"},
      {"update many rows", "UPDATE Base SET n = n + 1 WHERE id % 2 = 0"},
      {"insert with null group", "INSERT INTO Base SET id = 110, n = 5"},
      {"insert with null n", "INSERT INTO Base SET id = 111, g = 'g0', owner = 'o0'"},
      {"update to null", "UPDATE Base SET n = null WHERE id = 9"},
      {"upsert", "UPDATE Base SET n = 6, g = 'g1', owner = 'o3' UPSERT WHERE id = 120"},
    };
    for (String[] st : steps) {
      String r = tx(st[1]); if (!r.equals("ok")) System.out.println("INFO step `" + st[0] + "` " + r);
      check("after " + st[0], views, live);
    }
    // one transaction mixing source types, then a rolled-back one
    db.transaction(() -> { db.command("sql", "INSERT INTO Base SET id = 200, n = 7, g = 'g0', owner = 'o9'").close(); db.command("sql", "INSERT INTO Owner SET name = 'o8', active = true").close(); db.command("sql", "UPDATE Base SET owner = 'o8' WHERE id = 200").close(); db.command("sql", "INSERT INTO Other SET n = 7").close(); db.command("sql", "DELETE FROM Base WHERE id = 6").close(); });
    check("after one tx with Base+Owner+Other writes", views, live);
    db.begin(); db.command("sql", "INSERT INTO Base SET id = 300, n = 8, g = 'g0', owner = 'o9'").close(); db.command("sql", "UPDATE Owner SET active = false").close(); db.rollback();
    check("after a rolled-back tx", views, live);
    // survive restart
    db.close(); db = f.open();
    tx("INSERT INTO Sub SET id = 400, n = 8, g = 'g1', owner = 'o9'"); tx("UPDATE Owner SET active = true WHERE name = 'o0'");
    check("after reopen + writes", views, live);
    db.close(); db = f.open();
    // REFRESH + drop of a source
    System.out.println("INFO drop Owner while v3/v5 depend: " + ddl("DROP TYPE Owner")); System.out.println("INFO drop Other while v6 depends: " + ddl("DROP TYPE Other"));
    // ----- STRING over stored values
    ddl("CREATE DOCUMENT TYPE S0"); ddl("CREATE DOCUMENT TYPE S1 EXTENDS S0");
    Object[][] cases = {
      {"ints", new Object[]{1, 2, 3}}, {"longs", new Object[]{1L << 40}}, {"floats", new Object[]{1.5f}}, {"doubles", new Object[]{2.5d}}, {"booleans", new Object[]{true}},
      {"strings", new Object[]{"a", "b"}}, {"strings and null", new Object[]{"a", null}}, {"only missing", new Object[]{}}, {"string then one int last", new Object[]{"a", "b", 7}},
      {"digit strings", new Object[]{"12", "13"}}, {"date", new Object[]{new java.util.Date(0)}}, {"list", new Object[]{List.of("a", "b")}}, {"map", new Object[]{Map.of("a", 1)}}, {"bigdecimal", new Object[]{new java.math.BigDecimal("1.50")}}, {"byte[]", new Object[]{new byte[]{1, 2}}}
    };
    int ci = 0;
    for (Object[] c : cases) for (int mode = 0; mode < 2; mode++) {
      String t = "ST" + (ci++); ddl("CREATE DOCUMENT TYPE " + t + (mode == 1 ? " EXTENDS S0" : "")); if (mode == 1) ddl("CREATE DOCUMENT TYPE " + t + "sub EXTENDS " + t);
      Object[] vals = (Object[]) c[1]; String target = mode == 0 ? t : t; String store = mode == 0 ? t : t + "sub";
      boolean expectAccept = true; for (Object v : vals) if (v != null && !(v instanceof String)) expectAccept = false;
      db.transaction(() -> { int i = 0; for (Object v : vals) { var d = db.newDocument(store); d.set("i", i++); if (v != null) d.set("x", v); d.save(); } if (vals.length == 0) db.newDocument(store).set("i", 0).save(); });
      Map<Integer, String> before = typesOf(store);
      String r = ddl("CREATE PROPERTY " + t + ".x STRING");
      boolean accepted = r.equals("ok");
      res("STRING over stored " + c[0] + (mode == 1 ? " (held by a subtype)" : ""), expectAccept ? "accepted" : "refused", accepted ? "accepted" : "refused");
      if (!accepted && !String.valueOf(r).contains("asString")) System.out.println("INFO message: " + r);
      res("  records unchanged after " + (accepted ? "accept" : "refusal") + " [" + c[0] + (mode == 1 ? ", subtype" : "") + "]", before, typesOf(store));
      if (accepted) { Set<String> ty = new TreeSet<>(typesOf(store).values()); ty.remove("null"); ty.remove("none"); res("  every stored x is a String after accept [" + c[0] + "]", expectAccept && ty.stream().allMatch(s -> s.equals("String")), true); }
      else { res("  schema has no property x after refusal [" + c[0] + "]", false, db.getSchema().getType(t).existsProperty("x")); }
      // ALTER-style path: declare a different type first then change to STRING
      String t2 = t + "b"; ddl("CREATE DOCUMENT TYPE " + t2); ddl("CREATE PROPERTY " + t2 + ".x ANY");
      if (!ddl("DROP PROPERTY " + t2 + ".x IF EXISTS").equals("ok")) {}
    }
    // convert path: refused, then convert in place, then accept
    ddl("CREATE DOCUMENT TYPE CV"); db.transaction(() -> { for (int i = 0; i < 5; i++) db.newDocument("CV").set("x", i).save(); });
    String r1 = ddl("CREATE PROPERTY CV.x STRING"); String r2 = tx("UPDATE CV SET x = x.asString()"); String r3 = ddl("CREATE PROPERTY CV.x STRING");
    res("CV: refuse, then UPDATE x = x.asString(), then accept", "refused/ok/ok", (r1.equals("ok") ? "accepted" : "refused") + "/" + r2 + "/" + r3);
    res("CV: values after conversion", "[0, 1, 2, 3, 4]", rowsOf("SELECT x FROM CV ORDER BY x"));
    // large, offending record last across buckets
    ddl("CREATE DOCUMENT TYPE BIG BUCKETS 4"); db.transaction(() -> { for (int i = 0; i < 6000; i++) db.newDocument("BIG").set("x", "s" + i).save(); db.newDocument("BIG").set("x", 5).save(); });
    res("STRING over 6000 strings + one int last, 4 buckets", "refused", ddl("CREATE PROPERTY BIG.x STRING").equals("ok") ? "accepted" : "refused");
    // inserts after declaring STRING convert to the declared type
    ddl("CREATE DOCUMENT TYPE INS"); ddl("CREATE PROPERTY INS.x STRING"); tx("INSERT INTO INS SET x = 5"); tx("INSERT INTO INS SET x = 1.5"); tx("INSERT INTO INS SET x = true");
    res("insert numbers into a STRING property store Strings", "[String, String, String]", typesOf("INS").values().stream().sorted().toList());
    // NULL string methods (#10193)
    ddl("CREATE DOCUMENT TYPE NS"); tx("INSERT INTO NS SET i = 1, s = 'abc'"); tx("INSERT INTO NS SET i = 2");
    for (String e : new String[]{"s.replace('a','b')", "s.length()", "s.replace(null,'b')", "s.replace('a',null)", "s.left(1)", "s.right(1)", "s.substring(1)", "s.indexOf('a')", "s.charAt(0)", "s.trim()", "s.toUpperCase()", "s.prefix('x')", "s.append('x')"}) {
      res("NULL receiver: " + e, "[r=null,]", rows("SELECT " + e + " AS r FROM NS WHERE i = 2"));
      if (e.contains("null")) res("NULL argument: " + e, "[r=null,]", rows("SELECT " + e + " AS r FROM NS WHERE i = 1"));
    }
    System.out.println("SUMMARY total=" + total + " bad=" + bad);
    db.close();
  }
  static String rowsOf(String q) { List<String> o = new ArrayList<>(); try (var rs = db.query("sql", q)) { while (rs.hasNext()) o.add(String.valueOf((Object) rs.next().getProperty("x"))); } return o.toString(); }
  static Map<Integer, String> typesOf(String type) {
    Map<Integer, String> m = new TreeMap<>(); int k = 0;
    for (var it = db.iterateType(type, true); it.hasNext();) { Document d = it.next().asDocument(); Object v = d.has("x") ? d.get("x") : null; Object i = d.get("i"); m.put(i == null ? k : ((Number) i).intValue(), d.has("x") ? (v == null ? "null" : v.getClass().getSimpleName()) : "none"); k++; }
    return m;
  }
  static void check(String when, String[][] views, List<String> live) {
    for (String[] v : views) { if (!live.contains(v[0])) continue;
      List<String> exp = rows(v[1]), got = rows("SELECT FROM " + v[0]);
      // view rows may carry extra props? compare property sets by the query's own columns
      res(when + ": " + v[0] + " = its query", exp, got);
    }
    try (var rs = db.query("sql", "SELECT name, status FROM schema:materializedViews")) { StringBuilder b = new StringBuilder(); while (rs.hasNext()) { var r = rs.next(); b.append(String.valueOf((Object) r.getProperty("name"))).append('=').append(String.valueOf((Object) r.getProperty("status"))).append(' '); } if (b.toString().contains("STALE")) System.out.println("INFO " + when + ": statuses " + b); } catch (Throwable e) { }
  }
}
