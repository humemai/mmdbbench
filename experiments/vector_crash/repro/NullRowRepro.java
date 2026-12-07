// Java repro for the `null_rows` of the heavy concurrent cell of the vector crash kit (humemai/mmdbbench#107, README amendments A3 and A6).
// Engine API only (the release jars of env.sh), one thread, no timing, no sleep: the order of the steps is the order of the code, so the output is the same on every run of one engine and JDK.
//
// The question: how can a row of `SELECT id FROM (SELECT expand(vectorNeighbors(...)))` come back with no `id`? The kit counts such a row (Common.ids) and the rules fail the study on any.
// The hypothesis, from reading the engine's documentation of the vector search (the comment above `deferredRecordReads` in SQLFunctionVectorNeighbors): a row of the answer reads its record on the first property asked of it,
// so a delete that is committed between the search and that first read leaves a row with no properties. The kit's writers delete one of their older own rows every tenth insert while the readers search, which is that order.
//
// Cases (each prints one `CASE` line with the rows it got and how many carried no id):
//   baseline            search, read all rows                                                      expect 0 empty rows
//   delete_before       delete the nearest row (committed), then search                           expect 0 (the row is skipped as stale)
//   delete_between      search (first row fetched, so the search ran), delete the nearest row (committed), then read every row     the hypothesis: 1
//   delete_between_far  same, but the row deleted is not in the answer                            expect 0 (control for the delete itself)
//   harness_sql_baseline, harness_sql_delete_last_after_first_row   the exact statement of Common.ids (outer SELECT id, which reads the id when the row is fetched): fetch one row, delete the last row of the same search, fetch the rest   the kit's case: 1
// Usage: java ... NullRowRepro DIR   (DIR is created and deleted by the program)
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Random;
import java.util.stream.Stream;

public final class NullRowRepro {
  static final int DIM = 128;
  static final int N = 2000;
  static final String T = "Memory";
  static final String EXPAND = "SELECT expand(vectorNeighbors('" + T + "[embedding]', ?, 10, { efSearch: 100 }))";
  static final String HARNESS = "SELECT id FROM (SELECT expand(vectorNeighbors('" + T + "[embedding]', ?, 10, { efSearch: 100 })))";

  static float[] vec(final long id) {
    final Random r = new Random(id * 0x9E3779B97F4A7C15L + 0x1234567L);
    final float[] v = new float[DIM];
    double n = 0;
    for (int i = 0; i < DIM; i++) {
      v[i] = (float) r.nextGaussian();
      n += (double) v[i] * v[i];
    }
    final float s = (float) Math.sqrt(n);
    for (int i = 0; i < DIM; i++)
      v[i] /= s;
    return v;
  }

  static void exec(final Database db, final String sql, final Object... args) {
    try (ResultSet ignored = db.command("sql", sql, args)) {
      // the statements used here return one summary row
    }
  }

  static void deleteCommitted(final Database db, final long id) {
    db.begin();
    exec(db, "DELETE FROM " + T + " WHERE id = ?", id);
    db.commit();
  }

  /** Reads the rows of a result set that is already open; returns {rows, rows without an id}. */
  static int[] drain(final ResultSet rs, final List<String> shown, final Result first) {
    int rows = 0, empty = 0;
    Result r = first;
    while (r != null) {
      rows++;
      final Number id = r.getProperty("id");
      if (id == null)
        empty++;
      shown.add(id == null ? "null(" + r.getIdentity() + ")" : String.valueOf(id));
      r = rs.hasNext() ? rs.next() : null;
    }
    return new int[] { rows, empty };
  }

  static int[] searchThenDelete(final Database db, final String sql, final long queryId, final long deleteId, final List<String> shown) {
    try (ResultSet rs = db.query("sql", sql, new Object[] { vec(queryId) })) {
      final Result first = rs.hasNext() ? rs.next() : null;   // the search has run: its rows are made
      if (deleteId >= 0)
        deleteCommitted(db, deleteId);                         // committed, same thread, before any later row is read
      return drain(rs, shown, first);
    }
  }

