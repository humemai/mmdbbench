import com.arcadedb.database.*;
import com.arcadedb.index.*;
import java.util.*;

public class KeyTypes {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.s DOUBLE");
      db.command("sql", "CREATE INDEX ON T (s) NOTUNIQUE");
      for (String of : new String[] { "DOUBLE", "INTEGER", "LONG", "DECIMAL", "DATETIME", "STRING" }) {
        db.command("sql", "CREATE PROPERTY T.l" + of + " LIST OF " + of);
        db.command("sql", "CREATE INDEX ON T (l" + of + " BY ITEM) NOTUNIQUE");
      }
      db.command("sql", "CREATE PROPERTY T.untyped LIST");
      db.command("sql", "CREATE INDEX ON T (untyped BY ITEM) NOTUNIQUE");
      for (Index i : db.getSchema().getType("T").getAllIndexes(false)) {
        final TypeIndex ti = (TypeIndex) i;
        System.out.println("RESULT index " + ti.getName() + " properties " + ti.getPropertyNames() + " keyTypes " + Arrays.toString(ti.getKeyTypes()));
      }
    }
  }
}
