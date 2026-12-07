// REMOVE WHEN: see GavLightFuzz.java. MinDel CASES.tsv DIR: each line "name<TAB>setup<TAB>write"; runs the write on a fresh database with R
// and S declared UNIDIRECTIONAL LIGHTWEIGHT and plain, prints the cases where the declared run refuses and the plain run does not.
import com.arcadedb.database.*;
import java.nio.file.*;
import java.util.*;

public class MinDel {
  public static void main(String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    int n = 0, hit = 0;
    for (String line : Files.readAllLines(Paths.get(a[0]))) {
      String[] c = line.split("\t"); n++;
      String ulw = run(a[1], c, "UNIDIRECTIONAL LIGHTWEIGHT"), plain = run(a[1], c, "");
      if (!ulw.equals(plain)) { hit++; System.out.println("RESULT HIT " + c[0] + " ulw=" + ulw + " plain=" + plain + " | " + c[1] + " | " + c[2]); }
    }
    System.out.println("RESULT SUMMARY cases=" + n + " hits=" + hit); System.out.println("RESULT DONE");
  }
  static String run(String dir, String[] c, String decl) {
    final DatabaseFactory f = new DatabaseFactory(dir + "/m"); if (f.exists()) f.open().drop(); final Database db = f.create();
    try {
      db.command("sql", "CREATE VERTEX TYPE A"); db.command("sql", "CREATE VERTEX TYPE B");
      for (String t : new String[]{"R", "S"}) db.command("sql", "CREATE EDGE TYPE " + t + (decl.isEmpty() ? "" : " " + decl));
      db.transaction(() -> db.command("opencypher", c[1]).close());
      try { db.transaction(() -> db.command("opencypher", c[2]).close()); return "ok"; } catch (Throwable t) { return "ERR"; }
    } finally { db.drop(); }
  }
}
