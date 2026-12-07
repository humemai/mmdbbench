import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.async.AsyncResultsetCallback;
import com.arcadedb.query.sql.executor.ResultSet;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.List;

/**
 * Async SELECT with parameters, against the same SELECT run synchronously. DatabaseAsyncCommand.execute calls
 * database.query(language, command, configuration, parameters), and BasicDatabase has no query(String, String,
 * ContextConfiguration, Object...) overload (command has one), so the call binds query(String, String, Object...)
 * with the ContextConfiguration as the first parameter.
 */
public class AsyncQueryParams {
  public static void main(final String[] args) throws Exception {
    final Path dir = Files.createTempDirectory("asyncq");
    final DatabaseFactory factory = new DatabaseFactory(dir.resolve("db").toString());
    final Database db = factory.create();
    try {
      System.out.println("sync  positional: " + first(db.query("sql", "SELECT ? AS a, ? AS b", 1, "x"), "a", "b"));
      final Map<String, Object> named = new HashMap<>();
      named.put("k", 5);
      System.out.println("sync  named     : " + first(db.query("sql", "SELECT :k AS a", named), "a"));

      final List<String> out = new CopyOnWriteArrayList<>();
      final AsyncResultsetCallback cb = new AsyncResultsetCallback() {
        @Override
        public void onComplete(final ResultSet rs) {
          while (rs.hasNext()) {
            final var r = rs.next();
            out.add(r.getPropertyNames().stream().map(n -> n + "=" + describe(r.getProperty(n))).toList().toString());
          }
        }

        @Override
        public void onError(final Exception e) {
          out.add("error " + e);
        }
      };
      db.async().query("sql", "SELECT ? AS a, ? AS b", cb, 1, "x");
      db.async().waitCompletion();
      System.out.println("async positional: " + out);
      out.clear();
      db.async().query("sql", "SELECT :k AS a", cb, named);
      db.async().waitCompletion();
      System.out.println("async named     : " + out);
    } finally {
      db.close();
      factory.close();
    }
  }

  static String describe(final Object o) {
    return o == null ? "null" : o.getClass().getSimpleName() + ":" + String.valueOf(o).replace('\n', ' ');
  }

  static String first(final ResultSet rs, final String... names) {
    final var r = rs.next();
    final StringBuilder sb = new StringBuilder();
    for (final String n : names)
      sb.append(n).append('=').append(describe(r.getProperty(n))).append(' ');
    return sb.toString();
  }
}
