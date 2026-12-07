import com.arcadedb.database.*;
import java.util.*;

public class MapValue {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.m MAP OF DOUBLE");
      db.command("sql", "CREATE PROPERTY T.n MAP OF DOUBLE");
      db.command("sql", "CREATE INDEX ON T (m BY VALUE) NOTUNIQUE");
      db.transaction(() -> db.newDocument("T").set("m", new HashMap<>(Map.of("x", 7.0)), "n", new HashMap<>(Map.of("x", 7.0))).save());
      for (Object v : new Object[] { 7, 7L, 7.0, "7" })
        System.out.println("RESULT MAP OF DOUBLE {x: 7.0}, CONTAINSVALUE " + v.getClass().getSimpleName() + " " + v + ": indexed "
            + db.query("sql", "SELECT FROM T WHERE m CONTAINSVALUE ?", v).stream().count() + ", not " + db.query("sql", "SELECT FROM T WHERE n CONTAINSVALUE ?", v).stream().count());
    }
  }
}
