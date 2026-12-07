import com.arcadedb.database.*;

import java.math.*;

public class LongOutOfRange {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.i INTEGER");
      db.command("sql", "CREATE PROPERTY T.l LONG");
      final Object[] values = { 3000000000L, new BigInteger("12345678901234567890"), new BigDecimal("1E+20"), 1e19d, Double.POSITIVE_INFINITY,
          -1e19d };
      for (Object v : values) {
        final StringBuilder sb = new StringBuilder(String.format("%-11s %-22s", v.getClass().getSimpleName(), v));
        for (String p : new String[] { "i", "l" }) {
          String r;
          try {
            final RID[] rid = new RID[1];
            db.transaction(() -> rid[0] = db.newDocument("T").set(p, v).save().getIdentity());
            r = "stored " + db.lookupByRID(rid[0], true).asDocument().get(p);
          } catch (Exception e) {
            r = "refused";
          }
          sb.append(String.format("  %s: %-28s", p.equals("i") ? "INTEGER" : "LONG", r));
        }
        System.out.println(sb);
      }
      for (String sql : new String[] { "INSERT INTO T SET l = 12345678901234567890", "INSERT INTO T SET l = 1e19" }) {
        try {
          db.transaction(() -> db.command("sql", sql).close());
          System.out.println(sql + " -> stored " + db.query("sql", "SELECT l FROM T ORDER BY @rid DESC LIMIT 1").next().getProperty("l"));
        } catch (Exception e) {
          System.out.println(sql + " -> refused: " + e.getMessage());
        }
      }
    }
  }
}
