import com.arcadedb.Constants;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;
/** args: dbPath returns.tsv : runs each statement on one empty database, prints page:line | stmt | docs says | actual */
public class ExprCheck {
  public static void main(String[] a) throws Exception {
    System.out.println("version=" + Constants.getRawVersion() + " build=" + Constants.getBuildNumber() + " java=" + System.getProperty("java.version"));
    Database db = new DatabaseFactory(a[0]).create();
    for (String l : Files.readAllLines(Paths.get(a[1]))) {
      String[] f = l.split("\t", -1);
      String st = new String(Base64.getDecoder().decode(f[3])), ex = new String(Base64.getDecoder().decode(f[4]));
      String res;
      try (ResultSet rs = db.command(f[2], st)) {
        StringBuilder sb = new StringBuilder(); int n = 0;
        while (rs.hasNext()) { Result r = rs.next(); if (n++ < 3) sb.append(r.toJSON()).append(" "); }
        res = sb.toString().trim();
      } catch (Throwable t) { Throwable r = t; while (r.getCause() != null && r.getCause() != r) r = r.getCause(); res = "EXC " + t.getClass().getSimpleName() + ": " + String.valueOf(r.getMessage()).split("\n")[0]; }
      System.out.println(f[0] + ":" + f[1] + " | " + st + " | docs: " + ex + " | actual: " + res);
    }
    System.exit(0);
  }
}
