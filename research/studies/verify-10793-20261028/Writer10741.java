// Writer10741: the issue's writer (ArcadeData/arcadedb#10741). Creates 10,000 vertices and 20,000 edges with a GraphBatch, flushes every 5,000 edges,
// prints "edges flushed" and sleeps so the caller can kill -9 it before close() is reached.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.GraphBatch;

public class Writer10741 {
  public static void main(final String[] args) throws Exception {
    final Database db = new DatabaseFactory(args[0]).create();
    for (final String s : new String[] { "CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E",
        "CREATE PROPERTY E.eid INTEGER" })
      db.command("sql", s);
    final GraphBatch gb = db.batch().build();
    final Object[][] props = new Object[10_000][];
    for (int i = 0; i < 10_000; i++)
      props[i] = new Object[] { "id", i };
    final RID[] rids = gb.createVertices("V", props);
    for (int e0 = 0; e0 < 20_000; e0 += 5_000) {
      for (int i = e0; i < e0 + 5_000; i++)
        gb.newEdge(rids[(i * 7) % 10_000], "E", rids[(i * 13 + 1) % 10_000], "eid", i);
      gb.flush();
    }
    System.out.println("edges flushed");
    System.out.flush();
    Thread.sleep(3_600_000); // kill -9 here; close() is never reached
  }
}
