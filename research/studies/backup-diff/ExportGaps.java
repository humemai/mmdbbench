import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.io.*;
import java.util.*;
import java.util.zip.GZIPInputStream;

/**
 * EXPORT DATABASE / IMPORT DATABASE round trip of non-finite numbers in the places the #8871 fix may or may not reach:
 * LIST OF FLOAT, LIST OF DOUBLE with both infinities, properties with no declared type (scalar and list), a vertex and
 * an edge property, and strings that spell the markers ("NaN", "PosInfinity") in a STRING and a LIST OF STRING
 * property, which must stay strings. Each value is printed with its Java class before and after.
 *
 *   java ExportGaps <dir>
 */
public class ExportGaps {
  public static void main(String[] args) throws Exception {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final Map<String, String> before = new LinkedHashMap<>(), after = new LinkedHashMap<>();
    final DatabaseFactory f = new DatabaseFactory(args[0] + "/src");
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.k STRING");
      db.command("sql", "CREATE PROPERTY T.lf LIST OF FLOAT");
      db.command("sql", "CREATE PROPERTY T.ld LIST OF DOUBLE");
      db.command("sql", "CREATE PROPERTY T.s STRING");
      db.command("sql", "CREATE PROPERTY T.ls LIST OF STRING");
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.d DOUBLE");
      db.command("sql", "CREATE EDGE TYPE E");
      db.command("sql", "CREATE PROPERTY E.w DOUBLE");
      db.transaction(() -> {
        db.newDocument("T").set("k", "t", "lf", new ArrayList<>(List.of(Float.NaN, Float.POSITIVE_INFINITY, 1.5f)),
            "ld", new ArrayList<>(List.of(Double.POSITIVE_INFINITY, Double.NEGATIVE_INFINITY, Double.NaN, 2.5)),
            "s", "PosInfinity", "ls", new ArrayList<>(List.of("NaN", "PosInfinity", "x")),
            "undeclaredScalar", Double.NaN, "undeclaredInf", Double.NEGATIVE_INFINITY,
            "undeclaredList", new ArrayList<>(List.of(Double.NaN, 1.5)), "undeclaredString", "NaN").save();
        final MutableVertex a = db.newVertex("V").set("d", Double.POSITIVE_INFINITY, "undeclared", Double.NaN).save();
        final MutableVertex b = db.newVertex("V").set("d", 1.0).save();
        a.newEdge("E", b, "w", Double.NaN, "undeclared", Double.NEGATIVE_INFINITY).save();
      });
      read(db, before);
      db.command("sql", "EXPORT DATABASE file://gaps.jsonl.tgz WITH overwrite = true");
    }
    try (BufferedReader r = new BufferedReader(new InputStreamReader(new GZIPInputStream(new FileInputStream("exports/gaps.jsonl.tgz"))))) {
      for (String l; (l = r.readLine()) != null; )
        if (l.contains("\"t\":\"d\"") || l.contains("\"t\":\"v\"") || l.contains("\"t\":\"e\""))
          System.out.println("RESULT exported " + l.substring(l.indexOf("\"p\""), Math.min(l.length(), l.indexOf("\"p\"") + 260)));
    }
    final DatabaseFactory g = new DatabaseFactory(args[0] + "/imported");
    if (g.exists())
      g.open().drop();
    try (Database im = g.create()) {
      im.command("sql", "IMPORT DATABASE file://" + new File("exports/gaps.jsonl.tgz").getAbsolutePath());
      read(im, after);
    } catch (Exception e) {
      Throwable t = e;
      while (t.getCause() != null)
        t = t.getCause();
      System.out.println("RESULT IMPORT FAILED: " + t.getClass().getSimpleName() + ": " + t.getMessage());
    }
    for (String key : before.keySet()) {
      final String b = before.get(key), a = after.get(key);
      System.out.printf("RESULT %s %-24s %s%s%n", Objects.equals(a, b) ? "ok   " : "WRONG", key, b, Objects.equals(a, b) ? "" : "  ->  " + a);
    }
  }

  static String show(Object v) {
    if (v instanceof Collection<?> c) {
      final List<String> parts = new ArrayList<>();
      for (Object o : c)
        parts.add(show(o));
      return "[" + String.join(", ", parts) + "]";
    }
    return v == null ? "null" : v + " (" + v.getClass().getSimpleName() + ")";
  }

  static void read(Database db, Map<String, String> out) {
    try (ResultSet rs = db.query("sql", "SELECT FROM T")) {
      final Document d = rs.next().getElement().get();
      for (String p : new String[] { "lf", "ld", "s", "ls", "undeclaredScalar", "undeclaredInf", "undeclaredList", "undeclaredString" })
        out.put("T." + p, show(d.get(p)));
    }
    try (ResultSet rs = db.query("sql", "SELECT FROM V")) {
      while (rs.hasNext()) {
        final Document d = rs.next().getElement().get();
        if (d.has("undeclared")) {
          out.put("V.d", show(d.get("d")));
          out.put("V.undeclared", show(d.get("undeclared")));
        }
      }
    }
    try (ResultSet rs = db.query("sql", "SELECT FROM E")) {
      final Document d = rs.next().getElement().get();
      out.put("E.w", show(d.get("w")));
      out.put("E.undeclared", show(d.get("undeclared")));
    }
  }
}
