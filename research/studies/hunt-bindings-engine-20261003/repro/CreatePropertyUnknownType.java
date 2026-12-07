import com.arcadedb.database.*;
import com.arcadedb.schema.*;

import java.util.*;

public class CreatePropertyUnknownType {
  interface Action {
    void run() throws Exception;
  }

  static boolean stackShown = false;

  static void attempt(final String label, final Action action) {
    String r;
    try {
      action.run();
      r = "ok";
    } catch (final Exception e) {
      r = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).lines().findFirst().orElse("");
      if (e instanceof NullPointerException && !stackShown) {
        stackShown = true; // the first one only
        for (final StackTraceElement f : Arrays.copyOf(e.getStackTrace(), 6))
          r += "\n      at " + f;
      }
    }
    System.out.printf("%-60s %s%n", label, r);
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    try (Database db = factory.create()) {
      final DocumentType person = db.getSchema().createDocumentType("Person");
      attempt("SQL control: CREATE PROPERTY Person.s NOSUCHTYPE", () -> db.command("sql", "CREATE PROPERTY Person.s NOSUCHTYPE"));
      attempt("createProperty(\"a\", \"STRING\")", () -> person.createProperty("a", "STRING"));
      attempt("createProperty(\"b\", \"NOSUCHTYPE\")", () -> person.createProperty("b", "NOSUCHTYPE"));
      System.out.println("properties of Person: " + new TreeSet<>(person.getPropertyNames()));
      attempt("createProperty(\"c\", \"STRING\")", () -> person.createProperty("c", "STRING"));
      attempt("createProperty(\"a\", \"STRING\")   (already exists)", () -> person.createProperty("a", "STRING"));
      attempt("dropType(\"NoSuchType\")", () -> db.getSchema().dropType("NoSuchType"));
      attempt("SQL: CREATE DOCUMENT TYPE Other", () -> db.command("sql", "CREATE DOCUMENT TYPE Other"));
      attempt("SQL: INSERT INTO Person SET a = 'x'", () -> db.transaction(() -> db.command("sql", "INSERT INTO Person SET a = 'x'")));
    }
    try (Database db = factory.open()) {
      System.out.println("after close and reopen, properties of Person: " + new TreeSet<>(db.getSchema().getType("Person").getPropertyNames()));
      attempt("createProperty(\"c\", \"STRING\")", () -> db.getSchema().getType("Person").createProperty("c", "STRING"));
    }
  }
}
