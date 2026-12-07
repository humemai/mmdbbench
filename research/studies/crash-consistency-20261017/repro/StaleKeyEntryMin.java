// REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.database.Record;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * StaleKeyEntryMin DIR N ROUNDS PAGE COMPACT(auto|explicit|none): one thread, no crash. Type T(id, k) with a NOTUNIQUE index on k.
 * Round 0: insert N documents. Each following round: update k of N/4 random documents in one transaction, delete N/20 documents in another.
 * COMPACT=auto: indexCompactionMinPagesSchedule=2 (the engine compacts in the background); explicit: automatic compaction off, TypeIndex.compact() after each round; none: no compaction.
 * At the end: compares what the index returns with the records, via TypeIndex.iterator, SELECT k FROM T ORDER BY k (index order) and countEntries().
 */
public class StaleKeyEntryMin {
  public static void main(final String[] a) throws Exception {
    final int n = Integer.parseInt(a[1]), rounds = Integer.parseInt(a[2]), page = Integer.parseInt(a[3]); final String mode = a[4];
    GlobalConfiguration.INDEX_COMPACTION_MIN_PAGES_SCHEDULE.setValue(mode.equals("auto") ? 2 : 0);
    if (page > 0) GlobalConfiguration.INDEX_DEFAULT_PAGE_SIZE.setValue(page);
    final Database db = new DatabaseFactory(a[0] + "/db").create();
    final var t = db.getSchema().createDocumentType("T"); t.createProperty("id", com.arcadedb.schema.Type.LONG); t.createProperty("k", com.arcadedb.schema.Type.INTEGER);
    db.command("sql", "CREATE INDEX ON T (id) UNIQUE"); db.command("sql", "CREATE INDEX ON T (k) NOTUNIQUE");
    final Random r = new Random(1); final List<Long> ids = new ArrayList<>();
    db.transaction(() -> { for (long i = 0; i < n; i++) { db.command("sql", "INSERT INTO T SET id = ?, k = ?", i, r.nextInt(50)); ids.add(i); } });
    final TypeIndex idx = (TypeIndex) db.getSchema().getIndexByName("T[k]");
    for (int round = 0; round < rounds; round++) {
      db.transaction(() -> { for (int i = 0; i < n / 4; i++) db.command("sql", "UPDATE T SET k = ? WHERE id = ?", r.nextInt(50), ids.get(r.nextInt(ids.size()))); });
      db.transaction(() -> { for (int i = 0; i < n / 20 && !ids.isEmpty(); i++) db.command("sql", "DELETE FROM T WHERE id = ?", ids.remove(r.nextInt(ids.size()))); });
      if (mode.equals("explicit")) idx.compact();
      Thread.sleep(mode.equals("auto") ? 200 : 0);
    }
    if (mode.equals("auto")) Thread.sleep(3000);
    final Map<Long, Integer> kOf = new HashMap<>(); final Iterator<Record> it = db.iterateType("T", true); while (it.hasNext()) { final Document d = it.next().asDocument(); kOf.put(d.getIdentity().getPosition(), ((Number) d.get("k")).intValue()); }
    long entries = 0, stale = 0, missing = 0;
    for (final IndexCursor c = idx.iterator(true); c.hasNext(); ) { final Identifiable id = c.next(); final Object[] ks = c.getKeys(); entries++; final Integer k = kOf.get(id.getIdentity().getPosition()); if (k == null) missing++; else if (k.intValue() != ((Number) ks[0]).intValue()) stale++; }
    long ord = 0; try (ResultSet rs = db.query("sql", "SELECT k FROM T ORDER BY k")) { while (rs.hasNext()) { rs.next(); ord++; } }
    final boolean bad = entries != kOf.size() || ord != kOf.size() || idx.countEntries() != kOf.size();
    System.out.println("RESULT n " + n + " rounds " + rounds + " page " + page + " compact " + mode + ": records " + kOf.size() + ", index iterated " + entries + " (stale " + stale + ", no record " + missing + "), countEntries() " + idx.countEntries() + ", SELECT k ORDER BY k rows " + ord + (bad ? "  BAD" : "  ok"));
    db.close(); System.exit(0);
  }
}
