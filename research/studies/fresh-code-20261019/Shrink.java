// REMOVE WHEN: the schema-index findings of the fresh-code-20261019 probe are filed upstream or fixed.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.nio.file.*;
import java.util.*;

public class Shrink {
  static int n;
  // returns outcome of last statement: "ok" or error message
  static String run(List<String> sts, String base) {
    DatabaseFactory f = new DatabaseFactory(base + "/r" + (n++)); Database db = f.create(); String last = "ok";
    try {
      for (int i = 0; i < sts.size(); i++) {
        String st = sts.get(i); boolean dml = st.startsWith("INSERT") || st.startsWith("CREATE VERTEX ") && !st.startsWith("CREATE VERTEX TYPE");
        last = "ok";
        try {
          if (dml) db.begin();
          try (ResultSet rs = db.command("sql", st)) { while (rs.hasNext()) rs.next(); }
          if (dml) db.commit();
        } catch (Exception e) { last = String.valueOf(e.getMessage()); if (dml) try { db.rollback(); } catch (Exception x) {} }
      }
    } finally { db.close(); f.close(); }
    return last;
  }
  public static void main(String[] a) throws Exception {
    String base = a[0]; List<String> sts = new ArrayList<>();
    for (String l : Files.readAllLines(Path.of(a[1]))) { l = l.trim(); if (!l.isEmpty() && !l.startsWith("--")) sts.add(l); }
    String key = a[2]; // substring expected in last statement's error
    if (!run(sts, base).contains(key)) { System.out.println("\nRESULT not reproduced on full input"); System.exit(0); }
    boolean ch = true;
    while (ch) { ch = false;
      for (int i = sts.size() - 2; i >= 0; i--) {
        List<String> c = new ArrayList<>(sts); c.remove(i);
        if (run(c, base).contains(key)) { sts = c; ch = true; }
      }
    }
    System.out.println("\nRESULT shrunk to " + sts.size());
    for (String s : sts) System.out.println("\nRESULT SQL " + s);
    System.out.println("\nRESULT outcome-of-last-on-this-build: " + run(sts, base));
    System.exit(0);
  }
}
