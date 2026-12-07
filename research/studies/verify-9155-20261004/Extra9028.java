import com.arcadedb.database.*;

import java.util.*;

// Extra9028: next to #9028. Through the Java API (what a driver or the Python bindings hand the engine): a Long, an Integer,
// and a Double scalar into LIST OF INTEGER / LONG / DOUBLE / STRING; primitive arrays into typed lists; out-of-range numbers
// inside a typed list and as a scalar (the PR refuses them instead of clamping); a list into an untyped LIST, unchanged.
public class Extra9028 {
  static String show(final Object v) {
    if (!(v instanceof List<?> l))
      return v == null ? "null" : v.getClass().getSimpleName() + " " + v;
    final StringBuilder sb = new StringBuilder("[");
    for (Object e : l)
      sb.append(sb.length() > 1 ? ", " : "").append(e == null ? "null" : e.getClass().getSimpleName() + " " + e);
    return sb.append("]").toString();
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      for (String p : new String[] { "ints LIST OF INTEGER", "longs LIST OF LONG", "doubles LIST OF DOUBLE", "floats LIST OF FLOAT",
          "shorts LIST OF SHORT", "strings LIST OF STRING", "anything LIST" })
        db.command("sql", "CREATE PROPERTY T." + p);
      final Object[][] cases = { //
          { "ints", 5L }, { "ints", 5 }, { "longs", 5 }, { "longs", 5L }, { "doubles", 5 }, { "doubles", 5L }, { "doubles", 2.5f },
          { "strings", 5 }, { "anything", 5L }, //
          { "longs", new int[] { 1, 2 } }, { "doubles", new float[] { 1.5f, 2.5f } }, { "floats", new float[] { 1.5f } },
          { "floats", new double[] { 1.5 } }, { "ints", new long[] { 7L } }, //
          { "ints", List.of(3000000000L) }, { "ints", 3000000000L }, { "shorts", List.of(40000) }, { "shorts", 40000 },
          { "ints", List.of(1.5) }, { "anything", List.of(1, "x") } };
      for (Object[] c : cases) {
        final String prop = (String) c[0];
        final Object value = c[1];
        final String shown = value.getClass().isArray() ? value.getClass().getSimpleName() + " " + arrayToString(value) : show(value);
        try {
          final Object[] back = new Object[1];
          db.transaction(() -> {
            final MutableDocument d = db.newDocument("T").set(prop, value);
            d.save();
            back[0] = d.getIdentity();
          });
          final Object stored = db.lookupByRID((RID) back[0], true).asDocument().get(prop);
          System.out.printf("  %-8s <- %-28s stored %s%n", prop, shown, show(stored));
        } catch (Exception e) {
          Throwable r = e;
          while (r.getCause() != null && r.getCause() != r)
            r = r.getCause();
          System.out.printf("  %-8s <- %-28s refused: %s%n", prop, shown, r.getMessage().lines().findFirst().get());
        }
      }
      // SQL forms of the out-of-range case
      for (String sql : new String[] { "INSERT INTO T SET ints = [3000000000]", "INSERT INTO T SET ints = 3000000000",
          "INSERT INTO T SET shorts = [40000]" })
        try {
          final Object[] v = new Object[1];
          db.transaction(() -> v[0] = db.command("sql", sql).next().getElement().get().get(sql.substring(sql.indexOf("SET ") + 4, sql.indexOf(" ="))));
          System.out.printf("  %-38s stored %s%n", sql, show(v[0]));
        } catch (Exception e) {
          Throwable r = e;
          while (r.getCause() != null && r.getCause() != r)
            r = r.getCause();
          System.out.printf("  %-38s refused: %s%n%-42s root cause: %s%n", sql, e.getMessage().lines().findFirst().get(), "",
              r == e ? "(same)" : r.getMessage().lines().findFirst().get());
        }
    }
  }

  static String arrayToString(final Object a) {
    if (a instanceof int[] x)
      return Arrays.toString(x);
    if (a instanceof long[] x)
      return Arrays.toString(x);
    if (a instanceof float[] x)
      return Arrays.toString(x);
    if (a instanceof double[] x)
      return Arrays.toString(x);
    return a.toString();
  }
}
