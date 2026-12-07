import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.lsm.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

// DecProbe2 DB N BATCH SCALEMODE(mixed|fixed) WAIT_COMPACTION(true|false)
public class DecProbe2 {
  public static void main(String[] args) throws Exception {
    int n = Integer.parseInt(args[1]);
    int batch = Integer.parseInt(args[2]);
    String scaleMode = args[3];
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Idx");
    db.command("sql", "CREATE PROPERTY Idx.dec DECIMAL");
    db.command("sql", "CREATE INDEX ON Idx (dec) NOTUNIQUE");
    Random rnd = new Random(42);
    List<BigDecimal> vals = new ArrayList<>();
    for (int i = 0; i < n; i++) {
      int v = rnd.nextInt(4001) - 2000;
      int minScale = v % 100 == 0 ? 0 : (v % 10 == 0 ? 1 : 2);
      int sc = scaleMode.equals("mixed") ? minScale + rnd.nextInt(4 - minScale) : 2;
      vals.add(BigDecimal.valueOf(v, 2).setScale(sc));
    }
    for (int from = 0; from < vals.size(); from += batch) {
      final List<BigDecimal> part = vals.subList(from, Math.min(vals.size(), from + batch));
      db.transaction(() -> {
        for (BigDecimal b : part)
          db.newDocument("Idx").set("dec", b).save();
      });
    }
    TypeIndex ti = (TypeIndex) db.getSchema().getType("Idx").getAllIndexes(false).iterator().next();
    for (IndexInternal bi : ti.getIndexesOnBuckets()) {
      LSMTreeIndex lsm = (LSMTreeIndex) bi;
      System.out.println("bucket index " + lsm.getName() + " mutable pages=" + lsm.getMutableIndex().getTotalPages()
          + " compacted=" + (lsm.getMutableIndex().getSubIndex() != null));
    }
    int bad = 0;
    for (String lit : new String[] { "1.5", "5", "0", "-7.25", "12.3", "19.99" }) {
      long expect = vals.stream().filter(b -> b.compareTo(new BigDecimal(lit)) == 0).count();
      long got = db.query("sql", "SELECT count(*) AS c FROM Idx WHERE dec = " + lit).next().<Number>getProperty("c").longValue();
      long gotNoIdx = db.query("sql", "SELECT count(*) AS c FROM Idx WHERE dec + 0 = " + lit).next().<Number>getProperty("c").longValue();
      System.out.println("dec = " + lit + ": expected " + expect + ", index " + got + ", dec + 0 (no index) " + gotNoIdx);
    }
    db.close();
  }
}
