import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

public class DecProbe {
  public static void main(String[] args) {
    int n = Integer.parseInt(args.length > 1 ? args[1] : "2000");
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String t : new String[] { "Scan", "Idx" }) {
      db.command("sql", "CREATE VERTEX TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".dec DECIMAL");
    }
    db.command("sql", "CREATE INDEX ON Idx (dec) NOTUNIQUE");
    Random rnd = new Random(42);
    List<BigDecimal> vals = new ArrayList<>();
    for (int i = 0; i < n; i++) {
      int v = rnd.nextInt(4001) - 2000;
      int minScale = v % 100 == 0 ? 0 : (v % 10 == 0 ? 1 : 2);
      int sc = minScale + rnd.nextInt(4 - minScale);
      vals.add(BigDecimal.valueOf(v, 2).setScale(sc));
    }
    int batch = Integer.parseInt(args.length > 2 ? args[2] : "1000000");
    for (int from = 0; from < vals.size(); from += batch) {
      final List<BigDecimal> part = vals.subList(from, Math.min(vals.size(), from + batch));
      db.transaction(() -> {
        for (BigDecimal b : part) {
          db.newVertex("Scan").set("dec", b).save();
          db.newVertex("Idx").set("dec", b).save();
        }
      });
    }
    System.out.println("index: " + db.getSchema().getType("Idx").getAllIndexes(false).iterator().next());
    for (String w : new String[] { "dec = 1.5", "dec = 5", "dec = 0", "dec > 19", "dec < -19.5" }) {
      for (String t : new String[] { "Scan", "Idx" }) {
        Map<String, Integer> hist = new TreeMap<>();
        int c = 0;
        try (ResultSet rs = db.query("sql", "SELECT dec FROM " + t + " WHERE " + w)) {
          while (rs.hasNext()) {
            Object d = rs.next().getProperty("dec");
            hist.merge(String.valueOf(d), 1, Integer::sum);
            c++;
          }
        } catch (Exception e) {
          System.out.println(t + " " + w + " -> " + e);
          continue;
        }
        String h = hist.toString();
        System.out.println(t + " " + w + " -> " + c + " " + (h.length() > 300 ? h.substring(0, 300) + "..." : h));
      }
    }
    db.close();
  }
}
