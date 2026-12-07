// REMOVE WHEN: the full-text hunt of 2026-10-17 is folded into issues-trail.md
import com.arcadedb.database.*; import com.arcadedb.schema.*; import com.arcadedb.query.sql.executor.*; import java.util.*;
public class Min2 {
  static Database db;
  static String q() { StringBuilder b = new StringBuilder(); try (ResultSet rs = db.query("sql", "select id from L where SEARCH_FIELDS(['tags'], 'beta') = true order by id")) { while (rs.hasNext()) b.append(rs.next().<Integer>getProperty("id")).append(","); } return b.toString(); }
  public static void main(String[] a) throws Exception {
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists()) f.open().drop(); db = f.create();
      db.transaction(() -> { DocumentType t = db.getSchema().createDocumentType("L"); t.createProperty("id", Type.INTEGER); t.createProperty("tags", Type.LIST); });
      db.command("sql", "CREATE INDEX ON L (tags BY ITEM) FULL_TEXT");
      db.transaction(() -> { db.newDocument("L").set("id", 1).set("tags", List.of("beta", "BETA")).save(); db.newDocument("L").set("id", 2).set("tags", List.of("beta", "beta")).save(); db.newDocument("L").set("id", 3).set("tags", List.of("beta", "Beta", "beta")).save(); });
      System.out.println("after insert, index returns ids: " + q() + "  (scan: 1,2,3,)");
      db.transaction(() -> { for (int id = 1; id <= 3; id++) { try (ResultSet rs = db.query("sql", "select from L where id=?", id)) { rs.next().toElement().modify().set("tags", List.of("beta")).save(); } } });
      System.out.println("after update of every tags to [beta], index returns ids: " + q() + "  (scan: 1,2,3,)");
      db.close();
    }
    System.exit(0);
  }
}
