import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/** T threads: create edges of type ET between random vertices (Java API) or delete a random vertex. Count edges left pointing at a deleted vertex. args: db threads ops vertices edgeType */
public class H12UnidirChurn {
  public static void main(String[] a) throws Exception {
    int T = Integer.parseInt(a[1]), ops = Integer.parseInt(a[2]), NV = Integer.parseInt(a[3]);
    String et = a[4];
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
    db.command("sql", "CREATE EDGE TYPE E");
    RID[] vs = new RID[NV];
    db.transaction(() -> { for (int i = 0; i < NV; i++) vs[i] = db.newVertex("V").set("i", i).save().getIdentity(); });
    AtomicLong created = new AtomicLong(), deleted = new AtomicLong(), failed = new AtomicLong();
    ExecutorService ex = Executors.newFixedThreadPool(T);
    List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < T; t++) {
      int seed = t;
      fs.add(ex.submit(() -> {
        Random r = new Random(seed);
        for (int i = 0; i < ops; i++) {
          int x = r.nextInt(NV), y = r.nextInt(NV);
          boolean del = r.nextInt(20) == 0;
          try {
            db.transaction(() -> {
              if (del) db.lookupByRID(vs[x], true).asVertex().delete();
              else db.lookupByRID(vs[x], true).asVertex().newEdge(et, db.lookupByRID(vs[y], true).asVertex());
            }, false, 1000);
            (del ? deleted : created).incrementAndGet();
          } catch (Exception e) { failed.incrementAndGet(); }
        }
      }));
    }
    for (Future<?> fu : fs) fu.get(20, TimeUnit.MINUTES);
    ex.shutdown();
    long edges = 0, dangling = 0;
    Iterator<? extends Identifiable> it = db.iterateType(et, true);
    while (it.hasNext()) {
      Edge e = it.next().asEdge(); edges++;
      try { db.lookupByRID(e.getIn().getIdentity(), true); db.lookupByRID(e.getOut().getIdentity(), true); } catch (RecordNotFoundException x) { dangling++; }
    }
    System.out.println("RESULT " + et + ": edges created " + created + ", vertices deleted " + deleted + ", failed " + failed + ", edges left " + edges + ", pointing at a deleted vertex " + dangling + (dangling == 0 ? " OK" : " FAIL"));
    db.close();
  }
}
