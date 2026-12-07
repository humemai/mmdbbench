import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.io.*;
import java.util.*;
import java.util.zip.GZIPInputStream;

/**
 * EXPORT DATABASE / IMPORT DATABASE with special float and double values. One database per value (so one failure does
 * not hide the others): a document type with a FLOAT f and a DOUBLE d holding that value; export; print the exported
 * line; import into a fresh database; print what came back.
 *
 *   java ExportSpecials <dir>
 */
public class ExportSpecials {
  public static void main(String[] args) throws Exception {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final Object[][] cases = { { "NaN", Float.NaN, Double.NaN }, { "+Infinity", Float.POSITIVE_INFINITY, Double.POSITIVE_INFINITY },
        { "-Infinity", Float.NEGATIVE_INFINITY, Double.NEGATIVE_INFINITY }, { "-0.0", -0.0f, -0.0 },
        { "MIN_VALUE", Float.MIN_VALUE, Double.MIN_VALUE }, { "MAX_VALUE", Float.MAX_VALUE, Double.MAX_VALUE } };
    int n = 0;
    for (Object[] c : cases) {
      final String name = "c" + (n++);
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/" + name);
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE T");
        db.command("sql", "CREATE PROPERTY T.f FLOAT");
        db.command("sql", "CREATE PROPERTY T.d DOUBLE");
        db.command("sql", "CREATE PROPERTY T.dec DECIMAL");
        db.command("sql", "CREATE PROPERTY T.lst LIST OF DOUBLE");
        db.transaction(() -> db.newDocument("T").set("f", c[1], "d", c[2], "dec", new java.math.BigDecimal("12345678901234567890.123456789012345678"),
            "lst", new ArrayList<>(List.of((Double) c[2], 1.5))).save());
        db.command("sql", "EXPORT DATABASE file://" + name + ".jsonl.tgz WITH overwrite = true");
      }
      String line = "?";
      try (BufferedReader r = new BufferedReader(new InputStreamReader(new GZIPInputStream(new FileInputStream("exports/" + name + ".jsonl.tgz"))))) {
        for (String l; (l = r.readLine()) != null; )
          if (l.contains("\"t\":\"d\""))
            line = l.substring(l.indexOf("\"p\""), Math.min(l.length(), l.indexOf("\"p\"") + 190));
      } catch (Exception e) {
        line = "unreadable: " + e;
      }
      final DatabaseFactory g = new DatabaseFactory(args[0] + "/" + name + "-imported");
      if (g.exists())
        g.open().drop();
      String back;
      try (Database im = g.create()) {
        im.command("sql", "IMPORT DATABASE file://" + new File("exports/" + name + ".jsonl.tgz").getAbsolutePath());
        try (ResultSet rs = im.query("sql", "SELECT f, d, dec, lst FROM T")) {
          final Result x = rs.next();
          System.out.println("RESULT LIST [" + c[0] + ", 1.5] imported back as " + x.getProperty("lst"));
          if (c[0].equals("-0.0"))
            System.out.println("RESULT DECIMAL 12345678901234567890.123456789012345678 imported back as " + x.getProperty("dec") + " ("
                + x.<Object>getProperty("dec").getClass().getSimpleName() + ")");
          final Object fv = x.getProperty("f"), dv = x.getProperty("d");
          back = "f=" + fv + " (" + (fv == null ? "null" : fv.getClass().getSimpleName()) + "), d=" + dv + " (" + (dv == null ? "null" : dv.getClass().getSimpleName()) + ")";
        }
      } catch (Exception e) {
        Throwable t = e;
        while (t.getCause() != null)
          t = t.getCause();
        back = "IMPORT FAILED: " + t.getClass().getSimpleName() + ": " + t.getMessage();
      }
      final boolean same = back.startsWith("f=" + c[1] + " (Float), d=" + c[2] + " (Double)");
      System.out.printf("RESULT %-10s %s exported as %s%n                  imported back: %s%n", c[0], same ? "ok   " : "WRONG", line, back);
    }
  }
}
