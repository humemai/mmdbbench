import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * A deterministic differential for the null-equality change of PRs #9246 and #9276 (a null equality is decided at execution, so a cached index plan run with a
 * null parameter matches no record): the same question asked twice, once of a vertex type that has an index and once of a twin type with the same rows and no
 * index (the scan decides what the right answer is). Every property type, nine index shapes (LSM unique and not unique, with and without NULL_STRATEGY INDEX,
 * hash unique and not unique, composite), about twenty SQL and openCypher templates, each run with the parameter sequence value, null, other value, value, null in
 * one session (so a plan cached by an earlier run is reused), and a DELETE ... WHERE x = null parameter inside a transaction that is rolled back.
 *
 *   java NullEqMatrix <empty directory>
 *
 * -Dmode=reopen closes and reopens the database between loading and querying (the indexes are read from disk), -Dmode=tx runs the questions inside an open
 * transaction that holds two uncommitted rows (a null and a missing x, on both types) and rolls it back afterwards.
 *
 * Prints one line "MISMATCH ..." for every question whose indexed answer differs from the twin's, "EXCEPTION ..." where only one side throws, and a summary. Run the
 * same file on two builds and diff the MISMATCH lines: the new ones are the regressions, the ones on both builds are older.
 */
public class NullEqMatrix {
  static final String[] PTYPES = { "STRING", "INTEGER", "LONG", "DOUBLE", "DATETIME", "BOOLEAN", "DECIMAL" };
  static final String[][] INDEXES = { { "lsmnu", "NOTUNIQUE", "x" }, { "lsmnu_ns", "NOTUNIQUE NULL_STRATEGY INDEX", "x" }, { "lsmu", "UNIQUE", "x" },
      { "lsmu_ns", "UNIQUE NULL_STRATEGY INDEX", "x" }, { "hashnu", "NOTUNIQUE_HASH", "x" }, { "hashu", "UNIQUE_HASH", "x" }, { "comp", "NOTUNIQUE", "x, y" },
      { "comp_ns", "NOTUNIQUE NULL_STRATEGY INDEX", "x, y" }, { "compu", "UNIQUE", "x, y" } };
  static final String MODE = System.getProperty("mode", "");
  static final Object M = new Object();
  static int questions, mismatches, exceptions;

  public static void main(final String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    System.out.println("mode " + MODE);
    for (final String p : PTYPES)
      for (final String[] idx : INDEXES)
        setup(db, p, idx);
    if (MODE.equals("reopen")) {
      db.close();
      db = f.open();
    }
    for (final String p : PTYPES)
      for (final String[] idx : INDEXES)
        runPair(db, p, idx);
    System.out.println("SUMMARY questions=" + questions + " mismatches=" + mismatches + " exceptions=" + exceptions);
    db.drop();
  }

  static Object val(final String p, final int k) {
    switch (p) {
    case "STRING":
      return new String[] { "a", "b", "c" }[k];
    case "INTEGER":
      return k + 1;
    case "LONG":
      return 10L + k;
    case "DOUBLE":
      return 1.5 + k;
    case "DATETIME":
      return new Date(1_700_000_000_000L + k * 86_400_000L);
    case "BOOLEAN":
      return k == 1;
    default:
      return new BigDecimal("1.10").add(new BigDecimal(k));
    }
  }

