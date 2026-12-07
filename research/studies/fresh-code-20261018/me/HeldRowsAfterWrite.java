import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

public class HeldRowsAfterWrite {
  static Database db;

  // Runs a SQL script that holds the rows of Doc in $h, then makes one write, then passes $h to a vector function.
  static List<String> run(String write, String call) {
    db.transaction(() -> {
      db.command("sql", "DELETE FROM Doc");
      db.command("sql", "INSERT INTO Doc SET name = 'a', score = 1.0, emb = [1.0, 0.0, 0.0]");
      db.command("sql", "INSERT INTO Doc SET name = 'b', score = 0.9, emb = [0.9, 0.1, 0.0]");
      db.command("sql", "INSERT INTO Doc SET name = 'c', score = 0.1, emb = [0.0, 1.0, 0.0]");
    });
    String script = "BEGIN;\nLET $h = SELECT FROM Doc;\n" + write + ";\nLET $r = SELECT expand(" + call + ");\nCOMMIT;\nRETURN $r;";
    List<String> names = new ArrayList<>();
    try (ResultSet rs = db.command("sqlscript", script)) {
      rs.stream().forEach(r -> names.add(r.<String>getProperty("name")));
    }
    names.sort(null);
    return names;
  }

  public static void main(String[] args) throws Exception {
    db = new DatabaseFactory(Files.createTempDirectory("held").resolve("db").toString()).create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc");
    db.command("sql", "CREATE PROPERTY Doc.name STRING");
    db.command("sql", "CREATE PROPERTY Doc.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE PROPERTY Doc.score FLOAT");
    String del = "DELETE FROM Doc WHERE name = 'a'";
    String upd = "UPDATE Doc SET name = 'a2' WHERE name = 'a'";
    String[][] cases = {
        { del, "vector.mmr($h, 'emb', {lambda: 0.5, k: 5})" },
        { del, "vector.fuse($h, $h, {fusion: 'RRF', limit: 5})" },
        { del, "vector.rerank($h, [1.0, 0.0, 0.0], 'emb', 5)" },
        { upd, "vector.mmr($h, 'emb', {lambda: 0.5, k: 5})" },
        { upd, "vector.fuse($h, $h, {fusion: 'RRF', limit: 5})" },
        { upd, "vector.rerank($h, [1.0, 0.0, 0.0], 'emb', 5)" } };
    for (String[] c : cases)
      System.out.println(c[0] + " | " + c[1] + " -> " + run(c[0], c[1]));
    db.drop();
  }
}
