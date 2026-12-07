import com.arcadedb.database.*;
import com.arcadedb.graph.*;

public class GraphBatchEdgeSkipsSchema {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    // edge type, declaration of its property p, value written (null = p not written at all)
    final Object[][] cases = { //
        { "E_SHORT", "SHORT", 40000 }, //
        { "E_INTEGER", "INTEGER", 3000000000L }, //
        { "E_BYTE", "BYTE", 12 }, //
        { "E_MICROS", "DATETIME_MICROS", 1791000000000L }, //
        { "E_MANDATORY", "STRING (mandatory true)", null }, //
        { "E_MIN", "INTEGER (min 10)", 5 }, //
        { "E_REGEXP", "STRING (regexp '[a-z]+')", "ABC" }, //
        { "E_DEFAULT", "STRING (default 'dflt')", null } };
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE N");
      db.command("sql", "CREATE EDGE TYPE F");
      for (Object[] c : cases) {
        db.command("sql", "CREATE EDGE TYPE " + c[0]);
        db.command("sql", "CREATE PROPERTY " + c[0] + ".p " + c[1]);
      }
      for (Object[] c : cases) {
        final String type = (String) c[0];
        final Object[] props = c[2] == null ? new Object[] { "other", 1 } : new Object[] { "p", c[2] };
        final RID[] v = new RID[6];
        db.transaction(() -> {
          for (int i = 0; i < 6; i++)
            v[i] = db.newVertex("N").save().getIdentity();
        });
        String api, batch, mixed;
        try {
          db.transaction(() -> db.lookupByRID(v[0], true).asVertex().modify().newEdge(type, v[1], props));
          api = read(db, v[0], type);
        } catch (Exception e) {
          api = "refused: " + e.getClass().getSimpleName();
        }
        try {
          try (GraphBatch b = db.batch().build()) {
            b.newEdge(v[2], type, v[3], props);
          }
          batch = read(db, v[2], type);
        } catch (Exception e) {
          batch = "refused: " + e.getClass().getSimpleName();
        }
        try {
          try (GraphBatch b = db.batch().build()) {
            b.newEdge(v[4], type, v[5], props);
            b.newEdge(v[4], "F", v[5]); // an edge of a second type in the same batch
          }
          mixed = read(db, v[4], type);
        } catch (Exception e) {
          mixed = "refused: " + e.getClass().getSimpleName();
        }
        System.out.printf("%-26s %-15s Vertex.newEdge: %-28s GraphBatch.newEdge: %-28s same, batch also holding an F edge: %s%n", c[1],
            c[2] == null ? "(p not set)" : c[2], api, batch, mixed);
      }
    }
  }

  static String read(Database db, RID from, String type) {
    for (Edge e : db.lookupByRID(from, true).asVertex().getEdges(Vertex.DIRECTION.OUT, type))
      return e.has("p") ? "p = " + e.get("p") : "p absent";
    return "no edge";
  }
}
