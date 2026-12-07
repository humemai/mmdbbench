import com.arcadedb.database.*;
import com.arcadedb.schema.Type;

import java.nio.charset.StandardCharsets;
import java.util.*;

public class BytesIntoStringProperty {
  static void write(final Database db, final String how, final Runnable write) {
    try {
      db.transaction(write::run);
      System.out.println(how + " -> accepted");
    } catch (final Exception e) {
      System.out.println(how + " -> refused: " + e.getClass().getSimpleName());
    }
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Message");
      db.command("sql", "CREATE PROPERTY Message.body STRING");
      db.command("sql", "CREATE PROPERTY Message.blob BINARY");
      db.command("sql", "CREATE PROPERTY Message.n INTEGER");

      final byte[] payload = "hello".getBytes(StandardCharsets.UTF_8);
      write(db, "Document.set(\"body\", byte[])", () -> db.newDocument("Message").set("how", "Document.set").set("body", payload).save());
      write(db, "SQL positional parameter     ", () -> db.command("sql", "INSERT INTO Message SET how = 'SQL positional', body = ?", payload));
      write(db, "SQL named parameter          ", () -> db.command("sql", "INSERT INTO Message SET how = 'SQL named', body = :b", Map.of("b", payload)));
      write(db, "String \"hello\"               ", () -> db.command("sql", "INSERT INTO Message SET how = 'String', body = ?", "hello"));
      write(db, "byte[] to a BINARY property  ", () -> db.command("sql", "INSERT INTO Message SET how = 'BINARY', blob = ?", payload));
      write(db, "control: \"abc\" to an INTEGER property", () -> db.newDocument("Message").set("how", "INTEGER").set("n", "abc").save());

      db.query("sql", "SELECT FROM Message ORDER BY @rid").forEachRemaining(r -> {
        final Object blob = r.getProperty("blob");
        System.out.printf("stored: %-15s body (STRING) = %-14s blob (BINARY) = %s%n", r.getProperty("how"), r.getProperty("body"),
            blob instanceof byte[] b ? Arrays.toString(b) : blob);
      });
      System.out.println("Type.convert(db, byte[], String.class) = " + Type.convert(db, payload, String.class));
      System.out.println("Type.convert(db, int[],  String.class) = " + Type.convert(db, new int[] { 1, 2 }, String.class));
    }
  }
}
