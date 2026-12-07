// REMOVE WHEN: see run.sh. InSeek3: a non-list right side of IN over an indexed and an unindexed property (the same rows). Prints each answer or error for the indexed type, the unindexed type and a MATCH shape that avoids the cost-based planner.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class InSeek3 {
  static Database db;
  static String run(String cy, Map<String, Object> p) {
    try (ResultSet rs = db.query("opencypher", cy, p)) { List<String> o = new ArrayList<>(); while (rs.hasNext()) o.add(String.valueOf(rs.next().<Object>getProperty("id"))); Collections.sort(o); return "rows " + o; }
    catch (Throwable e) { return "ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
  }
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    DatabaseFactory f = new DatabaseFactory(a[0]); db = f.create();
    for (String t : new String[]{"Ix", "Pl"}) { db.command("sql", "CREATE VERTEX TYPE " + t).close(); db.command("sql", "CREATE PROPERTY " + t + ".p INTEGER").close(); db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER").close(); }
    db.command("sql", "CREATE INDEX ON Ix (p) NOTUNIQUE").close();
    db.transaction(() -> { for (int i = 0; i < 6; i++) for (String t : new String[]{"Ix", "Pl"}) db.command("sql", "INSERT INTO " + t + " SET id = " + i + ", p = " + (i % 3)).close(); });
    String[][] rhs = {{"5", ""}, {"'abc'", ""}, {"true", ""}, {"{a: 1}", ""}, {"1", ""}, {"$x", "int"}, {"$x", "str"}, {"$x", "map"}, {"$x", "null"}, {"null", ""}, {"[1,2]", ""}};
    for (String[] r : rhs) {
      Map<String, Object> p = new HashMap<>(); if (r[0].equals("$x")) p.put("x", switch (r[1]) { case "int" -> 1; case "str" -> "1"; case "map" -> Map.of("a", 1); default -> null; });
      String lbl = r[0] + (r[1].isEmpty() ? "" : "(" + r[1] + ")");
      System.out.println("RESULT IN " + lbl + "\n   indexed  : " + run("MATCH (n:Ix) WHERE n.p IN " + r[0] + " RETURN n.id AS id", p) + "\n   plain    : " + run("MATCH (n:Pl) WHERE n.p IN " + r[0] + " RETURN n.id AS id", p)
        + "\n   indexed+OPTIONAL : " + run("UNWIND [0] AS z OPTIONAL MATCH (n:Ix) WHERE n.p IN " + r[0] + " RETURN n.id AS id", p) + "\n   plain+OPTIONAL   : " + run("UNWIND [0] AS z OPTIONAL MATCH (n:Pl) WHERE n.p IN " + r[0] + " RETURN n.id AS id", p));
    }
    db.close(); System.exit(0);
  }
}
