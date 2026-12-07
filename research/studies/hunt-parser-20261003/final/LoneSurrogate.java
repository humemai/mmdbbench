import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** A String holding a lone UTF-16 surrogate is stored as '?': the write succeeds, the value read back is another string, and a UNIQUE index sees it equal to "?". */
public class LoneSurrogate {
  static String show(String s) { StringBuilder sb = new StringBuilder(); for (char c : s.toCharArray()) sb.append(String.format("\\u%04x", (int) c)); return sb.toString(); }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db0 = f.create();
    final Database db = db0;
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    System.out.println("JDK: \"\\uD83D\".getBytes(UTF-8) = " + Arrays.toString("\uD83D".getBytes(java.nio.charset.StandardCharsets.UTF_8)) + ", DatabaseFactory default charset = " + DatabaseFactory.getDefaultCharset());
    db.command("sql", "CREATE DOCUMENT TYPE S");
    db.command("sql", "CREATE PROPERTY S.id INTEGER");
    db.command("sql", "CREATE PROPERTY S.s STRING");
    db.command("sql", "CREATE DOCUMENT TYPE U");
    db.command("sql", "CREATE PROPERTY U.s STRING");
    db.command("sql", "CREATE INDEX ON U (s) UNIQUE");
    String[] vals = {"abc", "😀", "\uD83D", "\uDE00", "a\uD83Db", "?"};
    db.transaction(() -> { for (int i = 0; i < vals.length; i++) { MutableDocument d = db.newDocument("S"); d.set("id", i); d.set("s", vals[i]); d.save(); } });
    System.out.println("stored through the Java API, read back through SQL (same session):");
    try (ResultSet rs = db.query("sql", "SELECT id, s FROM S ORDER BY id")) {
      while (rs.hasNext()) { Result r = rs.next(); int id = r.getProperty("id"); String got = r.getProperty("s"); System.out.println("  id=" + id + " wrote " + show(vals[id]) + " read " + show(got) + (vals[id].equals(got) ? "" : "   <== different")); }
    }
    db.close();
    Database db2 = f.open();
    System.out.println("after close and reopen:");
    try (ResultSet rs = db2.query("sql", "SELECT id, s FROM S ORDER BY id")) {
      while (rs.hasNext()) { Result r = rs.next(); int id = r.getProperty("id"); String got = r.getProperty("s"); System.out.println("  id=" + id + " wrote " + show(vals[id]) + " read " + show(got) + (vals[id].equals(got) ? "" : "   <== different")); }
    }
    System.out.println("WHERE s = '?' matches ids:");
    try (ResultSet rs = db2.query("sql", "SELECT id FROM S WHERE s = ? ORDER BY id", "?")) { StringBuilder sb = new StringBuilder(); while (rs.hasNext()) sb.append(rs.next().<Integer>getProperty("id")).append(' '); System.out.println("  " + sb); }
    System.out.println("UNIQUE index on U.s: insert \"?\" then the lone surrogate U+D83D:");
    try {
      Database d2 = db2;
      d2.transaction(() -> { MutableDocument d = d2.newDocument("U"); d.set("s", "?"); d.save(); });
      d2.transaction(() -> { MutableDocument d = d2.newDocument("U"); d.set("s", "\uD83D"); d.save(); });
      System.out.println("  both inserted");
    } catch (Throwable t) { System.out.println("  " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]); }
    db2.close();
  }
}
