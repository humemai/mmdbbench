// REMOVE WHEN: the full-text hunt of 2026-10-17 is folded into issues-trail.md
import com.arcadedb.database.*; import com.arcadedb.schema.*; import com.arcadedb.query.sql.executor.*; import java.util.*;
public class Min {
  static Database db;
  static String q(String w) { StringBuilder b = new StringBuilder(); try (ResultSet rs = db.query("sql", "select id from L where SEARCH_FIELDS(['tags'], ?) = true order by id", w)) { while (rs.hasNext()) b.append(rs.next().<Integer>getProperty("id")).append(","); } return b.toString(); }
  static String scan(String w) { StringBuilder b = new StringBuilder(); try (ResultSet rs = db.query("sql", "select from L order by id")) { while (rs.hasNext()) { Result x = rs.next(); List<String> l = x.getProperty("tags"); if (l != null && l.stream().anyMatch(s -> s != null && s.toLowerCase().equals(w))) b.append(x.<Integer>getProperty("id")).append(","); } } return b.toString(); }
  public static void main(String[] a) throws Exception {
    List<List<String>> lists = new ArrayList<>();
    lists.add(Arrays.asList("beta")); lists.add(Arrays.asList("beta","beta")); lists.add(Arrays.asList("beta","BETA")); lists.add(Arrays.asList("beta","alpha")); lists.add(Arrays.asList("alpha")); lists.add(new ArrayList<>()); lists.add(null); lists.add(Arrays.asList("beta", null)); lists.add(Arrays.asList(null, "beta")); lists.add(Arrays.asList("beta alpha","beta"));
    int bad = 0;
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists()) f.open().drop(); db = f.create();
      for (int i = 0; i < lists.size(); i++) for (int j = 0; j < lists.size(); j++) {
        db.transaction(() -> { DocumentType t = db.getSchema().getOrCreateDocumentType("L"); if (!t.existsProperty("tags")) { t.createProperty("id", Type.INTEGER); t.createProperty("tags", Type.LIST); } });
        if (db.getSchema().getIndexes().length == 0 || Arrays.stream(db.getSchema().getIndexes()).noneMatch(x -> x.getType() == Schema.INDEX_TYPE.FULL_TEXT)) db.command("sql", "CREATE INDEX ON L (tags BY ITEM) FULL_TEXT");
        final int fi = i, fj = j;
        db.transaction(() -> db.newDocument("L").set("id", fi * 100 + fj).set("tags", lists.get(fi)).save());
        db.transaction(() -> { try (ResultSet rs = db.query("sql", "select from L where id=?", fi * 100 + fj)) { rs.next().toElement().modify().set("tags", lists.get(fj)).save(); } });
        String x = q("beta"), y = scan("beta");
        if (!x.equals(y)) { bad++; System.out.println("CANDIDATE old=" + lists.get(i) + " new=" + lists.get(j) + " index=" + x.length() + " scan=" + y.length() + " idxIds=" + x + " scanIds=" + y); }
        for (String ww : new String[]{"alpha"}) if (!q(ww).equals(scan(ww))) { bad++; System.out.println("CANDIDATE alpha old=" + lists.get(i) + " new=" + lists.get(j)); }
        db.transaction(() -> db.command("sql", "delete from L"));
        String z = q("beta"); if (!z.isEmpty()) { bad++; System.out.println("CANDIDATE after delete-all still " + z + " (old=" + lists.get(i) + " new=" + lists.get(j) + ")"); }
      }
      db.close();
    }
    System.out.println("TOTAL " + bad); System.exit(0);
  }
}
