// REMOVE WHEN: the schema-index findings of the fresh-code-20261019 probe are filed upstream or fixed.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import java.nio.file.*;
import java.util.*;

public class Min2 {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); Database db = f.create();
    for (String st : Files.readAllLines(Path.of(a[1]))) {
      st = st.trim(); if (st.isEmpty() || st.startsWith("--")) continue;
      boolean dml = st.startsWith("INSERT") || st.startsWith("CREATE VERTEX ") && !st.startsWith("CREATE VERTEX TYPE");
      try { if (dml) db.begin(); try (ResultSet rs = db.command("sql", st)) { while (rs.hasNext()) rs.next(); } if (dml) db.commit(); System.out.println("\nRESULT ok: " + st); }
      catch (Exception e) { if (dml) try { db.rollback(); } catch (Exception x) {} System.out.println("\nRESULT refused: " + st + " -- " + String.valueOf(e.getMessage()).replace('\n',' ')); }
    }
    Schema s = db.getSchema();
    for (DocumentType t : s.getTypes()) {
      StringBuilder sb = new StringBuilder();
      for (var b : t.getBuckets(false)) { Object o = s.getTypeNameByBucketId(b.getFileId()); sb.append(b.getName()).append("->").append(String.valueOf(o)).append(' '); }
      System.out.println("\nRESULT STATE type " + t.getName() + " buckets: " + sb);
    }
    db.close(); f.close(); System.exit(0);
  }
}
