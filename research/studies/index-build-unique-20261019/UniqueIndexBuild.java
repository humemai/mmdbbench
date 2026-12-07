// REMOVE WHEN: the unique-string-key CREATE INDEX slowdown (user's server log, 2026-10-19) is filed or dropped.
//   java UniqueIndexBuild.java <dir> <records> <UNIQUE|NOTUNIQUE> <DEFAULT|SORTED> <payloadBytes>
// Loads N vertices of type WORK with a unique string id (OpenAlex-style, random order) + payload, then CREATE INDEX on id.
import com.arcadedb.database.*;
import java.util.*;

public class UniqueIndexBuild {
  public static void main(String[] a) throws Exception {
    String dir = a[0]; long n = Long.parseLong(a[1]); String kind = a[2], mode = a[3]; int pay = Integer.parseInt(a[4]);
    DatabaseFactory f = new DatabaseFactory(dir); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE WORK").close();
    db.command("sql", "CREATE PROPERTY WORK.id STRING").close();
    db.command("sql", "CREATE PROPERTY WORK.payload STRING").close();
    Random r = new Random(7); char[] cs = new char[pay]; long t0 = System.nanoTime();
    final long MASK = (1L << 34) - 1, MUL = 0x9E3779B97F4A7C15L | 1;
    for (long i = 0; i < n; ) {
      db.begin();
      for (int b = 0; b < 20_000 && i < n; b++, i++) {
        for (int k = 0; k < pay; k++) cs[k] = (char) ('a' + r.nextInt(26));
        long id = 1_000_000_000L + (((i + 1) * MUL) & MASK) % 9_000_000_000L; // unique w.h.p.; dupes fail loudly on UNIQUE
        db.newVertex("WORK").set("id", "https://openalex.org/W" + id).set("payload", new String(cs)).save();
      }
      db.commit();
    }
    System.out.printf("LOAD %d in %.1f s%n", n, (System.nanoTime() - t0) / 1e9);
    System.gc(); Thread.sleep(2000);
    long s = System.nanoTime();
    db.command("sql", "CREATE INDEX ON WORK (id) " + kind + (mode.equals("SORTED") ? " METADATA {buildMode: 'SORTED'}" : "")).close();
    System.out.printf("BUILD_MS %.0f entries %d%n", (System.nanoTime() - s) / 1e6, db.getSchema().getIndexByName("WORK[id]").countEntries());
    db.close();
  }
}
