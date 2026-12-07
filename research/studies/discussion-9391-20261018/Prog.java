import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.schema.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.security.MessageDigest;

public class Prog {
  static final String Q1 = "MATCH (a1:asset_info_master {asset_type: 'TABLE', asset_role_group: 'system_admin', created_user: 'harinath'}) WITH COLLECT(a1) AS r1 OPTIONAL MATCH (:role_master {role_group_id: 'system_admin'})-[:lineage_edge]->(a2:asset_info_master {asset_type: 'TABLE'}) WITH r1, COLLECT(DISTINCT a2) AS r2 OPTIONAL MATCH (:role_group_master {_key: 'system_admin'})-[:lineage_edge]->(a3:asset_info_master {asset_type: 'TABLE'}) WITH r1, r2, COLLECT(DISTINCT a3) AS r3 OPTIONAL MATCH (p:public_asset {asset_type: 'TABLE'}) OPTIONAL MATCH (a4:asset_info_master {_key: p._key}) WITH r1, r2, r3, COLLECT(DISTINCT a4) AS r4 WITH r1 + r2 + r3 + r4 AS combined UNWIND combined AS n WITH DISTINCT n WHERE n.asset_type = 'TABLE' OPTIONAL MATCH (n)<-[:lineage_edge]-(v:asset_info_master) WHERE v.data.vendor IS NOT NULL WITH n, COLLECT(DISTINCT v.data.vendor)[0] AS vendor WITH n { .*, isOwner: n.created_user = 'harinath', access: 'DELETE', vendor: vendor } AS asset WHERE  asset.asset_type IN [\"TABLE\"] ORDER BY   asset.project_order ASC , asset.catalogue_order ASC  RETURN properties(asset) AS result";
  static final String U1 = "UPDATE DSP_GRAPH_123 SET data = [{'result': {'asset_project': 'master', 'asset_used_for': null, 'data': {'linkedColumns': null, 'columnOrders': ['product_id', 'region', 'country', 'itemtype', 'saleschannel'], 'asset_sub_type': 'LIMATABLE', 'tableName': 'performance_test_lkpsrc', 'additionalColumnInfo': {'country': {'displayName': 'country', 'description': '', 'validations': {'functionalColumnConfig': null, 'allowNull': true}}, 'unitsold': {'displayName': 'unitsold', 'description': '', 'validations': {'functionalColumnConfig': null, 'allowNull': true}}}}, 'asset_id': 'a1cf1702', '_key': 'system_admin:TABLE@performance_test_lkpsrc', 'asset_type': 'TABLE', 'catalogue_order': 1, 'project_order': 1}}], success = true WHERE _key = 'KEY_DSP_GRAPH_123'";
  static final String Q1_IDXFRIENDLY = null;

  public static void main(String[] a) throws Exception {
    String dir = a[0], mode = a[1], variant = a[2];
    String path = dir + "/db-" + variant;
    if (mode.equals("gen")) { gen(path, variant.equals("idx")); return; }
    int dur = a.length > 3 ? Integer.parseInt(a[3]) : 5;
    try (Database db = new DatabaseFactory(path).open()) {
      System.out.println("JAVA " + System.getProperty("java.version") + " variant=" + variant + " mode=" + mode);
      if (mode.equals("check")) check(db);
      else if (mode.equals("single")) single(db, dur);
      else if (mode.equals("scale")) scale(db, dur);
      else if (mode.equals("control")) control(db, dur);
      else if (mode.equals("loop")) loop(db, Integer.parseInt(a[4]), dur);
    }
  }

