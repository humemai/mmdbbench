import com.arcadedb.database.*;

public class ReadonlyArrayProperty {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final Object[][] cases = { { "STRING", "abc" }, { "BINARY", new byte[] { 1, 2, 3 } }, { "ARRAY_OF_FLOATS", new float[] { 0.1f, 0.2f } },
        { "ARRAY_OF_INTEGERS", new int[] { 1, 2 } } };
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (Object[] c : cases) {
        final String t = "T_" + c[0];
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".p " + c[0] + " (readonly true)");
        final RID[] rid = new RID[1];
        db.transaction(() -> rid[0] = db.newDocument(t).set("p", c[1]).set("note", "a").save().getIdentity());
        String sql, api;
        try {
          db.transaction(() -> db.command("sql", "UPDATE " + rid[0] + " SET note = 'b'").close());
          sql = "accepted";
        } catch (Exception e) {
          sql = "refused: " + e.getMessage();
        }
        try {
          db.transaction(() -> db.lookupByRID(rid[0], true).asDocument().modify().set("note", "c").save());
          api = "accepted";
        } catch (Exception e) {
          api = "refused";
        }
        System.out.printf("%-17s readonly, UPDATE of note: SQL %s; modify().set(\"note\").save() %s%n", c[0], sql.replaceAll("@[0-9a-f]+", "@..."),
            api);
      }
    }
  }
}
