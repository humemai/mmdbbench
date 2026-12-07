import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.serializer.json.JSONObject;

import java.math.BigInteger;
import java.util.*;

// Extra9146: next to #9146, without Gremlin. A BigInteger outside the long range into an undeclared property (stored type,
// class and value read back, lookup by the same value), Long.MIN_VALUE as a BigInteger (bitLength 63, must stay LONG), a
// declared DECIMAL and a declared LONG property, the engine's JSON parser (JSONObject, as the bindings' bulk paths use it)
// with an integer beyond 64 bits, and the SQL literal and CONTENT forms.
public class Extra9146 {
  static String show(final Object v) {
    return v == null ? "null" : v + " (" + v.getClass().getSimpleName() + ")";
  }

  static String readBack(final Database db, final String type, final String where, final Object... params) {
    try (ResultSet rs = db.query("sql", "SELECT big, big.type() AS t FROM " + type + " WHERE " + where, params)) {
      final List<String> out = new ArrayList<>();
      while (rs.hasNext()) {
        final Result r = rs.next();
        out.add(show(r.getProperty("big")) + " type " + r.getProperty("t"));
      }
      return out.toString();
    } catch (Exception e) {
      return "query throws " + e.getClass().getSimpleName() + ": " + e.getMessage().lines().findFirst().get();
    }
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE U");
      db.command("sql", "CREATE DOCUMENT TYPE Dec");
      db.command("sql", "CREATE PROPERTY Dec.big DECIMAL");
      db.command("sql", "CREATE DOCUMENT TYPE Lng");
      db.command("sql", "CREATE PROPERTY Lng.big LONG");
      final BigInteger[] values = { new BigInteger("12345678901234567890"), new BigInteger("9223372036854775808"),
          new BigInteger("-9223372036854775809"), BigInteger.valueOf(Long.MIN_VALUE), new BigInteger("18446744073709551617") };
      int id = 0;
      for (final BigInteger v : values) {
        final int i = id++;
        db.transaction(() -> db.newDocument("U").set("id", i, "big", v).save());
        System.out.println("undeclared set(BigInteger " + v + ") reads " + readBack(db, "U", "id = ?", i) + "; WHERE big = ? (BigInteger) -> "
            + readBack(db, "U", "big = ?", v));
      }
      for (final String t : new String[] { "Dec", "Lng" })
        try {
          db.transaction(() -> db.newDocument(t).set("big", values[0]).save());
          System.out.println(t + ".big declared, set(BigInteger " + values[0] + ") reads " + readBack(db, t, "true"));
        } catch (Exception e) {
          System.out.println(t + ".big declared, set(BigInteger " + values[0] + ") refused: " + e.getMessage().lines().findFirst().get());
        }
      // the engine's JSON parser, as JSONObject.toMap() hands values to a document
      final Map<String, Object> parsed = new JSONObject("{\"id\": 100, \"big\": 12345678901234567890}").toMap();
      System.out.println("JSONObject(\"{big: 12345678901234567890}\").toMap().get(\"big\") = " + show(parsed.get("big")));
      db.transaction(() -> db.newDocument("U").fromMap(parsed).save());
      System.out.println("  stored undeclared through fromMap reads " + readBack(db, "U", "id = 100"));
      for (final String sql : new String[] { "INSERT INTO U SET id = 101, big = 12345678901234567890",
          "INSERT INTO U CONTENT {\"id\": 102, \"big\": 12345678901234567890}" })
        try {
          db.transaction(() -> db.command("sql", sql).close());
          System.out.println(sql + " reads " + readBack(db, "U", "id = ?", sql.contains("101") ? 101 : 102));
        } catch (Exception e) {
          System.out.println(sql + " refused: " + e.getMessage().lines().findFirst().get());
        }
    }
  }
}
