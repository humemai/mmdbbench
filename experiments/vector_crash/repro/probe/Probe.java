import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;
public class Probe {
  public static void main(String[] a) throws Exception {
    try (com.arcadedb.database.DatabaseFactory f = new com.arcadedb.database.DatabaseFactory(a[0])) {
      Database db = f.open();
      List<Long> ids = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT id FROM " + a[1])) { while (rs.hasNext()) ids.add(rs.next().<Number>getProperty("id").longValue()); }
      System.out.println("PROBE-MAIN rows=" + ids.size());
      class Cm { long id; Cm(long i){id=i;} }
      List<Cm> l = new ArrayList<>(); for (long i : ids) l.add(new Cm(i));
      run(db, l, a[1]);
      db.close();
    }
  }
  static void run(Database db, List<?> alive, String T) throws Exception {
    List<Long> ids = new ArrayList<>();
    for (Object o : alive) { try { var f = o.getClass().getDeclaredField("id"); f.setAccessible(true); ids.add(f.getLong(o)); } catch (Exception e) { throw new RuntimeException(e); } }
    System.out.println("PROBE alive=" + ids.size());
    int efs[] = {100, 1000, 5000};
    List<Long> miss = new ArrayList<>();
    long t0 = System.nanoTime();
    for (long id : ids) if (!Common.ids(db, Common.nnSql(T, 10, 100), Common.vec(id, 0)).contains(id)) miss.add(id);
    System.out.println("PROBE full_scan_ef100 miss=" + miss.size() + " of " + ids.size() + " ms=" + (System.nanoTime() - t0) / 1_000_000 + " ids=" + miss);
    for (long id : miss) {
      float[] q = Common.vec(id, 0);
      StringBuilder sb = new StringBuilder("PROBE miss id=" + id);
      try (ResultSet rs = db.query("sql", "SELECT id, embedding, vectorCosineSimilarity(embedding, ?) AS s FROM " + T + " WHERE id = ?", new Object[] { q, id })) {
        int n = 0;
        while (rs.hasNext()) { var r = rs.next(); n++; Object e = r.getProperty("embedding"); sb.append(" row_s=").append(r.<Object>getProperty("s")).append(" vec_len=").append(e instanceof float[] f ? f.length : (e == null ? -1 : e.getClass().getSimpleName())); }
        sb.append(" rows_by_id=").append(n);
      }
      for (int ef : efs) { List<Long> r = Common.ids(db, Common.nnSql(T, 10, ef), q); sb.append(" ef").append(ef).append("_found=").append(r.contains(id)).append(" n=").append(r.size()); }
      List<Long> r100 = Common.ids(db, Common.nnSql(T, 10, 100), q);
      sb.append(" ef100_again=").append(r100.contains(id));
      List<Long> ex = Common.ids(db, Common.exactSql(T, 10), q);
      sb.append(" exact_top10_contains=").append(ex.contains(id)).append(" exact_rank=").append(ex.indexOf(id));
      for (int k : new int[] { 20, 50, 100 }) { List<Long> r = Common.ids(db, Common.nnSql(T, k, 100), q); sb.append(" k").append(k).append("ef100_found=").append(r.contains(id)).append("@").append(r.indexOf(id)); }
      System.out.println(sb);
    }
    System.out.flush();
  }
}
