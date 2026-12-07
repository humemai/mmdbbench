import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class HashLookupAfterDeleteInsertCycles {
  static long count(Database db, String where) {
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM H" + where)) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final int maxCycles = 3000;
    for (int seed = 1; seed <= 6; seed++) {
      try (Database db = new DatabaseFactory(args[0] + "-" + seed).create()) {
        db.command("sql", "CREATE DOCUMENT TYPE H").close();
        db.command("sql", "CREATE PROPERTY H.id INTEGER").close();
        db.command("sql", "CREATE PROPERTY H.b BOOLEAN").close();
        db.command("sql", "CREATE INDEX ON H (b) NOTUNIQUE_HASH").close();
        final Random random = new Random(seed);
        String failure = null;
        int cycle = 0;
        while (cycle < maxCycles && failure == null) {
          cycle++;
          db.transaction(() -> db.command("sql", "DELETE FROM H").close());
          final int rows = 5 + random.nextInt(56);
          final int[] trues = { 0 };
          db.transaction(() -> {
            for (int i = 0; i < rows; i++) {
              final boolean b = random.nextBoolean();
              if (b) trues[0]++;
              db.newDocument("H").set("id", i, "b", b).save();
            }
          });
          try {
            final long found = count(db, " WHERE b = true");
            if (found != trues[0]) failure = "WHERE b = true counted " + found + " of " + trues[0];
          } catch (Exception e) {
            Throwable cause = e;
            while (cause.getCause() != null) cause = cause.getCause();
            failure = "WHERE b = true threw " + cause + "; WHERE b = false counts " + count(db, " WHERE b = false") + ", no WHERE counts " + count(db, "")
                + " of " + rows + " rows";
          }
        }
        String after = "";
        if (failure != null) {
          db.transaction(() -> db.command("sql", "DELETE FROM H").close());
          db.transaction(() -> {
            for (int i = 0; i < 3; i++) db.newDocument("H").set("id", i, "b", true).save();
          });
          after = "; after DELETE FROM H and 3 new rows WHERE b = true counts " + count(db, " WHERE b = true");
        }
        System.out.println("Random(" + seed + "): " + (failure == null ? "no failure in " + maxCycles + " cycles" : "cycle " + cycle + ", " + failure + after));
      }
    }
  }
}
