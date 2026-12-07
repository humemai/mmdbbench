import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.remote.RemoteDatabase;
import com.arcadedb.server.ArcadeDBServer;

import java.util.*;

/**
 * Adjacent cases of #9046 that PR #9218 claims or changes: a lone Map through db.command (not only db.query), the typed
 * named-parameter overload query(lang, text, Map), a named parameter given one positional argument (is a name looked up
 * by its position?), and the remote client (RemoteDatabase.mapArgs, against an in-process server).
 *
 *   java SoleMapAdjacent <dir>
 */
public class SoleMapAdjacent {
  static String rows(final ResultSet rs) {
    final List<String> out = new ArrayList<>();
    while (rs.hasNext())
      out.add(rs.next().toJSON().toString());
    rs.close();
    return out.toString();
  }

  interface Q {
    ResultSet run() throws Exception;
  }

  static void line(final String name, final Q q) {
    String s;
    try {
      s = rows(q.run());
    } catch (final Throwable t) {
      s = "EXC " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0];
    }
    System.out.printf("%-62s -> %s%n", name, s);
  }

  public static void main(final String[] a) throws Exception {
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + " java " + System.getProperty("java.version"));
    final String root = a[0];
    final Database db = new DatabaseFactory(root + "/databases/adj").create();
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.command("sql", "CREATE PROPERTY T.id INTEGER");
    db.transaction(() -> db.command("sql", "INSERT INTO T SET id = 1, m = {'a': 1}").close());
    final Map<String, Object> m = Map.of("a", 1);
    line("A1 command(lang, text, Object...) SELECT ? AS v, one Map", () -> db.command("sql", "SELECT ? AS v", (Object) m));
    line("A2 command(lang, text, Object...) SELECT id FROM T WHERE m = ?", () -> db.command("sql", "SELECT id FROM T WHERE m = ?", (Object) m));
    // control: a Map<String, Object> variable without the cast compiles to the typed overload, which takes names, so ? stays unbound
    line("C1 command(lang, text, Map) SELECT ? AS v (typed overload)", () -> db.command("sql", "SELECT ? AS v", m));
    line("A3 query(lang, text, Map) SELECT :p AS v, named p = Map",
        () -> db.query("sql", "SELECT :p AS v", (Map<String, Object>) Map.of("p", (Object) m)));
    line("A4 query(lang, text, Map) SELECT id FROM T WHERE m = :p",
        () -> db.query("sql", "SELECT id FROM T WHERE m = :p", (Map<String, Object>) Map.of("p", (Object) m)));
    line("A5 query(lang, text, Object...) SELECT :p AS v, one Integer 5", () -> db.query("sql", "SELECT :p AS v", 5));
    line("A6 query(lang, text, Object...) SELECT :p AS v, named Map {p: 7}",
        () -> db.query("sql", "SELECT :p AS v", (Object) Map.of("p", 7)));
    db.close();

    final ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "repro-password");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, root);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, root + "/databases");
    final ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    try {
      final RemoteDatabase remote = new RemoteDatabase("localhost", 2480, "adj", "root", "repro-password");
      line("R1 remote query(lang, text, Object...) SELECT ? AS v, one Map", () -> remote.query("sql", "SELECT ? AS v", (Object) m));
      line("R2 remote query(lang, text, Object...) WHERE m = ?, one Map", () -> remote.query("sql", "SELECT id FROM T WHERE m = ?", (Object) m));
      line("R5 remote query(lang, text, Object...) WHERE id = ? AND m = ?", () -> remote.query("sql", "SELECT id FROM T WHERE id = ? AND m = ?", 1, m));
      line("C2 remote query(lang, text, Map) SELECT ? AS v (typed overload)", () -> remote.query("sql", "SELECT ? AS v", m));
      line("R3 RemoteDatabase.query(lang, text, Map) SELECT :p AS v",
          () -> remote.query("sql", "SELECT :p AS v", (Map<String, Object>) Map.of("p", (Object) 5)));
      line("R4 RemoteDatabase.query SELECT ?, ? AS v, Map second", () -> remote.query("sql", "SELECT ? AS x, ? AS v", 5, m));
      remote.close();
    } finally {
      server.stop();
    }
  }
}