  public static void main(final String[] args) throws Exception {
    final Path dir = Path.of(args[0]);
    deleteTree(dir);
    int emptyTotal = 0;
    try (DatabaseFactory f = new DatabaseFactory(dir.toString())) {
      final Database db = f.create();
      exec(db, "CREATE DOCUMENT TYPE " + T);
      exec(db, "CREATE PROPERTY " + T + ".id LONG");
      exec(db, "CREATE PROPERTY " + T + ".embedding ARRAY_OF_FLOATS");
      exec(db, "CREATE INDEX ON " + T + " (id) UNIQUE");
      for (int s = 0; s < N; s += 500) {
        db.begin();
        for (int i = s; i < s + 500; i++)
          exec(db, "INSERT INTO " + T + " SET id = ?, embedding = ?", (long) i, vec(i));
        db.commit();
      }
      exec(db, "CREATE INDEX ON " + T + " (embedding) LSM_VECTOR METADATA {\"dimensions\": " + DIM + ", \"similarity\": \"COSINE\"}");
      try (ResultSet rs = db.query("sql", HARNESS, new Object[] { vec(-1) })) {
        while (rs.hasNext())
          rs.next();   // the first query builds the graph
      }
      try (ResultSet rs = db.query("sql", "SELECT version() AS v")) {
        System.out.println("ENGINE " + rs.next().<Object>getProperty("v") + " java " + System.getProperty("java.version"));
      }
      System.out.println("SETUP rows=" + N + " dim=" + DIM + " index=LSM_VECTOR cosine, graph built, no timing and no thread below");

      List<String> shown = new ArrayList<>();
      int[] r = searchThenDelete(db, EXPAND, 100, -1, shown);
      emptyTotal += report("baseline", r, shown);

      shown = new ArrayList<>();
      deleteCommitted(db, 200);
      r = searchThenDelete(db, EXPAND, 200, -1, shown);
      emptyTotal += report("delete_before", r, shown);

      shown = new ArrayList<>();
      r = searchThenDelete(db, EXPAND, 300, 300, shown);   // the nearest row of a query by its own vector is itself: delete it after the search
      final int between = r[1];
      emptyTotal += report("delete_between", r, shown);

      shown = new ArrayList<>();
      r = searchThenDelete(db, EXPAND, 400, 1999, shown);   // 1999 is not among the ten neighbours of vec(400)
      emptyTotal += report("delete_between_far", r, shown);

      // the statement of the kit: the outer SELECT id reads the id of each row when that row is fetched, so the window is the rows after the first one.
      // Fetch the first row, delete the LAST row of the same search (known from a first run of it: the search is deterministic), read the rest.
      shown = new ArrayList<>();
      r = searchThenDelete(db, HARNESS, 500, -1, shown);
      emptyTotal += report("harness_sql_baseline", r, shown);
      final long last = Long.parseLong(shown.get(shown.size() - 1));
      shown = new ArrayList<>();
      r = searchThenDelete(db, HARNESS, 500, last, shown);
      final int harness = r[1];
      emptyTotal += report("harness_sql_delete_last_after_first_row", r, shown);

      System.out.println("REPRO null_rows_after_delete_between=" + between + " null_rows_harness_sql=" + harness + " reproduced=" + (between > 0 && harness > 0 ? "yes" : "no")
          + " (a delete committed between the search and the read of a row's id leaves a row with no id)");
      db.close();
    }
    deleteTree(dir);
  }

  static int report(final String name, final int[] r, final List<String> shown) {
    System.out.println("CASE " + name + " rows=" + r[0] + " null_rows=" + r[1] + " ids=" + shown);
    return r[1];
  }

  static void deleteTree(final Path p) throws IOException {
    if (!Files.exists(p))
      return;
    try (Stream<Path> s = Files.walk(p)) {
      final List<Path> all = new ArrayList<>();
      s.forEach(all::add);
      all.sort(Comparator.reverseOrder());
      for (final Path x : all)
        Files.delete(x);
    }
  }
}
