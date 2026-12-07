import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/** Same loop as LostUpdateGrowingVertices, recording the n each committed update wrote and the string length it read. args: db [path java|sql] */
public class H1Diag {
  record W(int rec, int wroteN, int readLen, int thread, long seq) {}

  public static void main(String[] args) throws Exception {
    String path = args.length > 1 ? args[1] : "java";
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists()) factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    int records = 40, threads = 12, updatesPerThread = 300;
    String chunk = "y".repeat(2000);
    RID[] rids = new RID[records];
    db.transaction(() -> { for (int i = 0; i < records; i++) rids[i] = db.newVertex("V").set("n", 0).set("s", "").save().getIdentity(); });
    ConcurrentLinkedQueue<W> log = new ConcurrentLinkedQueue<>();
    AtomicLong seqGen = new AtomicLong();
    ExecutorService pool = Executors.newFixedThreadPool(threads);
    List<Future<?>> futures = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      int seed = t;
      futures.add(pool.submit(() -> {
        Random random = new Random(seed);
        for (int u = 0; u < updatesPerThread; u++) {
          int i = random.nextInt(records);
          int[] w = new int[2];
          db.transaction(() -> {
            if (path.equals("java")) {
              MutableVertex v = db.lookupByRID(rids[i], true).asVertex().modify();
              w[0] = v.getInteger("n") + 1; w[1] = v.getString("s").length();
              v.set("n", w[0]);
              v.set("s", v.getString("s") + chunk);
              v.save();
            } else {
              try (var rs = db.command("sql", "UPDATE " + rids[i] + " SET n = n + 1, s = s + ? RETURN AFTER", chunk)) { var r = rs.next(); w[0] = r.getProperty("n"); w[1] = ((String) r.getProperty("s")).length() - chunk.length(); }
            }
          }, false, 100_000);
          log.add(new W(i, w[0], w[1], seed, seqGen.incrementAndGet()));
        }
      }));
    }
    for (Future<?> f : futures) f.get();
    pool.shutdown();
    Map<Integer, List<W>> per = new HashMap<>();
    for (W w : log) per.computeIfAbsent(w.rec(), z -> new ArrayList<>()).add(w);
    int totalLost = 0;
    for (int i = 0; i < records; i++) {
      Vertex v = db.lookupByRID(rids[i], true).asVertex();
      int n = v.getInteger("n"), committed = per.getOrDefault(i, List.of()).size();
      if (n != committed) {
        totalLost += committed - n;
        Map<Integer, List<W>> byN = new TreeMap<>();
        for (W w : per.get(i)) byN.computeIfAbsent(w.wroteN(), z -> new ArrayList<>()).add(w);
        StringBuilder sb = new StringBuilder();
        for (var e : byN.entrySet()) if (e.getValue().size() > 1) sb.append(" n=").append(e.getKey()).append(" written by ").append(e.getValue());
        int maxN = byN.keySet().stream().max(Integer::compare).orElse(0);
        System.out.println("record " + i + ": final n=" + n + " len=" + v.getString("s").length() + " committed=" + committed + " max wroteN=" + maxN + " duplicates:" + sb);
      }
    }
    System.out.println("RESULT path=" + path + " lost=" + totalLost);
    db.close();
  }
}
