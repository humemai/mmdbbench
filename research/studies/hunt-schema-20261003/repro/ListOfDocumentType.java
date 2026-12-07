import com.arcadedb.database.*;

import java.util.*;

public class ListOfDocumentType {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Address");
      db.command("sql", "CREATE DOCUMENT TYPE Other");
      db.command("sql", "CREATE DOCUMENT TYPE Person");
      db.command("sql", "CREATE PROPERTY Person.home EMBEDDED OF Address");
      db.command("sql", "CREATE PROPERTY Person.addresses LIST OF Address");
      final Map<String, Object> other = new LinkedHashMap<>();
      other.put("@type", "Other");
      other.put("city", "Rome");
      final Object[][] writes = { //
          { "home", other }, //
          { "addresses", new ArrayList<>(List.of(other)) }, //
          { "addresses", new ArrayList<>(List.of(1, "two")) }, //
          { "addresses", new ArrayList<>(List.of(new LinkedHashMap<>(Map.of("city", "Rome")))) } };
      for (Object[] w : writes) {
        String r;
        try {
          final RID[] rid = new RID[1];
          db.transaction(() -> rid[0] = db.newDocument("Person").set((String) w[0], w[1]).save().getIdentity());
          final Object v = db.lookupByRID(rid[0], true).asDocument().get((String) w[0]);
          final StringBuilder sb = new StringBuilder("stored [");
          for (Object e : (List<?>) v)
            sb.append(e instanceof EmbeddedDocument ed ? "embedded " + ed.getTypeName() + " " + ed.toMap(false) : e.getClass().getSimpleName() + " " + e)
                .append("; ");
          r = sb.append("]").toString();
        } catch (Exception e) {
          r = "refused: " + e.getMessage();
        }
        System.out.println(w[0] + " = " + w[1] + " -> " + r);
      }
      for (String sql : new String[] { "INSERT INTO Person SET addresses = [{\"@type\": \"Other\", \"city\": \"Rome\"}]",
          "INSERT INTO Person SET addresses = [1, 'two']" }) {
        try {
          db.transaction(() -> db.command("sql", sql).close());
          System.out.println(sql + " -> accepted");
        } catch (Exception e) {
          System.out.println(sql + " -> refused");
        }
      }
    }
  }
}
