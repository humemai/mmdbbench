// REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.database.Record;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * StaleKeyEntryMin2 DIR SECONDS TXSIZE PAGE [DELETES=1 [N0=5000 [MINPAGES=2]]]: one thread, no crash, ONE index only: T(k) NOTUNIQUE. N0 documents are loaded, then for SECONDS seconds each transaction updates k of TXSIZE random documents
 * (and, if DELETES=1, deletes one document / inserts one in every other transaction), while the engine compacts the index in the background (indexCompactionMinPagesSchedule=2).
 * At the end: what the index returns (TypeIndex.iterator, SELECT k FROM T ORDER BY k, countEntries()) is compared with the records.
 */
public class StaleKeyEntryMin2 {
  public static void main(final String[] a) throws Exception {
    final int secs = Integer.parseInt(a[1]), txsize = Integer.parseInt(a[2]), page = Integer.parseInt(a[3]); final boolean dels = a.length < 5 || a[4].equals("1"); final int n0 = a.length < 6 ? 5000 : Integer.parseInt(a[5]);
    GlobalConfiguration.INDEX_COMPACTION_MIN_PAGES_SCHEDULE.setValue(a.length < 7 ? 2 : Integer.parseInt(a[6]));
    if (page > 0) GlobalConfiguration.INDEX_DEFAULT_PAGE_SIZE.setValue(page);
    final Database db = new DatabaseFactory(a[0] + "/db").create();
    db.getSchema().createDocumentType("T").createProperty("k", com.arcadedb.schema.Type.INTEGER);
    db.command("sql", "CREATE INDEX ON T (k) NOTUNIQUE");
    final Random r = new Random(1); final List<RID> rids = new ArrayList<>();
    db.transaction(() -> { for (int i = 0; i < n0; i++) rids.add(db.newDocument("T").set("k", r.nextInt(50)).save().getIdentity()); });
    final long end = System.nanoTime() + secs * 1_000_000_000L; long txs = 0;
    while (System.nanoTime() < end) {
      db.begin();
      final Set<RID> touched = new HashSet<>();
      for (int i = 0; i < txsize; i++) { final RID rid = rids.get(r.nextInt(rids.size())); if (touched.add(rid)) db.lookupByRID(rid, true).asDocument().modify().set("k", r.nextInt(50)).save(); }
      RID del = null, add = null;
      if (dels && txs % 2 == 0) { del = rids.get(r.nextInt(rids.size())); if (touched.contains(del)) del = null; else db.lookupByRID(del, true).delete(); }
      if (dels && txs % 2 == 1) add = db.newDocument("T").set("k", r.nextInt(50)).save().getIdentity();
      db.commit(); txs++;
      if (del != null) rids.remove(del); if (add != null) rids.add(db.lookupByRID(add, false).getIdentity());
    }
    Thread.sleep(3000);
    final String cfg = "secs " + secs + " txsize " + txsize + " page " + page + " deletes/inserts " + dels + ": txs " + txs;
    check(db, "before close", cfg);
    db.close();
    final Database db2 = new DatabaseFactory(a[0] + "/db").open();
    check(db2, "after reopen", cfg);
    db2.close(); System.exit(0);
  }

  static void check(final Database db, final String when, final String cfg) {
    final Map<Long, Integer> kOf = new HashMap<>(); final Iterator<Record> it = db.iterateType("T", true); while (it.hasNext()) { final Document d = it.next().asDocument(); kOf.put(d.getIdentity().getPosition(), ((Number) d.get("k")).intValue()); }
    final TypeIndex idx = (TypeIndex) db.getSchema().getIndexByName("T[k]");
    long entries = 0, stale = 0, dup = 0, missing = 0; final Set<String> seen = new HashSet<>();
    for (final IndexCursor c = idx.iterator(true); c.hasNext(); ) { final Identifiable id = c.next(); final Object[] ks = c.getKeys(); entries++; final Integer k = kOf.get(id.getIdentity().getPosition()); if (k == null) missing++; else if (k.intValue() != ((Number) ks[0]).intValue()) stale++; else if (!seen.add(id.getIdentity() + ":" + k)) dup++; }
    long ord = 0; try (ResultSet rs = db.query("sql", "SELECT k FROM T ORDER BY k")) { while (rs.hasNext()) { rs.next(); ord++; } }
    long eq = 0, eqWrong = 0, got = 0; // point lookups for every key value: SQL WHERE k = ? and TypeIndex.get
    for (int k = 0; k < 50; k++) {
      try (ResultSet rs = db.query("sql", "SELECT k FROM T WHERE k = ?", k)) { while (rs.hasNext()) { eq++; if (((Number) rs.next().getProperty("k")).intValue() != k) eqWrong++; } }
      for (final IndexCursor c = idx.get(new Object[] { k }); c.hasNext(); ) { c.next(); got++; }
    }
    final boolean bad = entries != kOf.size() || ord != kOf.size() || idx.countEntries() != kOf.size();
    System.out.println("RESULT " + when + ", " + cfg + ", records " + kOf.size() + ", index iterated " + entries + " (stale key " + stale + ", duplicate " + dup + ", no record " + missing + "), countEntries() " + idx.countEntries() + ", SELECT k ORDER BY k rows " + ord + ", WHERE k = ? rows " + eq + " (wrong k " + eqWrong + "), TypeIndex.get rows " + got + (bad ? "  BAD" : "  ok"));
  }
}
