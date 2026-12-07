import com.arcadedb.database.*;
import com.arcadedb.function.Function;
import com.arcadedb.function.FunctionRegistry;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** Functions of the unified FunctionRegistry (text.*, agg.*, date.*, map.* ...) have no argument-count check: a call with too few arguments ends in ArrayIndexOutOfBoundsException. */
public class RegistryArity {
  static Database db;

  static String run(String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) {
      int n = 0; String first = "";
      while (rs.hasNext()) { Result r = rs.next(); if (n++ == 0) first = r.toJSON().toString(); }
      return "OK rows=" + n + " first=" + first;
    } catch (Throwable t) {
      Throwable root = t; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
      return t.getClass().getSimpleName() + (root != t ? " <- " + root.getClass().getSimpleName() : "") + ": " + String.valueOf(t.getMessage()).split("\n")[0];
    }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE VERTEX TYPE T");
    db.transaction(() -> db.command("sql", "CREATE VERTEX T SET id = 1").close());
    String[] sql = {"SELECT abs() AS r", "SELECT text.regexReplace('abc', 'y') AS r", "SELECT text.replace('abc') AS r", "SELECT text.lpad('x') AS r", "SELECT text.indexOf('abc') AS r", "SELECT date.parse() AS r", "SELECT convert.toInteger() AS r", "SELECT map.merge() AS r", "SELECT agg.first() AS r", "SELECT util.md5() AS r"};
    for (String q : sql) System.out.println("sql        | " + q + "\n      -> " + run("sql", q));
    String[] cy = {"RETURN text.regexReplace('abc', 'y') AS r", "RETURN text.replace('abc') AS r", "RETURN date.parse() AS r", "RETURN agg.first() AS r", "RETURN map.merge() AS r"};
    for (String q : cy) System.out.println("opencypher | " + q + "\n      -> " + run("opencypher", q));

    // every registered function, called with one argument fewer than its declared minimum (only functions that declare at least one argument)
    int tried = 0, clean = 0, raw = 0, other = 0, ok = 0;
    Map<String, Integer> byClass = new TreeMap<>();
    List<String> rawNames = new ArrayList<>();
    for (String name : new TreeSet<>(FunctionRegistry.getFunctionNames())) {
      Function fn = FunctionRegistry.get(name);
      if (fn == null || fn.getMinArgs() < 1) continue;
      if (name.toLowerCase().contains("sleep") || name.toLowerCase().contains("load") || name.toLowerCase().contains("cypher.run")) continue;
      StringBuilder args = new StringBuilder();
      for (int i = 0; i < fn.getMinArgs() - 1; i++) { if (i > 0) args.append(", "); args.append("1"); }
      String q = "SELECT " + name + "(" + args + ") AS r";
      tried++;
      String res = run("sql", q);
      if (res.startsWith("OK")) { ok++; byClass.merge("(returned a result)", 1, Integer::sum); }
      else {
        String cls = res.split(":")[0];
        byClass.merge(cls, 1, Integer::sum);
        if (cls.contains("CommandSemanticException")) clean++;
        else if (cls.contains("ArrayIndexOutOfBounds") || cls.contains("NullPointer") || cls.contains("ClassCast") || cls.contains("NegativeArraySize") || cls.contains("IndexOutOfBounds")) { raw++; rawNames.add(name); }
        else other++;
      }
    }
    System.out.println("registry functions with min args >= 1, called with (min - 1) arguments through SQL: tried=" + tried + " result=" + ok + " CommandSemanticException=" + clean + " raw JDK exception=" + raw + " other=" + other);
    System.out.println("by outcome: " + byClass);
    System.out.println("raw: " + rawNames);
    db.close();
  }
}
