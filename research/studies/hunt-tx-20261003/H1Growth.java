import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * H1: concurrent read-modify-write on records that share pages and grow (slot merge, placeholders, multi-page).
 * Each op on record id: n += 1 and append a unique token to string s. Three write paths mixed across threads:
 * Java API, SQL UPDATE, Cypher SET. Model: per id, the count and the exact token set of committed ops.
 * args: db threads opsPerThread records [tokenPad]
 */
public class H1Growth {
  public static void main(String[] a) throws Exception {
    String path = a[0];
    int threads = Integer.parseInt(a[1]), ops = Integer.parseInt(a[2]), N = Integer.parseInt(a[3]);
    int pad = a.length > 4 ? Integer.parseInt(a[4]) : 8;
    String modes = a.length > 5 ? a[5] : "JSC";
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version")
        + " threads=" + threads + " ops=" + ops + " N=" + N + " pad=" + pad + " modes=" + modes);
    DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE D");
    db.command("sql", "CREATE PROPERTY D.id INTEGER");
    db.command("sql", "CREATE INDEX ON D (id) UNIQUE");
    RID[] rids = new RID[N];
    db.transaction(() -> {
      for (int i = 0; i < N; i++) rids[i] = db.newVertex("D").set("id", i).set("n", 0).set("s", "").save().getIdentity();
    });
    ConcurrentHashMap<Integer, Set<String>> model = new ConcurrentHashMap<>();
    for (int i = 0; i < N; i++) model.put(i, ConcurrentHashMap.newKeySet());
    AtomicLong failed = new AtomicLong();
    ConcurrentHashMap<String, String> info = new ConcurrentHashMap<>();
    ConcurrentHashMap<String, AtomicLong> errs = new ConcurrentHashMap<>();
    ExecutorService ex = Executors.newFixedThreadPool(threads);
    List<Future<?>> fs = new ArrayList<>();
    String padding = "x".repeat(pad);
    for (int t = 0; t < threads; t++) {
      final int tid = t;
      final char mode = modes.charAt(t % modes.length());
      fs.add(ex.submit(() -> {
        Random r = new Random(tid * 7919L);
        for (int k = 0; k < ops; k++) {
          int id = r.nextInt(N);
          String tok = "t" + tid + "_" + k + padding;
          final int[] written = new int[] {-1, -1};
          try {
            boolean ok;
            switch (mode) {
            case 'J' -> ok = db.transaction(() -> {
                MutableVertex v = db.lookupByRID(rids[id], true).asVertex().modify();
                written[0] = v.getInteger("n") + 1;
                written[1] = v.getString("s").length();
                v.set("n", v.getInteger("n") + 1);
                v.set("s", v.getString("s") + "," + tok);
                v.save();
              }, false, 100000);
            case 'S' -> ok = db.transaction(() -> {
                db.command("sql", "UPDATE D SET n = n + 1, s = s + ',' + ? WHERE id = ?", tok, id);
              }, false, 100000);
            default -> ok = db.transaction(() -> {
                db.command("opencypher", "MATCH (d:D {id: $id}) SET d.n = d.n + 1, d.s = d.s + ',' + $tok", Map.of("id", id, "tok", tok));
              }, false, 100000);
            }
            model.get(id).add(tok);
            info.put(tok.replace("x", ""), "wroteN=" + written[0] + " readLen=" + written[1]);
          } catch (Throwable e) {
            failed.incrementAndGet();
            errs.computeIfAbsent(e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0], x -> new AtomicLong()).incrementAndGet();
          }
        }
      }));
    }
    for (Future<?> fu : fs) fu.get(30, TimeUnit.MINUTES);
    ex.shutdown();
    System.out.println("failed ops: " + failed + " " + errs);
    int bad = 0;
    long sumN = 0, sumModel = 0;
    for (int i = 0; i < N; i++) {
      Vertex v = db.lookupByRID(rids[i], true).asVertex();
      int n = v.getInteger("n");
      String s = v.getString("s");
      List<String> toks = new ArrayList<>(Arrays.asList(s.split(",")));
      toks.remove("");
      Set<String> got = new HashSet<>(toks);
      Set<String> want = model.get(i);
      sumN += n; sumModel += want.size();
      if (n != want.size() || toks.size() != want.size() || !got.equals(want)) {
        bad++;
        if (bad <= 10) {
          Set<String> missing = new TreeSet<>(); for (String x : want) if (!got.contains(x)) missing.add(x.replace("x", "") + "(" + info.get(x.replace("x", "")) + ")");
          Set<String> extra = new TreeSet<>(); for (String x : got) if (!want.contains(x)) extra.add(x.replace("x", ""));
          System.out.println("MISMATCH id=" + i + " rid=" + rids[i] + " n=" + n + " tokens=" + toks.size() + " distinct=" + got.size() + " model=" + want.size()
              + " missing=" + (missing.size() > 5 ? missing.size() + "" : missing) + " extra=" + (extra.size() > 5 ? extra.size() + "" : extra));
        }
      }
    }
    // cross-check the SQL path and the index
    long sqlSum;
    try (ResultSet rs = db.query("sql", "SELECT sum(n) AS s, count(*) AS c FROM D")) { Result r = rs.next(); sqlSum = ((Number) r.getProperty("s")).longValue(); System.out.println("sql count=" + r.getProperty("c")); }
    int idxBad = 0;
    for (int i = 0; i < N; i++) {
      try (ResultSet rs = db.query("sql", "SELECT @rid AS r FROM D WHERE id = ?", i)) {
        int c = 0; RID rr = null;
        while (rs.hasNext()) { rr = rs.next().getProperty("r"); c++; }
        if (c != 1 || !rr.equals(rids[i])) idxBad++;
      }
    }
    System.out.println("RESULT records-bad=" + bad + " sumN=" + sumN + " sqlSum=" + sqlSum + " model=" + sumModel + " index-bad=" + idxBad
        + (bad == 0 && sumN == sumModel && sqlSum == sumModel && idxBad == 0 ? " OK" : " FAIL"));
    db.close();
    // reopen and recheck
    Database db2 = f.open();
    int bad2 = 0;
    for (int i = 0; i < N; i++) {
      Vertex v = db2.lookupByRID(rids[i], true).asVertex();
      List<String> toks = new ArrayList<>(Arrays.asList(v.getString("s").split(",")));
      toks.remove("");
      if (v.getInteger("n") != model.get(i).size() || !new HashSet<>(toks).equals(model.get(i)) || toks.size() != model.get(i).size()) bad2++;
    }
    System.out.println("RESULT after reopen records-bad=" + bad2 + (bad2 == 0 ? " OK" : " FAIL"));
    db2.close();
  }
}
