import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class H2Stale {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    for (String kind : new String[] {"NOTUNIQUE", "NOTUNIQUE_HASH"}) {
      String t = "T_" + kind;
      db.command("sql", "CREATE VERTEX TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".k INTEGER");
      db.command("sql", "CREATE INDEX ON " + t + " (k) " + kind);
      RID[] r = new RID[2];
      db.transaction(() -> r[0] = db.newVertex(t).set("k", 0).save().getIdentity());
      db.transaction(() -> db.command("sql", "UPDATE " + t + " SET k = 1 WHERE k = 0"));
      db.transaction(() -> db.command("sql", "DELETE FROM " + t + " WHERE k = 1"));
      db.transaction(() -> r[1] = db.newVertex(t).set("k", 5).save().getIdentity());
      System.out.println(kind + ": deleted " + r[0] + ", new record " + r[1] + " has k = 5");
      for (String q : new String[] {"SELECT @rid AS rid, k FROM " + t + " WHERE k = 1", "SELECT count(*) AS c FROM " + t + " WHERE k = 1", "SELECT count(*) AS c FROM " + t + " WHERE k = 5"})
        try (ResultSet rs = db.query("sql", q)) { List<String> rows = new ArrayList<>(); while (rs.hasNext()) rows.add(rs.next().toJSON().toString()); System.out.println("  sql " + q + " -> " + rows); }
      try (ResultSet rs = db.query("opencypher", "MATCH (x:" + t + " {k: 1}) RETURN x.k AS k")) { List<String> rows = new ArrayList<>(); while (rs.hasNext()) rows.add(rs.next().toJSON().toString()); System.out.println("  cypher MATCH {k: 1} -> " + rows); }
      List<RID> l = new ArrayList<>(); IndexCursor c = db.lookupByKey(t, "k", 1); while (c.hasNext()) l.add(c.next().getIdentity());
      System.out.println("  lookupByKey(k = 1) -> " + l);
    }
    db.close();
  }
}
