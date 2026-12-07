import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

/** GraphProbe <dir> <seed> <file of lang|query lines>: rebuilds GraphDiff3's seed and prints each query's single-row "n". */
public class GraphProbe {
  public static void main(final String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(a[0] + "/p");
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    final String[] mode = new String[GraphDiff3.ETYPES.length];
    GraphDiff3.build(db, Integer.parseInt(a[1]), mode);
    db.close();
    final Database d = f.open();
    System.out.println("modes " + String.join(",", mode) + " vertices " + GraphDiff3.vs.size() + " edges " + GraphDiff3.es.size());
    for (final String line : java.nio.file.Files.readAllLines(java.nio.file.Path.of(a[2]))) {
      if (line.isBlank())
        continue;
      final String lang = line.substring(0, line.indexOf('|')), text = line.substring(line.indexOf('|') + 1);
      System.out.println(GraphDiff3.ask(d, new GraphDiff3.Q("x", lang, text, null)) + "  <= " + text);
    }
    for (final GraphDiff3.Q q : GraphDiff3.queries())
      if (q.label.equals(System.getProperty("oracle")))
        System.out.println("oracle " + q.label + " " + q.oracle.get());
    d.close();
    System.exit(0);
  }
}
