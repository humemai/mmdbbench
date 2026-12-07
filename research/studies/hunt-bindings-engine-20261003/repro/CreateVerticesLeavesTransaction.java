import com.arcadedb.database.*;
import com.arcadedb.graph.GraphBatch;

public class CreateVerticesLeavesTransaction {
  static String first(final Exception e) {
    return e.getClass().getSimpleName() + ": " + e.getMessage().lines().findFirst().get();
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    try (Database db = factory.create()) {
      db.command("sql", "CREATE VERTEX TYPE Person");
      db.command("sql", "CREATE PROPERTY Person.id INTEGER");
      db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
      db.command("sql", "CREATE DOCUMENT TYPE Note");

      try {
        db.command("sql", "INSERT INTO Note SET text = 'control'");
        System.out.println("control: an INSERT outside a transaction was accepted");
      } catch (Exception e) {
        System.out.println("control: an INSERT outside a transaction -> " + first(e));
      }

      try (GraphBatch batch = GraphBatch.builder(db).build()) {
        System.out.println("before                         : isTransactionActive = " + db.isTransactionActive());
        try {
          batch.createVertices("Person", new Object[][] { { "id", 2 }, { "id", 2 } });
        } catch (Exception e) {
          System.out.println("createVertices (duplicate key) : " + first(e));
        }
        System.out.println("after the failed call          : isTransactionActive = " + db.isTransactionActive());
        if (db.isTransactionActive())
          db.rollback(); // the caller cleans up, to try the next failure from a clean state
        try {
          batch.createVertices("NoSuchType", 3);
        } catch (Exception e) {
          System.out.println("createVertices (unknown type)  : " + first(e));
        }
        System.out.println("after the failed call          : isTransactionActive = " + db.isTransactionActive());
      }
      System.out.println("after the batch is closed      : isTransactionActive = " + db.isTransactionActive());

      try {
        db.command("sql", "INSERT INTO Note SET text = 'written outside any transaction'");
        System.out.println("INSERT outside a transaction   : accepted");
      } catch (Exception e) {
        System.out.println("INSERT outside a transaction   : " + first(e));
      }
      System.out.println("Note rows visible now          : " + db.countType("Note", true));
    }
    try (Database db = factory.open()) {
      System.out.println("after close and reopen         : Person = " + db.countType("Person", true) + ", Note = " + db.countType("Note", true));
    }
  }
}
