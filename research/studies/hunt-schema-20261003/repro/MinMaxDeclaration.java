import com.arcadedb.database.*;

public class MinMaxDeclaration {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      final Object[][] cases = { //
          { "BOOLEAN", "(max 3)", true }, //
          { "ARRAY_OF_FLOATS", "(max 3)", new float[] { 1f, 2f } }, //
          { "ARRAY_OF_FLOATS", "(min 1)", new float[] { 1f, 2f } }, //
          { "INTEGER", "(max 'abc')", 1 }, //
          { "DATETIME", "(min 'yesterday')", "2026-10-03 10:00:00" } };
      int i = 0;
      for (Object[] c : cases) {
        final String t = "T" + (i++);
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        final String ddl = "CREATE PROPERTY " + t + ".p " + c[0] + " " + c[1];
        try {
          db.command("sql", ddl);
        } catch (Exception e) {
          System.out.println(ddl + " -> refused: " + e.getMessage());
          continue;
        }
        String w;
        try {
          db.transaction(() -> db.newDocument(t).set("p", c[2]).save());
          w = "accepted";
        } catch (Exception e) {
          w = "refused: " + e.getClass().getSimpleName() + ": " + e.getMessage().replaceAll("@[0-9a-f]+", "@...");
        }
        System.out.println(ddl + " -> accepted; then a write of " + (c[2] instanceof float[] f ? "float[" + f.length + "]" : c[2]) + " -> " + w);
      }
    }
  }
}