  static void setup(final Database db, final String p, final String[] idx) {
    final String ti = "I_" + p + "_" + idx[0], ts = "S_" + p + "_" + idx[0];
    for (final String t : new String[] { ti, ts }) {
      db.command("sql", "CREATE VERTEX TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
      db.command("sql", "CREATE PROPERTY " + t + ".x " + p);
      db.command("sql", "CREATE PROPERTY " + t + ".y INTEGER");
    }
    db.command("sql", "CREATE INDEX ON " + ti + " (" + idx[2] + ") " + idx[1]);
    // rows: x, y (null = explicit null, M = never set)
    final Object[][] rows = { { val(p, 0), 0 }, { val(p, 1), 1 }, { val(p, 2), 2 }, { null, 0 }, { M, 1 }, { val(p, 0), 2 }, { null, null }, { val(p, 1), null }, { M, null },
        { val(p, 2), 0 } };
    for (int i = 0; i < rows.length; i++) {
      final int id = i;
      boolean inserted = true;
      try {
        db.transaction(() -> save(db, ti, id, rows[id], M));
      } catch (final Exception e) {
        inserted = false;
      }
      if (inserted)
        db.transaction(() -> save(db, ts, id, rows[id], M));
    }
  }

  static void runPair(final Database db, final String p, final String[] idx) {
    final String tag = p + "/" + idx[0];
    final String ti = "I_" + p + "_" + idx[0], ts = "S_" + p + "_" + idx[0];
    if (MODE.equals("tx")) {
      db.begin();
      final Object[][] pending = { { null, 7 }, { M, 7 } };
      for (int i = 0; i < pending.length; i++) {
        final int id = 100 + i;
        try {
          final com.arcadedb.graph.MutableVertex v = db.newVertex(ti);
          v.set("id", id);
          if (pending[i][0] != M)
            v.set("x", pending[i][0]);
          v.set("y", pending[i][1]);
          v.save();
        } catch (final Exception e) {
          continue;
        }
        save(db, ts, id, pending[i], M);
      }
    }
    final Object v0 = val(p, 0), v1 = val(p, 1), v2 = val(p, 2);
    final Object[] binds = { v0, null, v1, v0, null, v2 };
    final String[] sqlTemplates = { "SELECT id FROM %T WHERE x = ?", "SELECT id FROM %T WHERE x = :p", "SELECT id FROM %T WHERE x IN [?, ?]", "SELECT id FROM %T WHERE x <> ?",
        "SELECT id FROM %T WHERE x > ?", "SELECT id FROM %T WHERE x >= ? AND x <= ?", "SELECT id FROM %T WHERE x = ? OR x = ?", "SELECT id FROM %T WHERE x IS NULL",
        "SELECT id FROM %T WHERE x = null", "SELECT count(*) AS id FROM %T WHERE x = ?", "SELECT id FROM %T WHERE x = ? ORDER BY x LIMIT 5",
        "SELECT id FROM %T WHERE x = ? AND y = ?", "SELECT id FROM %T WHERE y = ? AND x = ?", "SELECT id FROM %T WHERE x = ? AND y > ?",
        "SELECT id FROM %T WHERE x = ? AND y IS NULL", "SELECT id FROM %T WHERE x IN ?" };
    for (int q = 0; q < sqlTemplates.length; q++) {
      for (int b = 0; b < binds.length; b++) {
        final Object bind = binds[b], other = binds[(b + 1) % binds.length];
        final Object[] params;
        switch (q) {
        case 2:
          params = new Object[] { bind, other };
          break;
        case 5:
          params = new Object[] { bind, other };
          break;
        case 6:
          params = new Object[] { bind, other };
          break;
        case 11:
          params = new Object[] { bind, 0 };
          break;
        case 12:
          params = new Object[] { 0, bind };
          break;
        case 13:
          params = new Object[] { bind, 0 };
          break;
        case 14:
          params = new Object[] { bind };
          break;
        case 15:
          params = new Object[] { listOf(bind, other) };
          break;
        case 7:
        case 8:
          params = new Object[0];
          break;
        default:
          params = new Object[] { bind };
        }
        final Map<String, Object> named = new HashMap<>();
        named.put("p", bind);
        compare(db, tag + " sql#" + q + " bind#" + b, "sql", sqlTemplates[q], ti, ts, q == 1 ? null : params, q == 1 ? named : null);
      }
    }
    final String[] cyTemplates = { "MATCH (n:%T) WHERE n.x = $p RETURN n.id AS id", "MATCH (n:%T) WHERE n.x IN $l RETURN n.id AS id", "MATCH (n:%T {x: $p}) RETURN n.id AS id",
        "MATCH (n:%T) WHERE n.x = $p AND n.y = 0 RETURN n.id AS id", "MATCH (n:%T) WHERE n.x <> $p RETURN n.id AS id", "MATCH (n:%T) WHERE n.x IS NULL RETURN n.id AS id" };
    for (int q = 0; q < cyTemplates.length; q++) {
      for (int b = 0; b < binds.length; b++) {
        final Map<String, Object> named = new HashMap<>();
        named.put("p", binds[b]);
        named.put("l", listOf(binds[b], binds[(b + 1) % binds.length]));
        compare(db, tag + " cypher#" + q + " bind#" + b, "opencypher", cyTemplates[q], ti, ts, null, named);
      }
    }
    if (MODE.equals("tx")) {
      db.rollback();
      return;
    }
    // a DELETE with a null parameter, rolled back: the number of records it would delete must be the twin's
    for (int b = 0; b < binds.length; b++) {
      final String label = tag + " delete bind#" + b;
      final long a = deleteCount(db, ti, binds[b]), s = deleteCount(db, ts, binds[b]);
      questions++;
      if (a != s) {
        mismatches++;
        System.out.println("MISMATCH " + label + " | DELETE ... WHERE x = ? deleted indexed=" + a + " scan=" + s);
      }
    }
  }

  static List<Object> listOf(final Object a, final Object b) {
    final List<Object> l = new ArrayList<>();
    l.add(a);
    l.add(b);
    return l;
  }

  static void save(final Database db, final String type, final int id, final Object[] row, final Object missing) {
    final MutableVertex v = db.newVertex(type);
    v.set("id", id);
    if (row[0] != missing)
      v.set("x", row[0]);
    if (row[1] != null)
      v.set("y", row[1]);
    v.save();
  }

  static long deleteCount(final Database db, final String type, final Object bind) {
    db.begin();
    try (ResultSet rs = db.command("sql", "DELETE FROM " + type + " WHERE x = ?", new Object[] { bind })) {
      return ((Number) rs.next().getProperty("count")).longValue();
    } catch (final Exception e) {
      return -1;
    } finally {
      db.rollback();
    }
  }

  static void compare(final Database db, final String label, final String lang, final String template, final String ti, final String ts, final Object[] params,
      final Map<String, Object> named) {
    questions++;
    String a, s;
    try {
      a = ids(db, lang, template.replace("%T", ti), params, named);
    } catch (final Exception e) {
      a = "EXC " + e.getClass().getSimpleName();
    }
    try {
      s = ids(db, lang, template.replace("%T", ts), params, named);
    } catch (final Exception e) {
      s = "EXC " + e.getClass().getSimpleName();
    }
    if (a.startsWith("EXC ") != s.startsWith("EXC ")) {
      exceptions++;
      System.out.println("EXCEPTION " + label + " | " + template + " | indexed=" + a + " scan=" + s);
    } else if (!a.equals(s)) {
      mismatches++;
      System.out.println("MISMATCH " + label + " | " + template + " | indexed=" + a + " scan=" + s);
    }
  }

  @SuppressWarnings("unchecked")
  static String ids(final Database db, final String lang, final String q, final Object[] params, final Map<String, Object> named) {
    final List<Integer> out = new ArrayList<>();
    try (ResultSet rs = named != null ? db.query(lang, q, named) : db.query(lang, q, params == null ? new Object[0] : params)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        out.add(((Number) r.getProperty("id")).intValue());
      }
    }
    Collections.sort(out);
    return out.toString();
  }
}
