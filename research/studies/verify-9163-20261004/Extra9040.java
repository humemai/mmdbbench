import com.arcadedb.database.*;
import com.arcadedb.graph.GraphBatch;

// Extra9040: a transaction the caller opened before createVertices. The PR rolls back only a transaction createVertices began
// (its comment: "A TRANSACTION THE CALLER OPENED IS JOINED, NOT OWNED"); this prints what the caller sees after a failed and a
// successful call, and whether the caller's own write in that transaction survives.
public class Extra9040 {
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
      try (GraphBatch batch = GraphBatch.builder(db).build()) {
        // 1. failure inside a caller transaction that already holds a write
        db.begin();
        db.command("sql", "INSERT INTO Note SET text = 'caller write 1'");
        try {
          batch.createVertices("Person", new Object[][] { { "id", 2 }, { "id", 2 } });
          System.out.println("caller tx, duplicate key      : no exception");
        } catch (Exception e) {
          System.out.println("caller tx, duplicate key      : " + first(e).replaceAll("Person_\\d+_\\d+", "Person_<n>"));
        }
        System.out.println("  isTransactionActive         = " + db.isTransactionActive());
        if (db.isTransactionActive())
          try {
            db.commit();
            System.out.println("  caller commit               : ok");
          } catch (Exception e) {
            System.out.println("  caller commit               : " + first(e).replaceAll("Person_\\d+_\\d+", "Person_<n>"));
            if (db.isTransactionActive())
              db.rollback();
          }
        System.out.println("  Note = " + db.countType("Note", true) + ", Person = " + db.countType("Person", true)
            + ", isTransactionActive = " + db.isTransactionActive());
        // 2. success inside a caller transaction
        db.begin();
        db.command("sql", "INSERT INTO Note SET text = 'caller write 2'");
        batch.createVertices("Person", new Object[][] { { "id", 10 } });
        System.out.println("caller tx, success            : isTransactionActive = " + db.isTransactionActive());
        if (db.isTransactionActive())
          db.rollback();
        System.out.println("  after the caller's rollback : Note = " + db.countType("Note", true) + ", Person = "
            + db.countType("Person", true));
        // 3. no caller transaction, failure, then the batch is used again
        try {
          batch.createVertices("Person", new Object[][] { { "id", 20 }, { "id", 20 } });
        } catch (Exception e) {
          System.out.println("own tx, duplicate key         : " + e.getClass().getSimpleName() + ", isTransactionActive = "
              + db.isTransactionActive());
        }
        if (db.isTransactionActive())
          db.rollback();
        final RID[] r = batch.createVertices("Person", new Object[][] { { "id", 21 }, { "id", 22 } });
        System.out.println("own tx, next call             : " + r.length + " vertices, isTransactionActive = " + db.isTransactionActive());
      }
    }
    try (Database db = factory.open()) {
      System.out.println("after close and reopen        : Note = " + db.countType("Note", true) + ", Person = " + db.countType("Person", true));
    }
  }
}
