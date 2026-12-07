import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** For the records the API self-query misses: ask the same question through SQL vectorNeighbors, and print the index stats. */
public class VecSelf2 {
  static float[] toF(Object o) { List<?> l = o instanceof List ? (List<?>) o : null; if (o instanceof float[]) return (float[]) o; float[] f = new float[l.size()]; for (int i = 0; i < f.length; i++) f[i] = ((Number) l.get(i)).floatValue(); return f; }
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    Database db = new DatabaseFactory(a[0]).open();
    TypeIndex vi = (TypeIndex) db.getSchema().getIndexByName("P[emb]");
    for (IndexInternal ii : vi.getIndexesOnBuckets()) System.out.println("stats " + ((LSMVectorIndex) ii).getStats());
    int sqlMiss = 0, n = 0;
    Iterator<com.arcadedb.database.Record> it = db.iterateType("P", false);
    while (it.hasNext()) {
      Document d = (Document) it.next();
      n++;
      boolean found = false;
      try (ResultSet rs = db.query("sql", "SELECT expand(vectorNeighbors('P[emb]', ?, 10, 400))", toF(d.get("emb")))) {
        while (rs.hasNext()) { Result r = rs.next(); if (r.getIdentity().isPresent() && r.getIdentity().get().equals(d.getIdentity())) found = true; }
      }
      if (!found) { sqlMiss++; if (sqlMiss <= 5) System.out.println("  SQL vectorNeighbors(..., 10, 400) of the record's own vector does not return " + d.getIdentity()); }
    }
    System.out.println("SQL: " + n + " records, own record missing from the top 10 for " + sqlMiss);
    db.close();
  }
}
