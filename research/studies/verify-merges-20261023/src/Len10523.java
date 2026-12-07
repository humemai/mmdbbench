import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.nio.file.*;
/** #10523: openCypher length() of a string counts UTF-16 code units (3 for 'a' + one emoji) where size() counts characters (2). args: dir. Prints Q|text|length|size. */
public class Len10523 {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    try (Database db = f.create()) {
      System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
      String[][] cases = { { "abc", "abc" }, { "a+emoji", "a😀" }, { "emoji+emoji", "😀😀" }, { "e-acute", "é" }, { "cjk", "한글" }, { "empty", "" } };
      for (String[] c : cases)
        try (ResultSet rs = db.query("opencypher", "RETURN length($s) AS l, size($s) AS z", java.util.Map.of("s", c[1]))) {
          Result r = rs.next();
          System.out.println("Q|" + c[0] + "|length=" + r.getProperty("l") + "|size=" + r.getProperty("z") + "|" + (String.valueOf((Object) r.getProperty("l")).equals(String.valueOf((Object) r.getProperty("z"))) ? "AGREE" : "DISAGREE"));
        }
    }
    f.close();
  }
}
