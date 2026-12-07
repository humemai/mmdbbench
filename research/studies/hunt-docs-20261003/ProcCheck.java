import com.arcadedb.Constants;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.nio.file.*;
public class ProcCheck {
  public static void main(String[] a) throws Exception {
    System.out.println("version=" + Constants.getRawVersion() + " build=" + Constants.getBuildNumber() + " java=" + System.getProperty("java.version"));
    Database db = new DatabaseFactory(a[0]).create();
    for (String l : Files.readAllLines(Paths.get(a[1]))) {
      String[] f = l.split("\t"); String res;
      try (ResultSet rs = db.command("opencypher", "CALL " + f[0] + "()")) { while (rs.hasNext()) rs.next(); res = "OK"; }
      catch (Throwable t) { Throwable r = t; while (r.getCause() != null && r.getCause() != r) r = r.getCause(); res = t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0] + " | " + r.getClass().getSimpleName() + ": " + String.valueOf(r.getMessage()).split("\n")[0]; }
      if (res.toLowerCase().contains("unknown") || res.toLowerCase().contains("not found")) System.out.println(f[0] + " (" + f[1] + ") -> " + res);
    }
    System.exit(0);
  }
}
