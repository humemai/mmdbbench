import com.arcadedb.database.*;
import com.arcadedb.function.sql.DefaultSQLFunctionFactory;
import com.arcadedb.query.sql.method.DefaultSQLMethodFactory;
import com.arcadedb.query.sql.executor.*;

import java.io.*;
import java.util.*;
import java.util.concurrent.*;

/**
 * Function / method argument sweep: every registered SQL function (and method) and every Cypher function called with 0..3 arguments drawn from a pool of odd values;
 * every outcome whose exception chain holds a raw JDK runtime exception is clustered by (name, exception class, top ArcadeDB frame).
 * Usage: FuncSweep DB sqlfn|sqlmethod|cyfn TAG [maxPerName]
 */
public class FuncSweep {
  static Database db;
  static ExecutorService ex = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "sweep-worker"); t.setDaemon(true); return t; });
  static final Set<String> HARD = Set.of("java.lang.NullPointerException", "java.lang.ArrayIndexOutOfBoundsException", "java.lang.IndexOutOfBoundsException", "java.lang.StringIndexOutOfBoundsException",
      "java.lang.ClassCastException", "java.lang.NumberFormatException", "java.lang.IllegalStateException", "java.util.NoSuchElementException", "java.lang.UnsupportedOperationException",
      "java.lang.ArithmeticException", "java.lang.NegativeArraySizeException", "java.util.ConcurrentModificationException", "java.lang.ArrayStoreException", "java.lang.StackOverflowError", "java.lang.OutOfMemoryError",
      "java.util.regex.PatternSyntaxException", "java.time.DateTimeException", "java.time.format.DateTimeParseException", "java.lang.IllegalArgumentException", "java.util.EmptyStackException", "java.lang.AssertionError", "java.lang.NoSuchFieldError");
  static final Set<String> SKIP = Set.of("sleep", "console", "script", "execute", "exec", "shell", "dump", "backup", "restore", "shutdown", "kill", "import", "export", "load", "loadcsv", "apoc.load.json", "apoc.load.csv", "apoc.cypher.run", "apoc.cypher.doit");

  static String run(String lang, String q) {
    final String[] out = new String[1];
    Future<?> f = ex.submit(() -> {
      try (ResultSet rs = db.query(lang, q)) { int n = 0; while (rs.hasNext() && n++ < 50) rs.next().toJSON(); out[0] = null; }
      catch (Throwable t) { out[0] = classify(t); }
    });
    try { f.get(8, TimeUnit.SECONDS); } catch (TimeoutException te) { System.out.println("HANG " + q); log.println("HANG " + q); log.flush(); Runtime.getRuntime().halt(3); } catch (Exception e) { throw new RuntimeException(e); }
    return out[0];
  }

  static String classify(Throwable t) {
    Throwable hard = null; int d = 0;
    for (Throwable c = t; c != null && d < 20; c = c.getCause(), d++) { if (HARD.contains(c.getClass().getName())) hard = c; if (c.getCause() == c) break; }
    if (hard == null) return null;
    boolean topArcade = t.getClass().getName().startsWith("com.arcadedb.");
    String fr = "";
    for (StackTraceElement e : hard.getStackTrace()) if (e.getClassName().startsWith("com.arcadedb.")) { fr = e.getClassName().substring(e.getClassName().lastIndexOf('.') + 1) + "." + e.getMethodName() + ":" + e.getLineNumber(); break; }
    return (topArcade ? "wrapped " : "RAW ") + hard.getClass().getSimpleName() + " @ " + fr + " [" + String.valueOf(hard.getMessage()).replace("\n", " ") + "]";
  }

  static PrintStream log;

  public static void main(String[] a) throws Exception {
    String mode = a[1]; String tag = a[2]; int maxPer = a.length > 3 ? Integer.parseInt(a[3]) : 400;
    log = new PrintStream(new FileOutputStream("/out/" + tag + ".log", true), true);
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE Person"); db.command("sql", "CREATE EDGE TYPE Knows");
    db.transaction(() -> { db.command("sql", "CREATE VERTEX Person SET name = 'a', age = 3, tags = ['x','y'], m = {'k': 1}"); db.command("sql", "CREATE VERTEX Person SET name = 'b', age = 4"); db.command("sql", "CREATE EDGE Knows FROM (SELECT FROM Person WHERE name = 'a') TO (SELECT FROM Person WHERE name = 'b')"); });
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    List<String> names = new ArrayList<>();
    String lang = mode.equals("cyfn") ? "opencypher" : "sql";
    if (mode.equals("sqlfn")) names.addAll(new TreeSet<>(DefaultSQLFunctionFactory.getInstance().getFunctionNames()));
    else if (mode.equals("sqlmethod")) names.addAll(new TreeSet<>(DefaultSQLMethodFactory.getInstance().getBuiltInMethodNames()));
    else { names.addAll(new TreeSet<>(com.arcadedb.function.CypherFunctionRegistry.getFunctionNames())); names.addAll(new TreeSet<>(com.arcadedb.function.FunctionRegistry.getFunctionNames())); }
    String[] sqlPool = {"null", "'x'", "''", "1", "-1", "0", "1.5", "true", "[]", "[1]", "[null]", "['a','b']", "{}", "{a:1}", "9223372036854775807", "'2024-01-01'", "name", "@rid", "(SELECT FROM Person)", "$current", "$parent", "?"};
    String[] cyPool = {"null", "'x'", "''", "1", "-1", "0", "1.5", "true", "[]", "[1]", "[null]", "['a','b']", "{}", "{a:1}", "9223372036854775807", "'2024-01-01'", "n", "n.name", "(n)-[]->()", "$p"};
    String[] pool = lang.equals("sql") ? sqlPool : cyPool;
    Random r = new Random(5);
    Map<String, String> first = new TreeMap<>(); Map<String, Integer> count = new TreeMap<>();
    int total = 0;
    for (String name : names) {
      if (SKIP.contains(name.toLowerCase())) continue;
      List<String[]> argsets = new ArrayList<>();
      argsets.add(new String[0]);
      for (String x : pool) argsets.add(new String[] {x});
      for (String x : pool) for (String y : pool) argsets.add(new String[] {x, y});
      for (int i = 0; i < 400; i++) argsets.add(new String[] {pool[r.nextInt(pool.length)], pool[r.nextInt(pool.length)], pool[r.nextInt(pool.length)]});
      for (int i = 0; i < 80; i++) argsets.add(new String[] {pool[r.nextInt(pool.length)], pool[r.nextInt(pool.length)], pool[r.nextInt(pool.length)], pool[r.nextInt(pool.length)]});
      Collections.shuffle(argsets, r);
      int done = 0;
      for (String[] as : argsets) {
        if (done++ >= maxPer + 300) break;
        String args = String.join(", ", as);
        List<String> queries = new ArrayList<>();
        if (mode.equals("sqlfn")) queries.add("SELECT " + name + "(" + args + ") AS r FROM Person LIMIT 2");
        else if (mode.equals("sqlmethod")) { for (String rcv : new String[] {"'abc'", "12", "[1,2]", "{a:1}", "null", "name", "1.5"}) queries.add("SELECT " + rcv + "." + name + "(" + args + ") AS r FROM Person LIMIT 2"); }
        else { queries.add("MATCH (n:Person) RETURN " + name + "(" + args + ") AS r LIMIT 2"); }
        for (String q : queries) {
          total++;
          String c;
          try { c = run(lang, q); } catch (Throwable t) { c = "HARNESS " + t; }
          if (c == null) continue;
          if (c.contains("IllegalArgumentException") && !c.startsWith("RAW Illegal") ) continue;
          String key = name + " | " + c.replaceAll("\\[.*", "").trim();
          count.merge(key, 1, Integer::sum);
          first.putIfAbsent(key, q + "   -> " + c);
        }
      }
    }
    try (PrintStream p = new PrintStream(new FileOutputStream("/out/" + tag + ".summary.txt"))) {
      p.println("queries=" + total + " clusters=" + first.size());
      for (Map.Entry<String, String> e : first.entrySet()) p.println(count.get(e.getKey()) + "x\t" + e.getKey() + "\n      e.g. " + e.getValue());
    }
    System.out.println("done queries=" + total + " clusters=" + first.size());
    db.close(); System.exit(0);
  }
}
