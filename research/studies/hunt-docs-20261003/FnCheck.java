import com.arcadedb.Constants;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.nio.file.*;
public class FnCheck {
  public static void main(String[] a) throws Exception {
    System.out.println("version=" + Constants.getRawVersion() + " build=" + Constants.getBuildNumber() + " java=" + System.getProperty("java.version"));
    Database db = new DatabaseFactory(a[0]).create();
    for (String l : Files.readAllLines(Paths.get(a[1]))) {
      String[] f = l.split("\t"); String n = f[2]; String q = f[0].equals("me") ? "SELECT 'x'." + n + "() AS r" : "SELECT `" + n + "`() AS r";
      if (f[0].equals("ex") && !n.contains(".")) continue;
      String res;
      try (ResultSet rs = db.command("sql", q)) { res = rs.hasNext() ? "OK " + rs.next().toJSON() : "OK(no row)"; }
      catch (Throwable t) { Throwable r = t; while (r.getCause() != null && r.getCause() != r) r = r.getCause(); res = "EXC " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]; }
      if (res.contains("Unknown function") || res.contains("nknown method") || res.contains("not found") ) System.out.println(f[0] + " " + f[1] + " " + n + " -> " + res);
    }
    System.exit(0);
  }
}
