import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class Probe1 {
  static Database db;

  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));

    // 1. GraphBatch edge: declared INTEGER set to null, followed by another property
    db.command("sql", "CREATE VERTEX TYPE N");
    db.command("sql", "CREATE EDGE TYPE E");
    db.command("sql", "CREATE PROPERTY E.w INTEGER");
    final RID[] n = new RID[2];
    db.transaction(() -> {
      n[0] = db.newVertex("N").save().getIdentity();
      n[1] = db.newVertex("N").save().getIdentity();
    });
    try (GraphBatch b = db.batch().build()) {
      b.newEdge(n[0], "E", n[1], "w", null, "q", "hello");
    }
    try {
      for (Edge e : db.lookupByRID(n[0], true).asVertex().getEdges(Vertex.DIRECTION.OUT, "E"))
        System.out.println("1. batch edge w=null,q=hello -> " + e.toMap(false));
    } catch (Throwable t) {
      System.out.println("1. batch edge read: " + t);
    }
    db.transaction(() -> {
      final MutableEdge e = db.lookupByRID(n[0], true).asVertex().newEdge("E", n[1], "w", null, "q", "hello");
      System.out.println("1b. api edge w=null,q=hello -> " + db.lookupByRID(e.getIdentity(), true).asEdge().toMap(false));
    });

    // 2. LIST OF <document type> with non-document elements
    db.command("sql", "CREATE DOCUMENT TYPE Emb");
    db.command("sql", "CREATE DOCUMENT TYPE L");
    db.command("sql", "CREATE PROPERTY L.items LIST OF Emb");
    for (Object v : new Object[] { List.of(1, "a"), List.of(Map.of("x", 1)), List.of(Map.of("@type", "L", "x", 1)) })
      try {
        db.transaction(() -> {
          final RID r = db.newDocument("L").set("items", new ArrayList<>((List<?>) v)).save().getIdentity();
          System.out.println("2. LIST OF Emb set " + v + " -> stored " + db.lookupByRID(r, true).asDocument().get("items"));
        });
      } catch (Throwable t) {
        System.out.println("2. LIST OF Emb set " + v + " -> " + t.getClass().getSimpleName() + ": " + t.getMessage());
      }

    // 3. BOOLEAN written as 0.5, looked up by 0.5
    db.command("sql", "CREATE DOCUMENT TYPE B");
    db.command("sql", "CREATE PROPERTY B.f BOOLEAN");
    db.command("sql", "CREATE DOCUMENT TYPE BI");
    db.command("sql", "CREATE PROPERTY BI.f BOOLEAN");
    db.command("sql", "CREATE INDEX ON BI (f) NOTUNIQUE");
    for (String t : new String[] { "B", "BI" }) {
      db.transaction(() -> db.command("sql", "INSERT INTO " + t + " SET f = ?", 0.5d).close());
      System.out.println("3. " + t + " stored " + db.query("sql", "SELECT f FROM " + t).next().getProperty("f") + "; WHERE f = 0.5 -> "
          + db.query("sql", "SELECT count(*) AS c FROM " + t + " WHERE f = ?", 0.5d).next().getProperty("c") + " rows; WHERE f = true -> "
          + db.query("sql", "SELECT count(*) AS c FROM " + t + " WHERE f = true").next().getProperty("c") + " rows");
    }

    // 4. MIN / MAX on types without an ordering
    String[][] decl = { { "BOOLEAN", "true" }, { "LINK", null }, { "EMBEDDED", null }, { "ARRAY_OF_FLOATS", "arr" } };
    for (String[] d : decl) {
      final String tn = "M_" + d[0];
      db.command("sql", "CREATE DOCUMENT TYPE " + tn);
      try {
        db.command("sql", "CREATE PROPERTY " + tn + ".p " + d[0] + " (max 3)");
        System.out.println("4. CREATE PROPERTY " + tn + ".p " + d[0] + " (max 3) accepted");
      } catch (Throwable t) {
        System.out.println("4. CREATE PROPERTY " + d[0] + " (max 3) -> " + t.getMessage());
        continue;
      }
      try {
        db.transaction(() -> {
          final MutableDocument doc = db.newDocument(tn);
          if (d[0].equals("BOOLEAN"))
            doc.set("p", true);
          else if (d[0].equals("LINK"))
            doc.set("p", n[0]);
          else if (d[0].equals("EMBEDDED"))
            doc.newEmbeddedDocument("Emb", "p");
          else
            doc.set("p", new float[] { 1f, 2f });
          doc.save();
        });
        System.out.println("4.   write to " + d[0] + " (max 3) accepted");
      } catch (Throwable t) {
        System.out.println("4.   write to " + d[0] + " (max 3) -> " + t.getClass().getSimpleName() + ": " + t.getMessage());
      }
    }

    // 5. ALTER PROPERTY MAX with a non-number on an INTEGER
    db.command("sql", "CREATE DOCUMENT TYPE X");
    db.command("sql", "CREATE PROPERTY X.i INTEGER");
    try {
      db.command("sql", "ALTER PROPERTY X.i MAX 'abc'");
      System.out.println("5. ALTER PROPERTY X.i MAX 'abc' accepted");
      db.transaction(() -> db.newDocument("X").set("i", 1).save());
      System.out.println("5.   write i=1 accepted");
    } catch (Throwable t) {
      System.out.println("5. -> " + t.getClass().getSimpleName() + ": " + t.getMessage());
    }
    db.close();
    System.exit(0);
  }
}