  static void gen(String path, boolean idx) {
    new DatabaseFactory(path).create().close();
    try (Database db = new DatabaseFactory(path).open()) {
      Random rnd = new Random(42);
      db.transaction(() -> {
        Schema s = db.getSchema();
        for (String t : new String[]{"asset_info_master", "role_master", "role_group_master", "public_asset", "DSP_GRAPH_123"}) s.createVertexType(t);
        s.createEdgeType("lineage_edge");
        for (String t : new String[]{"asset_info_master", "role_master", "role_group_master", "public_asset", "DSP_GRAPH_123"}) s.getType(t).createProperty("_key", Type.STRING);
        s.getType("asset_info_master").createProperty("asset_type", Type.STRING);
        s.getType("asset_info_master").createProperty("asset_role_group", Type.STRING);
        s.getType("asset_info_master").createProperty("created_user", Type.STRING);
        s.getType("public_asset").createProperty("asset_type", Type.STRING);
        s.getType("role_master").createProperty("role_group_id", Type.STRING);
        if (idx) {
          s.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "asset_info_master", "_key");
          s.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "asset_info_master", "asset_type", "asset_role_group", "created_user");
          s.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "public_asset", "asset_type");
          s.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "role_master", "role_group_id");
          s.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "role_master", "_key");
          s.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "role_group_master", "_key");
          s.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "DSP_GRAPH_123", "_key");
        }
      });
      String[] groups = new String[30];
      groups[0] = "system_admin";
      for (int i = 1; i < 30; i++) groups[i] = "group_" + i;
      String[] users = new String[20];
      users[0] = "harinath";
      for (int i = 1; i < 20; i++) users[i] = "user_" + i;
      int N = 10000;
      MutableVertex[] assets = new MutableVertex[N];
      db.transaction(() -> {
        for (int i = 0; i < N; i++) {
          MutableVertex v = db.newVertex("asset_info_master");
          v.set("_key", "g:TABLE@t" + i);
          v.set("asset_type", rnd.nextInt(10) < 9 ? "TABLE" : "VIEW");
          // 15% in system_admin, rest spread
          v.set("asset_role_group", rnd.nextInt(100) < 15 ? "system_admin" : groups[1 + rnd.nextInt(29)]);
          v.set("created_user", rnd.nextInt(100) < 25 ? "harinath" : users[1 + rnd.nextInt(19)]);
          v.set("asset_name", "t" + i);
          v.set("project_order", rnd.nextInt(5));
          v.set("catalogue_order", rnd.nextInt(50));
          Map<String, Object> data = new LinkedHashMap<>();
          if (rnd.nextInt(100) < 40) data.put("vendor", "vendor_" + rnd.nextInt(8));
          List<String> cols = new ArrayList<>();
          Map<String, Object> info = new LinkedHashMap<>();
          for (int c = 0; c < 20; c++) { cols.add("col" + c); Map<String, Object> m = new LinkedHashMap<>(); m.put("displayName", "col" + c); m.put("allowNull", true); info.put("col" + c, m); }
          data.put("columnOrders", cols); data.put("additionalColumnInfo", info);
          v.set("data", data);
          v.save();
          assets[i] = v;
        }
      });
      MutableVertex[] roles = new MutableVertex[40];
      MutableVertex[] rgs = new MutableVertex[30];
      db.transaction(() -> {
        for (int i = 0; i < 40; i++) { roles[i] = db.newVertex("role_master"); roles[i].set("_key", "role_" + i); roles[i].set("role_group_id", i < 3 ? "system_admin" : groups[1 + (i % 29)]); roles[i].save(); }
        for (int i = 0; i < 30; i++) { rgs[i] = db.newVertex("role_group_master"); rgs[i].set("_key", groups[i]); rgs[i].save(); }
        for (int i = 0; i < 1000; i++) { MutableVertex p = db.newVertex("public_asset"); p.set("_key", "g:TABLE@t" + (i * 7 % N)); p.set("asset_type", "TABLE"); p.save(); }
        for (int i = 0; i < 300; i++) { MutableVertex d = db.newVertex("DSP_GRAPH_123"); d.set("_key", "KEY_DSP_GRAPH_" + i); d.set("data", new ArrayList<>()); d.set("success", false); d.save(); }
      });
      int[] edges = new int[1];
      db.transaction(() -> {
        // system_admin roles -> ~1500 assets each, system_admin group -> 2000; others spread ~ total 30k
        for (int r = 0; r < 40; r++) { int k = r < 3 ? 1500 : 150; for (int j = 0; j < k; j++) { roles[r].newEdge("lineage_edge", assets[rnd.nextInt(N)]).save(); edges[0]++; } }
        for (int g = 0; g < 30; g++) { int k = g == 0 ? 2000 : 100; for (int j = 0; j < k; j++) { rgs[g].newEdge("lineage_edge", assets[rnd.nextInt(N)]).save(); edges[0]++; } }
        for (int j = 0; j < 12000; j++) { assets[rnd.nextInt(N)].newEdge("lineage_edge", assets[rnd.nextInt(N)]).save(); edges[0]++; }
      });
      System.out.println("generated variant idx=" + idx + " edges=" + edges[0]);
    }
  }

  static Object canon(Object o) {
    if (o instanceof Map) { TreeMap<String, Object> t = new TreeMap<>(); for (Map.Entry<?, ?> e : ((Map<?, ?>) o).entrySet()) t.put(String.valueOf(e.getKey()), canon(e.getValue())); return t; }
    if (o instanceof Collection) { List<Object> l = new ArrayList<>(); for (Object x : (Collection<?>) o) l.add(canon(x)); return l; }
    return o;
  }

  static String runQ1(Database db, boolean hash) throws Exception {
    List<String> rows = new ArrayList<>();
    int n = 0;
    try (ResultSet rs = db.query("opencypher", Q1)) {
      while (rs.hasNext()) { Result r = rs.next(); n++; if (hash) rows.add(String.valueOf(canon(r.getProperty("result")))); }
    }
    if (!hash) return "" + n;
    Collections.sort(rows);
    MessageDigest md = MessageDigest.getInstance("SHA-256");
    for (String s : rows) md.update(s.getBytes());
    byte[] d = md.digest(); StringBuilder sb = new StringBuilder();
    for (int i = 0; i < 6; i++) sb.append(String.format("%02x", d[i]));
    return "rows=" + n + " hash=" + sb;
  }

  static void check(Database db) throws Exception {
    System.out.println("RESULT " + runQ1(db, true));
    for (String pre : new String[]{"EXPLAIN ", "PROFILE "}) {
      try (ResultSet rs = db.query("opencypher", pre + Q1)) {
        while (rs.hasNext()) rs.next();
        Optional<ExecutionPlan> p = rs.getExecutionPlan();
        System.out.println("=== " + pre + "PLAN");
        System.out.println(p.map(x -> x.prettyPrint(0, 2)).orElse("(none)"));
      } catch (Throwable t) { System.out.println(pre + " failed: " + t); }
    }
    long t0 = System.nanoTime();
    db.begin();
    try (ResultSet rs = db.command("sql", U1)) { while (rs.hasNext()) System.out.println("UPDATE " + rs.next().toJSON()); }
    db.commit();
    System.out.println("update ms " + (System.nanoTime() - t0) / 1e6);
  }

  static double median(double[] x) { double[] y = x.clone(); Arrays.sort(y); return y[y.length / 2]; }

  static void single(Database db, int n) throws Exception {
    for (int i = 0; i < 15; i++) runQ1(db, false);
    int rounds = 5; double[] p50 = new double[rounds];
    for (int r = 0; r < rounds; r++) {
      double[] t = new double[n];
      for (int i = 0; i < n; i++) { long t0 = System.nanoTime(); runQ1(db, false); t[i] = (System.nanoTime() - t0) / 1e6; }
      p50[r] = median(t);
    }
    double[] s = p50.clone(); Arrays.sort(s);
    System.out.printf("SINGLE Q1 p50_ms median-of-5-rounds=%.2f min=%.2f max=%.2f (n/round=%d)%n", median(p50), s[0], s[rounds - 1], n);
    for (int i = 0; i < 20; i++) upd(db, i);
    double[] u = new double[200];
    for (int i = 0; i < 200; i++) { long t0 = System.nanoTime(); upd(db, i); u[i] = (System.nanoTime() - t0) / 1e6; }
    double[] us = u.clone(); Arrays.sort(us);
    System.out.printf("SINGLE U1 p50_ms=%.3f p95=%.3f%n", us[100], us[190]);
  }
  static void upd(Database db, int i) {
    db.transaction(() -> { try (ResultSet rs = db.command("sql", U1.replace("KEY_DSP_GRAPH_123", "KEY_DSP_GRAPH_" + (i % 300)))) { while (rs.hasNext()) rs.next(); } });
  }

  static double qps(Database db, int threads, int dur) throws Exception {
    AtomicLong cnt = new AtomicLong(); AtomicBoolean stop = new AtomicBoolean(); AtomicBoolean count = new AtomicBoolean();
    Thread[] ts = new Thread[threads]; CountDownLatch go = new CountDownLatch(1);
    for (int i = 0; i < threads; i++) { ts[i] = new Thread(() -> { try { go.await(); while (!stop.get()) { runQ1(db, false); if (count.get()) cnt.incrementAndGet(); } } catch (Exception e) { e.printStackTrace(); } }); ts[i].start(); }
    go.countDown(); Thread.sleep(1500); long t0 = System.nanoTime(); count.set(true); Thread.sleep(dur * 1000L); count.set(false); long c = cnt.get(); double el = (System.nanoTime() - t0) / 1e9; stop.set(true);
    for (Thread t : ts) t.join();
    return c / el;
  }

  static void scale(Database db, int dur) throws Exception {
    for (int i = 0; i < 15; i++) runQ1(db, false);
    double base = 0;
    for (int th : new int[]{1, 2, 4, 8}) {
      double[] q = new double[5];
      for (int r = 0; r < 5; r++) q[r] = qps(db, th, dur);
      double[] s = q.clone(); Arrays.sort(s); double m = median(q);
      if (th == 1) base = m;
      System.out.printf("SCALE threads=%d qps median=%.2f min=%.2f max=%.2f speedup_vs_1=%.2f%n", th, m, s[0], s[4], m / base);
    }
  }

  static final String H = "MATCH (a1:asset_info_master {asset_type: 'TABLE', asset_role_group: 'system_admin', created_user: 'harinath'}) WITH COLLECT(a1) AS r1 OPTIONAL MATCH (:role_master {role_group_id: 'system_admin'})-[:lineage_edge]->(a2:asset_info_master {asset_type: 'TABLE'}) WITH r1, COLLECT(DISTINCT a2) AS r2 OPTIONAL MATCH (:role_group_master {_key: 'system_admin'})-[:lineage_edge]->(a3:asset_info_master {asset_type: 'TABLE'}) WITH r1, r2, COLLECT(DISTINCT a3) AS r3 OPTIONAL MATCH (p:public_asset {asset_type: 'TABLE'}) OPTIONAL MATCH (a4:asset_info_master {_key: p._key}) WITH r1, r2, r3, COLLECT(DISTINCT a4) AS r4 WITH r1 + r2 + r3 + r4 AS combined UNWIND combined AS n WITH DISTINCT n RETURN n._key AS k";
  static final String UN = "MATCH (n:asset_info_master {asset_type: 'TABLE', asset_role_group: 'system_admin', created_user: 'harinath'}) RETURN n._key AS k UNION MATCH (:role_master {role_group_id: 'system_admin'})-[:lineage_edge]->(n:asset_info_master {asset_type: 'TABLE'}) RETURN n._key AS k UNION MATCH (:role_group_master {_key: 'system_admin'})-[:lineage_edge]->(n:asset_info_master {asset_type: 'TABLE'}) RETURN n._key AS k UNION MATCH (p:public_asset {asset_type: 'TABLE'}) MATCH (n:asset_info_master {_key: p._key}) RETURN n._key AS k";
  static String keysHash(Database db, String q) throws Exception {
    List<String> ks = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) { while (rs.hasNext()) ks.add(String.valueOf((Object) rs.next().getProperty("k"))); }
    Collections.sort(ks); MessageDigest md = MessageDigest.getInstance("SHA-256");
    for (String s : ks) md.update(s.getBytes());
    byte[] d = md.digest(); StringBuilder sb = new StringBuilder(); for (int i = 0; i < 6; i++) sb.append(String.format("%02x", d[i]));
    return "rows=" + ks.size() + " hash=" + sb;
  }
  static void control(Database db, int n) throws Exception {
    System.out.println("CONTROL head(collect-chain) " + keysHash(db, H));
    System.out.println("CONTROL union " + keysHash(db, UN));
    for (String[] qq : new String[][]{{"head", H}, {"union", UN}}) {
      for (int i = 0; i < 20; i++) keysHash(db, qq[1]);
      double[] p = new double[5];
      for (int r = 0; r < 5; r++) { double[] t = new double[n]; for (int i = 0; i < n; i++) { long t0 = System.nanoTime(); keysHash(db, qq[1]); t[i] = (System.nanoTime() - t0) / 1e6; } p[r] = median(t); }
      double[] s = p.clone(); Arrays.sort(s);
      System.out.printf("CONTROL %s p50_ms median-of-5-rounds=%.2f min=%.2f max=%.2f%n", qq[0], median(p), s[0], s[4]);
    }
  }

  static void loop(Database db, int threads, int dur) throws Exception {
    for (int i = 0; i < 15; i++) runQ1(db, false);
    System.out.println("LOOP_START " + java.time.Instant.now());
    double q = qps(db, threads, dur);
    System.out.printf("LOOP threads=%d qps=%.2f%n", threads, q);
  }
}
