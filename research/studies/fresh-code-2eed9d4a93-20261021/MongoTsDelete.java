// REMOVE WHEN: see run.sh. MongoTsDelete: PR #10477 (MongoDB deleteMany over a TIMESERIES type is translated to SQL DELETE, or refused). Random filters over tags of every type, the timestamp
// and fields, with values of every BSON kind; the oracle is an exact MongoDB-style match in Java over the stored rows. Accepted deletes must remove exactly the matching rows; refused ones nothing.
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.server.ArcadeDBServer;
import com.mongodb.*;
import com.mongodb.client.*;
import org.bson.Document;
import java.math.BigDecimal;
import java.net.ServerSocket;
import java.util.*;
import java.util.function.Predicate;

public class MongoTsDelete {
  static int free() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }
  static final long BASE = 1_792_396_800_000L;
  record R(long ts, String s, long l, int i, short sh, byte by, float f, double d, boolean b, double v) {}
  static List<R> rows = new ArrayList<>();
  static BigDecimal bd(Object o) { if (o instanceof Float f) return new BigDecimal((double) f); return new BigDecimal(((Number) o).doubleValue() == ((Number) o).longValue() && !(o instanceof Double) ? String.valueOf(((Number) o).longValue()) : (o instanceof Double d ? new BigDecimal(d).toString() : String.valueOf(o))); }
  static boolean isNum(Object o) { return o instanceof Number; }
  // value comparison like MongoDB: numbers by exact value, strings, booleans; other kinds never equal/ordered with the stored value
  static Integer cmp(Object stored, Object f) {
    if (isNum(stored) && isNum(f)) { if (f instanceof Double d && (d.isNaN() || d.isInfinite())) return null; return bd(stored).compareTo(bd(f)); }
    if (stored instanceof String a && f instanceof String b) return a.compareTo(b);
    if (stored instanceof Boolean a && f instanceof Boolean b) return a.compareTo(b);
    return Integer.MIN_VALUE; // different bracket: no match
  }
  static Object get(R r, String k) { return switch (k) { case "ts" -> r.ts; case "s" -> r.s; case "l" -> r.l; case "i" -> r.i; case "sh" -> r.sh; case "by" -> r.by; case "f" -> r.f; case "d" -> r.d; case "b" -> r.b; case "v" -> r.v; default -> null; }; }
  static boolean ok(Object stored, String op, Object f) {
    if (f instanceof Date dt) f = dt.getTime();  // timestamp column only
    Integer c = cmp(stored, f);
    if (c == null) throw new IllegalStateException("unknown");
    if (c == Integer.MIN_VALUE) return op.equals("$ne");
    return switch (op) { case "$eq" -> c == 0; case "$ne" -> c != 0; case "$gt" -> c > 0; case "$gte" -> c >= 0; case "$lt" -> c < 0; case "$lte" -> c <= 0; default -> throw new IllegalStateException(op); };
  }
  static String q(Database db, String sql) { try (ResultSet rs = db.query("sql", sql)) { List<String> o = new ArrayList<>(); while (rs.hasNext()) { Result r = rs.next(); Object t = r.getProperty("ts"); o.add(String.valueOf(t instanceof Number nn ? nn.longValue() : t instanceof java.time.LocalDateTime ld ? ld.toInstant(java.time.ZoneOffset.UTC).toEpochMilli() : t instanceof Date dd ? dd.getTime() : ((java.time.temporal.TemporalAccessor) t).getLong(java.time.temporal.ChronoField.INSTANT_SECONDS) * 1000)); } Collections.sort(o); return String.join(",", o); } }
  static void reset(Database db) {
    db.command("sql", "TRUNCATE TYPE Ev").close();
    db.transaction(() -> { for (R r : rows) db.command("sql", "INSERT INTO Ev SET ts = " + r.ts + ", s = '" + r.s + "', l = " + r.l + ", i = " + r.i + ", sh = " + r.sh + ", `by` = " + r.by + ", f = " + r.f + ", d = " + r.d + ", b = " + r.b + ", v = " + r.v).close(); });
  }
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    long seed0 = Long.parseLong(a[1]), n = Long.parseLong(a[2]);
    String[] S = {"a", "b", "c"};
    for (int k = 0; k < 24; k++) rows.add(new R(BASE + k * 1000L, S[k % 3], k % 4 == 0 ? 2147483648L : k % 4, k % 5, (short) (k % 3), (byte) (k % 2), (k % 3) * 0.5f, k % 2 == 0 ? 1.5 : 2.25, k % 2 == 0, k * 0.1));
    ContextConfiguration config = new ContextConfiguration(); config.setValue("arcadedb.server.rootPath", a[0] + "/srv"); config.setValue("arcadedb.server.rootPassword", "huntplug-pw-1234"); config.setValue("arcadedb.server.httpIncomingPort", free());
    config.setValue("arcadedb.server.plugins", "MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin"); int mport = free(); config.setValue("arcadedb.mongo.port", mport); config.setValue("arcadedb.mongo.host", "127.0.0.1");
    ArcadeDBServer server = new ArcadeDBServer(config); server.start(); Database db = server.getOrCreateDatabase("tsdb");
    db.command("sql", "CREATE TIMESERIES TYPE Ev TIMESTAMP ts PRECISION MILLISECOND TAGS (s STRING, l LONG, i INTEGER, sh SHORT, `by` BYTE, f FLOAT, d DOUBLE, b BOOLEAN) FIELDS (v DOUBLE)").close();
    Object[] vals = {0, 1, 2, 3, 4, 1L, 2L, 2147483648L, 4294967296L, 9007199254740993L, 1.0, 2.0, 1.5, 0.5, 2.25, 2.1, 0.1, 9007199254740992.0, 1e300, -1, -0.0, 0.0, Double.NaN, Double.POSITIVE_INFINITY, "a", "b", "", "A", true, false, null, new Date(BASE + 3000), new Date(BASE + 3500), new Document("x", 1), List.of(1, 2), 128, 32768, 255, 16777217L, 16777216L};
    String[] cols = {"ts", "s", "l", "i", "sh", "by", "f", "d", "b", "v"}; String[] ops = {"$eq", "$ne", "$gt", "$gte", "$lt", "$lte"};
    int accepted = 0, refused = 0, bad = 0, unknown = 0;
    try (MongoClient mc = MongoClients.create(MongoClientSettings.builder().applyConnectionString(new ConnectionString("mongodb://127.0.0.1:" + mport + "/?serverSelectionTimeoutMS=5000")).credential(MongoCredential.createPlainCredential("root", "tsdb", "huntplug-pw-1234".toCharArray())).build())) {
      MongoCollection<Document> C = mc.getDatabase("tsdb").getCollection("Ev");
      for (long seed = seed0; seed < seed0 + n; seed++) {
        Random rnd = new Random(seed); int k = 1 + rnd.nextInt(3); Document filter = new Document(); List<Document> andList = new ArrayList<>(); boolean explicitAnd = rnd.nextInt(4) == 0; List<Predicate<R>> preds = new ArrayList<>(); boolean oracleUnknown = false; boolean mergeTried = false;
        StringBuilder desc = new StringBuilder();
        for (int j = 0; j < k; j++) {
          String col = cols[rnd.nextInt(10)]; if (rnd.nextInt(10) < 6 && !col.equals("ts") && !col.equals("v")) col = cols[1 + rnd.nextInt(8)];
          Object val = vals[rnd.nextInt(vals.length)]; String op = ops[rnd.nextInt(6)]; boolean plain = rnd.nextInt(3) == 0;
          if (col.equals("ts") && rnd.nextBoolean() && !(val instanceof Date)) val = BASE + rnd.nextInt(30) * 1000L + (rnd.nextInt(4) == 0 ? 500 : 0);
          if (val == null || val instanceof Document || val instanceof List) { oracleUnknown = true; }
          if (!explicitAnd && filter.containsKey(col)) continue; // one condition per key: a repeated key would overwrite the earlier one and the oracle would test conditions the filter lacks
          Document cond = new Document(); final String fcol = col, fop = plain ? "$eq" : op; final Object fval = val;
          if (plain) cond.append(col, val); else cond.append(col, new Document(op, val));
          if (explicitAnd) andList.add(cond); else { for (var e : cond.entrySet()) { if (filter.containsKey(e.getKey()) && filter.get(e.getKey()) instanceof Document d0 && e.getValue() instanceof Document d1) { d0.putAll(d1); } else filter.put(e.getKey(), e.getValue()); } }
          desc.append(plain ? col + "=" + val : col + " " + op + " " + val).append(" ; ");
          preds.add(r -> { Object stored = get(r, fcol); Object fv = fval; if (fv == null || fv instanceof Document || fv instanceof List) throw new IllegalStateException("unknown"); return ok(stored, fop, fv); });
        }
        if (explicitAnd) filter = new Document("$and", andList);
        reset(db);
        String before = q(db, "SELECT ts FROM Ev");
        long expected = -1; Set<Long> exp = new HashSet<>(); boolean unk = oracleUnknown;
        if (!unk) try { for (R r : rows) { boolean m = true; for (Predicate<R> p : preds) m &= p.test(r); if (m) exp.add(r.ts); } expected = exp.size(); } catch (IllegalStateException e) { unk = true; }
        String res; long got = -1; boolean refusedIt = false;
        try { got = C.deleteMany(filter).getDeletedCount(); } catch (Throwable e) { refusedIt = true; }
        String after = q(db, "SELECT ts FROM Ev");
        if (refusedIt) { refused++; if (!after.equals(before)) { bad++; System.out.println("BAD refused-but-changed seed=" + seed + " " + desc + " filter=" + filter.toJson()); } }
        else {
          accepted++;
          Set<String> left = new TreeSet<>(Arrays.asList(before.split(","))); Set<String> now = new TreeSet<>(after.isEmpty() ? List.of() : Arrays.asList(after.split(","))); Set<String> removed = new TreeSet<>(left); removed.removeAll(now);
          if (unk) { unknown++; System.out.println("NOTE oracle-unknown accepted seed=" + seed + " " + desc + " filter=" + filter.toJson() + " deleted=" + got + " removed=" + removed.size()); }
          else {
            Set<String> expS = new TreeSet<>(); for (long t : exp) expS.add(String.valueOf(t));
            if (!removed.equals(expS) || got != expected) { bad++; System.out.println("BAD seed=" + seed + " " + desc + " filter=" + filter.toJson() + " returned=" + got + " removed=" + removed.size() + " expected=" + expected + " extraRemoved=" + diff(removed, expS) + " missed=" + diff(expS, removed)); }
          }
        }
      }
    }
    System.out.println("RESULT TOTAL accepted=" + accepted + " refused=" + refused + " bad=" + bad + " oracle-unknown-accepted=" + unknown);
    server.stop(); System.exit(0);
  }
  static int diff(Set<String> a, Set<String> b) { Set<String> x = new TreeSet<>(a); x.removeAll(b); return x.size(); }
}
