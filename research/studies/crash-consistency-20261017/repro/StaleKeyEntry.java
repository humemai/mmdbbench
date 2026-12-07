// REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.database.Record;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * StaleKeyEntry DIR SECONDS [UNIQUE_U=1]: ONE thread inserts, updates the indexed value of, and deletes documents of a type with a NOTUNIQUE index on k, while the engine compacts the index in the background
 * (indexCompactionMinPagesSchedule=2, index page size 16384 so that compaction runs often). After SECONDS it closes the database cleanly (no crash involved), reopens it and compares the index with the records:
 * every (key, rid) entry of the index must belong to a record whose k is that key, and the entry count must equal the record count.
 * Prints one RESULT line: entries, records, stale entries (the record exists but its k differs), and what lookupByKey / SQL return for the key of the first stale entry.
 */
public class StaleKeyEntry {
  public static void main(final String[] a) throws Exception {
    final int secs = Integer.parseInt(a[1]); final boolean withU = a.length < 3 || a[2].equals("1");
    GlobalConfiguration.INDEX_COMPACTION_MIN_PAGES_SCHEDULE.setValue(2);
    GlobalConfiguration.INDEX_DEFAULT_PAGE_SIZE.setValue(16384);
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", unique index on u: " + withU);
    final DatabaseFactory f = new DatabaseFactory(a[0] + "/db");
    Database db = f.create();
    final var t = db.getSchema().createDocumentType("T");
    t.createProperty("id", com.arcadedb.schema.Type.LONG); t.createProperty("k", com.arcadedb.schema.Type.INTEGER); t.createProperty("u", com.arcadedb.schema.Type.STRING);
    db.command("sql", "CREATE INDEX ON T (id) UNIQUE");
    if (withU) db.command("sql", "CREATE INDEX ON T (u) UNIQUE");
    db.command("sql", "CREATE INDEX ON T (k) NOTUNIQUE");
    final Random r = new Random(42); final ArrayList<Long> ids = new ArrayList<>(); long next = 0, uc = 0;
    final long end = System.nanoTime() + secs * 1_000_000_000L; long txs = 0;
    while (System.nanoTime() < end) {
      db.begin(); final Set<Long> touched = new HashSet<>(); final int n = 2 + r.nextInt(7);
      final List<Long> added = new ArrayList<>(), removed = new ArrayList<>();
      for (int i = 0; i < n; i++) {
        final double x = r.nextDouble();
        if (x < 0.35 || ids.size() < 5) { final long id = next++; db.command("sql", "INSERT INTO T SET id = ?, k = ?, u = ?", id, r.nextInt(50), "u" + (uc++)); added.add(id); }
        else { final long id = ids.get(r.nextInt(ids.size())); if (!touched.add(id)) continue;
          if (x < 0.80) db.command("sql", "UPDATE T SET k = ?, u = ? WHERE id = ?", r.nextInt(50), "u" + (uc++), id);
          else { db.command("sql", "DELETE FROM T WHERE id = ?", id); removed.add(id); } }
      }
      db.commit(); txs++; ids.addAll(added); ids.removeAll(removed);
    }
    db.close();
    db = f.open();
    final Map<Long, Integer> kOf = new HashMap<>();
    final Iterator<Record> it = db.iterateType("T", true); while (it.hasNext()) { final Document d = it.next().asDocument(); kOf.put(d.getIdentity().getPosition(), ((Number) d.get("k")).intValue()); }
    final TypeIndex idx = (TypeIndex) db.getSchema().getIndexByName("T[k]");
    long entries = 0, stale = 0, missing = 0; int firstKey = -1; String firstRid = null;
    for (final IndexCursor c = idx.iterator(true); c.hasNext(); ) {
      final Identifiable id = c.next(); final Object[] ks = c.getKeys(); entries++;
      final Integer actual = kOf.get(id.getIdentity().getPosition());
      if (actual == null) missing++; else if (actual.intValue() != ((Number) ks[0]).intValue()) { if (stale++ == 0) { firstKey = ((Number) ks[0]).intValue(); firstRid = id.getIdentity().toString(); } }
    }
    String api = "";
    if (stale > 0) {
      int viaLookup = 0, viaScan = 0; final IndexCursor lc = db.lookupByKey("T", "k", firstKey); while (lc.hasNext()) { lc.next(); viaLookup++; }
      for (final int k : kOf.values()) if (k == firstKey) viaScan++;
      long sql; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE k = ?", firstKey)) { sql = ((Number) rs.next().getProperty("c")).longValue(); }
      api = "; for k=" + firstKey + ": records " + viaScan + ", db.lookupByKey returns " + viaLookup + ", SELECT count(*) WHERE k = ? returns " + sql + ", first stale entry rid " + firstRid;
    }
    // user-visible queries that can use the index in order / range mode: they must agree with the records
    long rangeCount = -1, orderCount = -1, minMax = -1; String plan = "";
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE k >= 0")) { rangeCount = ((Number) rs.next().getProperty("c")).longValue(); }
    try (ResultSet rs = db.query("sql", "SELECT k FROM T ORDER BY k")) { orderCount = 0; while (rs.hasNext()) { rs.next(); orderCount++; } }
    try (ResultSet rs = db.query("sql", "EXPLAIN SELECT k FROM T ORDER BY k")) { plan = rs.next().toJSON().toString().contains("INDEX") ? "order by uses the index" : "order by does not use the index"; }
    final boolean sqlBad = rangeCount != kOf.size() || orderCount != kOf.size();
    api += "; SQL: records " + kOf.size() + ", count(*) WHERE k >= 0 returns " + rangeCount + ", SELECT k ORDER BY k returns " + orderCount + " rows (" + plan + ")" + (sqlBad ? " SQL-WRONG" : "");
    System.out.println("RESULT txs " + txs + ", records " + kOf.size() + ", index T[k] entries (iterated) " + entries + ", countEntries() " + idx.countEntries() + ", stale entries " + stale + ", entries without record " + missing + (stale + missing > 0 || entries != kOf.size() ? "  BAD" : "  ok") + api);
    db.close();
    System.exit(0);
  }
}
