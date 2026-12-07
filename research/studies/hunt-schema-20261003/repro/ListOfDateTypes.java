import com.arcadedb.database.*;

import java.time.*;
import java.util.*;

public class ListOfDateTypes {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final LocalDateTime ldt = LocalDateTime.of(2026, 10, 3, 10, 20, 30, 123456000);
    final String[] declared = { "LIST OF DATETIME", "LIST OF DATETIME_SECOND", "LIST OF DATETIME_MICROS", "LIST OF DATETIME_NANOS", "LIST OF DATE",
        "MAP OF DATETIME_MICROS", "MAP OF DATE" };
    try (Database db = new DatabaseFactory(args[0]).create()) {
      int i = 0;
      for (String d : declared) {
        final String t = "T" + (i++);
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".p " + d);
        final boolean map = d.startsWith("MAP");
        final Object[] values = { ldt, ldt.toLocalDate(), Date.from(ldt.toInstant(ZoneOffset.UTC)), "2026-10-03 10:20:30.123456" };
        final StringBuilder sb = new StringBuilder(String.format("%-24s", d));
        for (Object v : values) {
          final Object container = map ? new HashMap<>(Map.of("k", v)) : new ArrayList<>(List.of(v));
          String r;
          try {
            db.transaction(() -> db.newDocument(t).set("p", container).save());
            r = "stored";
          } catch (Exception e) {
            r = "refused";
          }
          sb.append(String.format("  %s: %-8s", v.getClass().getSimpleName(), r));
        }
        System.out.println(sb);
      }
      // the scalar property of the same type, for comparison
      db.command("sql", "CREATE DOCUMENT TYPE S");
      db.command("sql", "CREATE PROPERTY S.p DATETIME_MICROS");
      final RID[] rid = new RID[1];
      db.transaction(() -> rid[0] = db.newDocument("S").set("p", ldt).save().getIdentity());
      System.out.println("scalar DATETIME_MICROS        LocalDateTime: stored " + db.lookupByRID(rid[0], true).asDocument().get("p"));
      // the message, for the LocalDateTime element
      try {
        db.transaction(() -> db.newDocument("T2").set("p", new ArrayList<>(List.of(ldt))).save());
      } catch (Exception e) {
        System.out.println(e.getMessage());
      }
      try {
        db.transaction(() -> db.command("sql", "INSERT INTO T2 SET p = ['2026-10-03 10:20:30.123456']"));
      } catch (Exception e) {
        System.out.println(e.getMessage());
      }
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.p LIST OF DATETIME_MICROS");
      try {
        db.transaction(() -> db.command("opencypher", "CREATE (:V {p: [localdatetime('2026-10-03T10:20:30.123456')]})"));
        System.out.println("openCypher list of localdatetime() -> stored");
      } catch (Exception e) {
        Throwable r = e;
        while (r.getCause() != null && r.getCause() != r)
          r = r.getCause();
        System.out.println(r.getMessage());
      }
    }
  }
}
