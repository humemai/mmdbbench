import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.graphql.parser.GraphQLParser;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;

import java.util.Map;
import java.util.TreeMap;

public class GraphqlNonLatinString {
  static String run(Database db, String query) {
    try (ResultSet rs = db.query("graphql", query)) {
      StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) sb.append(rs.next().<String>getProperty("title")).append(' ');
      return "rows: " + sb.toString().trim();
    } catch (Exception e) {
      return e.getClass().getSimpleName() + ": " + e.getMessage().split("\n")[0];
    }
  }

  public static void main(String[] args) throws Exception {
    System.out.println("ArcadeDB " + Constants.getRawVersion() + " (" + Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    try {
      Database db = server.getOrCreateDatabase("gdb");
      db.command("sql", "CREATE DOCUMENT TYPE Note").close();
      db.command("sql", "CREATE PROPERTY Note.title STRING").close();
      db.command("graphql", "type Query { notes(title: String): [Note] } type Note { title: String }").close();
      String[] titles = {"café", "ā", "Ж", "中", "日", "€", "Ω", "😀"};
      for (String t : titles) {
        db.command("sql", "INSERT INTO Note SET title = :t", Map.of("t", t)).close();
        System.out.printf("U+%04X (%s) as a raw character in a string literal: %s%n", t.codePointBefore(t.length()), t, run(db, "{ notes(title: \"" + t + "\") { title } }"));
      }
      // every UTF-16 code unit above U+007F, one string literal each, through the parser only
      int rejected = 0, accepted = 0;
      TreeMap<Integer, Integer> rejectedPerBlock = new TreeMap<>();
      for (int cu = 0x80; cu <= 0xFFFF; cu++) {
        if (cu == 0x2028 || cu == 0x2029) continue;                    // excluded by the grammar on purpose
        try {
          GraphQLParser.parse("{ a(b: \"" + (char) cu + "\") { c } }");
          accepted++;
        } catch (Throwable e) {
          rejected++;
          rejectedPerBlock.merge(cu >> 8, 1, Integer::sum);
        }
      }
      System.out.println("code units U+0080..U+FFFF as a string literal: accepted " + accepted + ", rejected " + rejected);
      StringBuilder sb = new StringBuilder();
      for (Map.Entry<Integer, Integer> e : rejectedPerBlock.entrySet()) sb.append(String.format("U+%02X00:%d ", e.getKey(), e.getValue()));
      System.out.println("rejected per 256-block: " + sb);
    } finally {
      server.stop();
    }
    System.exit(0);
  }
}
