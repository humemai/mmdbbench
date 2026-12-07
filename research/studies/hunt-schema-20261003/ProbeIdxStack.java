import com.arcadedb.database.*;
public class ProbeIdxStack {
  public static void main(String[] args) {
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (String[] c : new String[][] { { "DATETIME", "s" }, { "DECIMAL", "b" }, { "LINK", "s" } }) {
        final String t = "T" + c[0];
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".p " + c[0]);
        db.command("sql", "CREATE INDEX ON " + t + " (p) NOTUNIQUE");
        try {
          db.transaction(() -> db.newDocument(t).set("p", c[1].equals("s") ? (Object) "abc1" : (Object) Boolean.TRUE).save());
        } catch (Exception e) {
          Throwable r = e; while (r.getCause() != null && r.getCause() != r) r = r.getCause();
          System.out.println("== " + c[0] + ": " + r);
          for (StackTraceElement s : r.getStackTrace()) { if (s.getClassName().startsWith("com.arcadedb")) System.out.println("   " + s); }
        }
      }
    }
  }
}
