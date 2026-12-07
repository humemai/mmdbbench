import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class Probe2 {
  static Database db;

  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));

    // READONLY on value types: create with a value, then update ANOTHER property of the record
    db.command("sql", "CREATE DOCUMENT TYPE Emb");
    final String[][] ro = { { "STRING", "'a'" }, { "BINARY", null }, { "ARRAY_OF_FLOATS", null }, { "ARRAY_OF_INTEGERS", null },
        { "LIST", "[1,2]" }, { "MAP", "{\"a\":1}" }, { "EMBEDDED", "{\"@type\":\"Emb\",\"x\":1}" }, { "DATETIME_MICROS", "'2026-10-03 10:20:30.123456'" },
        { "DECIMAL", null } };
    for (String[] r : ro) {
      final String t = "RO_" + r[0];
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".p " + r[0] + " (readonly true)");
      final RID[] rid = new RID[1];
      try {
        db.transaction(() -> {
          final MutableDocument d = db.newDocument(t).set("id", 1);
          switch (r[0]) {
          case "BINARY" -> d.set("p", new byte[] { 1, 2, 3 });
          case "ARRAY_OF_FLOATS" -> d.set("p", new float[] { 1f, 2f });
          case "ARRAY_OF_INTEGERS" -> d.set("p", new int[] { 1, 2 });
          case "DECIMAL" -> d.set("p", new java.math.BigDecimal("1.50"));
          default -> {
          }
          }
          rid[0] = d.save().getIdentity();
          if (r[1] != null)
            db.command("sql", "UPDATE " + rid[0] + " SET p = " + r[1]).close();
        });
      } catch (Throwable e) {
        // a READONLY property may not be settable after creation: create it with the value through SQL instead
        db.transaction(() -> rid[0] = db.command("sql", "INSERT INTO " + t + " SET id = 1, p = " + r[1]).next().getIdentity().get());
      }
      try {
        db.transaction(() -> db.command("sql", "UPDATE " + rid[0] + " SET note = 'x'").close());
        System.out.println("READONLY " + r[0] + ": UPDATE of another property (SQL) -> accepted");
      } catch (Throwable e) {
        System.out.println("READONLY " + r[0] + ": UPDATE of another property (SQL) -> " + e.getClass().getSimpleName() + ": " + first(e));
      }
      try {
        db.transaction(() -> db.lookupByRID(rid[0], true).asDocument().modify().set("note", "y").save());
        System.out.println("READONLY " + r[0] + ": modify().set(other).save() -> accepted");
      } catch (Throwable e) {
        System.out.println("READONLY " + r[0] + ": modify().set(other).save() -> " + e.getClass().getSimpleName() + ": " + first(e));
      }
    }

    // DEFAULT variants
    final String[][] df = { { "INTEGER", "'12'" }, { "INTEGER", "'abc'" }, { "INTEGER", "true" }, { "DATETIME_MICROS", "sysdate()" },
        { "DATE", "'2026-10-03'" }, { "LIST OF INTEGER", "[1, 2]" }, { "LONG", "1e19" }, { "BYTE", "300" } };
    int i = 0;
    for (String[] d : df) {
      final String t = "DF" + (i++);
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      try {
        db.command("sql", "CREATE PROPERTY " + t + ".p " + d[0] + " (default " + d[1] + ")");
      } catch (Throwable e) {
        System.out.println("DEFAULT " + d[0] + " " + d[1] + ": CREATE PROPERTY -> " + e.getClass().getSimpleName() + ": " + first(e));
        continue;
      }
      try {
        final RID[] rid = new RID[1];
        db.transaction(() -> rid[0] = db.newDocument(t).set("id", 1).save().getIdentity());
        final Object v = db.lookupByRID(rid[0], true).asDocument().get("p");
        System.out.println("DEFAULT " + d[0] + " " + d[1] + ": insert without p -> stored " + (v == null ? "null" : v.getClass().getSimpleName() + ":" + v));
      } catch (Throwable e) {
        System.out.println("DEFAULT " + d[0] + " " + d[1] + ": insert without p -> " + e.getClass().getSimpleName() + ": " + first(e));
      }
    }
    db.close();
    System.exit(0);
  }

  static String first(Throwable e) {
    String s = String.valueOf(e.getMessage()).replace('\n', ' ');
    return s.length() > 220 ? s.substring(0, 220) + "..." : s;
  }
}
