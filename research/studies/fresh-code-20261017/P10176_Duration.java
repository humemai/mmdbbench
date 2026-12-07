// REMOVE WHEN: candidates filed or dropped. PR 10176: exact sub-second duration map. Same total, many spellings, must print one string; expected = java.time.Duration reparsed by the same engine.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import java.math.BigInteger;
import java.util.*;

public class P10176_Duration {
  static Database db; static int bad = 0;
  static void line(String name, Object actual, Object expected) {
    boolean ok = Objects.equals(String.valueOf(actual), String.valueOf(expected)); if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD"));
  }
  static String cy(String q) {
    try (var rs = db.query("opencypher", q)) { Object o = rs.next().getProperty("r"); return String.valueOf(o); } catch (Exception e) { return "EXC " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(80, String.valueOf(e.getMessage()).length())); }
  }
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    // total nanoseconds (all fit a long) -> spellings
    long[] totals = {1_500_000_000L, 1L, -1L, -500_000_000L, 999_999_999L, 1_000_000_000L, 59_999_999_999L, 3_599_999_999_999L, 86_399_000_000_001L, -5_000_000_001L,
        123_456_789_123_456_789L, 9_223_372_036_854_775_807L, -9_223_372_036_854_775_807L, 2_000_000L, -2_000_000L, 1_000L, 60_000_000_000L, -60_000_000_000L};
    for (long ns : totals) {
      java.time.Duration jd = java.time.Duration.ofNanos(ns);
      String oracle = cy("RETURN toString(duration('" + jd + "')) AS r");
      List<String> spellings = new ArrayList<>();
      spellings.add("{nanoseconds: " + ns + "}");
      if (ns % 1000 == 0) spellings.add("{microseconds: " + ns / 1000 + "}");
      if (ns % 1_000_000 == 0) spellings.add("{milliseconds: " + ns / 1_000_000 + "}");
      long secs = ns / 1_000_000_000L, rem = ns % 1_000_000_000L;       // truncated toward zero: same sign
      spellings.add("{seconds: " + secs + ", nanoseconds: " + rem + "}");
      if (rem % 1_000_000 == 0) spellings.add("{seconds: " + secs + ", milliseconds: " + rem / 1_000_000 + "}");
      if (rem % 1000 == 0) spellings.add("{seconds: " + secs + ", microseconds: " + rem / 1000 + "}");
      long fl = Math.floorDiv(ns, 1_000_000_000L), fr = Math.floorMod(ns, 1_000_000_000L);  // floor: nanos always positive
      spellings.add("{seconds: " + fl + ", nanoseconds: " + fr + "}");
      for (String sp : spellings) line("total " + ns + " ns " + sp, cy("RETURN toString(duration(" + sp + ")) AS r"), oracle);
    }
    // mixed sign in one map
    line("seconds 1, milliseconds -1500 equals -0.5 s", cy("RETURN toString(duration({seconds: 1, milliseconds: -1500})) AS r"), cy("RETURN toString(duration('PT-0.5S')) AS r"));
    line("hours 1, milliseconds -1", cy("RETURN toString(duration({hours: 1, milliseconds: -1})) AS r"), cy("RETURN toString(duration('PT59M59.999S')) AS r"));
    line("fractional milliseconds 1.5", cy("RETURN toString(duration({milliseconds: 1.5})) AS r"), cy("RETURN toString(duration('PT0.0015S')) AS r"));
    line("fractional seconds 1.5", cy("RETURN toString(duration({seconds: 1.5})) AS r"), cy("RETURN toString(duration('PT1.5S')) AS r"));
    line("fractional microseconds 0.5", cy("RETURN toString(duration({microseconds: 0.5})) AS r"), cy("RETURN toString(duration('PT0.0000005S')) AS r"));
    line("milliseconds + microseconds + nanoseconds", cy("RETURN toString(duration({milliseconds: 1, microseconds: 1, nanoseconds: 1})) AS r"), cy("RETURN toString(duration('PT0.001001001S')) AS r"));
    line("milliseconds 1 and nanoseconds -1000001", cy("RETURN toString(duration({milliseconds: 1, nanoseconds: -1000001})) AS r"), cy("RETURN toString(duration('PT-0.000000001S')) AS r"));
    line("equality of spellings", cy("RETURN duration({milliseconds: 1500}) = duration({seconds: 1, nanoseconds: 500000000}) AS r"), "true");
    line("equality, negative", cy("RETURN duration({milliseconds: -1500}) = duration({seconds: -1, milliseconds: -500}) AS r"), "true");
    line("ordering", cy("RETURN duration({milliseconds: -1}) < duration({nanoseconds: 0}) AS r"), "true");
    line("addition to datetime", cy("RETURN toString(datetime('2020-01-01T00:00:00Z') + duration({milliseconds: -1})) AS r"), "2019-12-31T23:59:59.999Z");
    line("addition to datetime, nanoseconds", cy("RETURN toString(datetime('2020-01-01T00:00:00Z') + duration({nanoseconds: 1500000001})) AS r"), "2020-01-01T00:00:01.500000001Z");
    line("subtraction from localtime", cy("RETURN toString(localtime('00:00:00') - duration({microseconds: 1})) AS r"), "23:59:59.999999");
    line("negation", cy("RETURN toString(-duration({milliseconds: 1500})) AS r"), cy("RETURN toString(duration('PT-1.5S')) AS r"));
    line("multiplication by 2", cy("RETURN toString(duration({milliseconds: 750}) * 2) AS r"), cy("RETURN toString(duration('PT1.5S')) AS r"));
    line("division by 2", cy("RETURN toString(duration({milliseconds: 3}) / 2) AS r"), cy("RETURN toString(duration('PT0.0015S')) AS r"));
    line("duration.between milliseconds apart", cy("RETURN toString(duration.between(datetime('2020-01-01T00:00:00.000Z'), datetime('2020-01-01T00:00:00.001Z'))) AS r"), cy("RETURN toString(duration({milliseconds: 1})) AS r"));
    line("overflow is an error, not a wrong value", cy("RETURN toString(duration({milliseconds: 9223372036854775807, seconds: 9223372036854775807})) AS r").startsWith("EXC") ? "error" : "value", "error");
    System.out.println("SUMMARY bad=" + bad);
    db.close();
  }
}
