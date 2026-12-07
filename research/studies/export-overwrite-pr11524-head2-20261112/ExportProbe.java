import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.util.HashMap;
import java.util.Map;
import java.util.zip.GZIPInputStream;

/**
 * RE-VERIFICATION of ArcadeData/arcadedb PR 11524 (fixes #11523, EXPORT DATABASE ... WITH overwrite = false overwrites) at its second head: what EXPORT
 * DATABASE does with its WITH settings, on the PR head and on its base. Copy of repros/export-overwrite-pr11524-20261112/ExportProbe.java (untouched) with
 * the 32 cases E, N and A kept as they were and 20 cases added for lvca's commit 9a622f417c (filter lists trimmed, empty entries dropped, repeats tolerated):
 * L01 to L15 (the claims of that commit, gating) and I01 to I05 (information, not gating).
 *
 * Fixture per case (a fresh database): type Doc (Ann, Bob, Cid), type Other (Xia, Yan), vertex type Person (Vic, Wes).
 * Existing-file cases (E*, A05, A06): a first export without WITH writes exports/x-N.jsonl.tgz, a fourth Doc (Dee) is inserted, the statement under test
 * is the second export; the file is read before and after whatever the answer was. New-path cases (N*, A01-A04): one export to a path that does not exist.
 * API cases (A*): the calls the Python bindings make today (Exporter(db, file), setFormat, setOverwrite, setSettings{verboseLevel, includeTypes}).
 *
 * Output (--out): PROBE first; per case  CASE id RESULT ok EFFECT ... | RESULT error:MSG  and  STATE id before=S after=S elsewhere=LIST|none|-  ; DONE last.
 *   S = absent | SIZE/SHA256/NAMES | unreadable:CLASS ; NAMES = the names of Ann Bob Cid Dee Xia Yan Vic Wes that the gunzipped content holds as JSON strings.
 *
 * usage: ExportProbe --dir SCRATCH_DIR --out CASES_FILE [--label NAME] [--only ID_PREFIX[,ID_PREFIX...]]; run it in an empty working directory.
 */
public class ExportProbe {
  interface Body {
    String run(Database db, int n) throws Exception;
  }

  static final String[] UNIVERSE = { "Ann", "Bob", "Cid", "Dee", "Xia", "Yan", "Vic", "Wes" };

  static Path        root;
  static PrintWriter out;
  static String      only    = "";
  static int         planned = 0;
  static int         ran     = 0;
  static int         seq     = 0;

  // set by the body of the running case, read by run() after it
  static Path   target = null;
  static String before = "n/a";
  static Path[] watch  = new Path[0];

  public static void main(final String[] args) throws Exception {
    String dir = null;
    String outFile = null;
    String label = "exportprobe";
    for (int i = 0; i < args.length; i++) {
      switch (args[i]) {
      case "--dir" -> dir = args[++i];
      case "--out" -> outFile = args[++i];
      case "--label" -> label = args[++i];
      case "--only" -> only = args[++i];
      default -> throw new IllegalArgumentException("unknown argument " + args[i]);
      }
    }
    if (dir == null || outFile == null)
      throw new IllegalArgumentException("need --dir and --out");

    root = Paths.get(dir).toAbsolutePath();
    Files.createDirectories(root);
    out = new PrintWriter(Files.newBufferedWriter(Paths.get(outFile).toAbsolutePath(), StandardCharsets.UTF_8), true);
    out.println("PROBE label=" + label + " java=" + System.getProperty("java.version") + " vm=" + System.getProperty("java.vm.name")
        + " engine=" + Constants.getVersion() + " build=" + Constants.getBuildNumber() + " only=" + (only.isEmpty() ? "-" : only));

    try {
      final String J = "jsonl.tgz";
      // a second export to a file that exists
      run("E01-no-with", sql(true, "", J));
      run("E02-ow-true", sql(true, " WITH overwrite = true", J));
      run("E03-ow-true-backtick", sql(true, " WITH `overwrite` = true", J));
      run("E04-ow-false", sql(true, " WITH overwrite = false", J));
      run("E05-ow-false-backtick", sql(true, " WITH `overwrite` = false", J));
      run("E06-ow-false-quoted", sql(true, " WITH overwrite = 'false'", J));
      run("E07-ow-false-upper", sql(true, " WITH overwrite = FALSE", J));
      run("E08-ow-yes", sql(true, " WITH overwrite = 'yes'", J));
      run("E09-ow-1", sql(true, " WITH overwrite = 1", J));
      run("E10-ow-flase", sql(true, " WITH overwrite = 'flase'", J));
      run("E11-o-false", sql(true, " WITH o = false", J));
      run("E12-bogus", sql(true, " WITH bogusSetting = 1", J));
      run("E13-typo-overwite", sql(true, " WITH overwite = true", J));
      run("E14-typo-exludeTypes", sql(true, " WITH exludeTypes = 'Other'", J));
      // one export to a path that does not exist
      run("N01-ow-false-new", sql(false, " WITH overwrite = false", J));
      run("N02-format-jsonl", sql(false, " WITH format = 'jsonl'", J));
      run("N03-includeTypes", sql(false, " WITH includeTypes = 'Doc'", J));
      run("N04-excludeTypes", sql(false, " WITH excludeTypes = 'Other'", J));
      run("N05-includeRecords", sql(false, " WITH includeRecords = '@ANN@'", J));
      run("N06-graphml-includeTypes", sql(false, " WITH format = 'graphml', includeTypes = 'Doc'", "graphml.tgz"));
      run("N07-graphml-control", sql(false, " WITH format = 'graphml'", "graphml.tgz"));
      run("N08-graphson-includeTypes", sql(false, " WITH format = 'graphson', includeTypes = 'Doc'", "graphson.tgz"));
      run("N09-graphson-control", sql(false, " WITH format = 'graphson'", "graphson.tgz"));
      run("N10-file-in-with", sql(false, " WITH file = '@FILE@'", J));
      run("N11-f-in-with", sql(false, " WITH f = '@FILE@'", J));
      run("N12-d-in-with", sql(false, " WITH d = '@FILE@'", J));
      // the Java API as the Python bindings call it
      run("A01-bindings-verbose", api(false, false, null, "1"));
      run("A02-bindings-include-verbose", api(false, false, "Doc", "1"));
      run("A03-api-no-settings", api(false, false, null, null));
      run("A04-api-include-only", api(false, false, "Doc", null));
      run("A05-api-overwrite-true-existing", api(true, true, null, null));
      run("A06-api-overwrite-false-existing", api(true, false, null, null));
      // 9a622f417c: the filter lists are trimmed, empty entries dropped, repeats tolerated (before: Set.of(value.split(",")))
      run("L01-inc-space", sql(false, " WITH includeTypes = 'Doc, Other'", J));
      run("L02-inc-blanks-both-sides", sql(false, " WITH includeTypes = ' Doc ,  Other '", J));
      run("L03-inc-repeat", sql(false, " WITH includeTypes = 'Doc,Doc'", J));
      run("L04-inc-space-repeat-trailing", sql(false, " WITH includeTypes = 'Doc, Other,Doc,'", J));
      run("L05-inc-empty-entry", sql(false, " WITH includeTypes = 'Doc,,Other'", J));
      run("L06-inc-trailing-comma", sql(false, " WITH includeTypes = 'Doc,'", J));
      run("L07-exc-space", sql(false, " WITH excludeTypes = 'Other, Person'", J));
      run("L08-exc-repeat", sql(false, " WITH excludeTypes = 'Other,Other'", J));
      run("L09-rec-space", sql(false, " WITH includeRecords = '@ANN@, @BOB@'", J));
      run("L10-rec-repeat", sql(false, " WITH includeRecords = '@ANN@,@ANN@'", J));
      // a setting NAME in another case: refused with a hint (the allow-list is case-sensitive, the hint is not)
      run("L11-name-lower", sql(false, " WITH includetypes = 'Doc'", J));
      run("L12-name-upper", sql(false, " WITH INCLUDETYPES = 'Doc'", J));
      run("L13-overwrite-cap-false-existing", sql(true, " WITH Overwrite = false", J));
      // the Java API with a list as the Python bindings build it (",".join(include_types)), verboseLevel as they send it
      run("L14-api-two-types", api(false, false, "Doc,Other", "1"));
      run("L15-api-repeated-type", api(false, false, "Doc,Doc", "1"));
      // information, not gating: values the commit did not claim anything about
      run("I01-inc-value-lower", sql(false, " WITH includeTypes = 'doc'", J));
      run("I02-inc-empty-value", sql(false, " WITH includeTypes = ''", J));
      run("I03-inc-only-blanks-and-comma", sql(false, " WITH includeTypes = ' , '", J));
      run("I04-format-upper-value", sql(false, " WITH format = 'JSONL'", J));
      run("I05-exc-empty-value", sql(false, " WITH excludeTypes = ''", J));
    } finally {
      out.println("DONE planned=" + planned + " ran=" + ran);
      out.close();
    }
    System.exit(0);
  }

  // ---- case runner -------------------------------------------------------------------------------------------------

  static boolean selected(final String id) {
    if (only.isEmpty())
      return true;
    for (final String prefix : only.split(","))
      if (!prefix.isEmpty() && id.startsWith(prefix))
        return true;
    return false;
  }

  static void run(final String id, final Body body) {
    planned++;
    if (!selected(id))
      return;
    ran++;
    final int n = ++seq;

    String result = "error:internal";
    String effect = "";
    Database db = null;
    DatabaseFactory factory = null;
    target = null;
    before = "n/a";
    watch = new Path[0];
    try {
      factory = new DatabaseFactory(root.resolve("db-" + n).toString());
      db = factory.create();
      effect = body.run(db, n);
      result = "ok";
    } catch (final Throwable t) {
      result = "error:" + describe(t);
    } finally {
      try {
        if (db != null) {
          if (db.isTransactionActive())
            db.rollbackAllNested();
          if (db.isOpen())
            db.drop();
        }
        if (factory != null)
          factory.close();
      } catch (final Throwable td) {
        out.println("TEARDOWN " + id + " " + describe(td));
      }
    }
    final String after = target == null ? "n/a" : state(target);
    final StringBuilder elsewhere = new StringBuilder();
    for (final Path p : watch)
      if (Files.exists(p))
        elsewhere.append(elsewhere.length() > 0 ? "," : "").append(p.getFileName()).append('@').append(p.getParent().getFileName());
    out.println("STATE " + id + " before=" + before + " after=" + after + " elsewhere="
        + (watch.length == 0 ? "-" : elsewhere.length() == 0 ? "none" : elsewhere.toString()));
    out.println("CASE " + id + " RESULT " + result + (result.equals("ok") ? " EFFECT " + oneLine(effect) : ""));
  }

  // ---- the cases ---------------------------------------------------------------------------------------------------

  /** The fixture: Doc (Ann, Bob, Cid), Other (Xia, Yan), Person vertices (Vic, Wes). */
  static void seed(final Database db) {
    exec(db, "CREATE DOCUMENT TYPE Doc");
    exec(db, "CREATE DOCUMENT TYPE Other");
    exec(db, "CREATE VERTEX TYPE Person");
    db.begin();
    exec(db, "INSERT INTO Doc SET id = 1, name = 'Ann'");
    exec(db, "INSERT INTO Doc SET id = 2, name = 'Bob'");
    exec(db, "INSERT INTO Doc SET id = 3, name = 'Cid'");
    exec(db, "INSERT INTO Other SET name = 'Xia'");
    exec(db, "INSERT INTO Other SET name = 'Yan'");
    exec(db, "CREATE VERTEX Person SET name = 'Vic'");
    exec(db, "CREATE VERTEX Person SET name = 'Wes'");
    db.commit();
  }

  static void insertDee(final Database db) {
    db.begin();
    exec(db, "INSERT INTO Doc SET id = 4, name = 'Dee'");
    db.commit();
  }

  static String ridOf(final Database db, final String name) {
    try (final ResultSet rs = db.query("sql", "SELECT @rid AS rid FROM Doc WHERE name = '" + name + "'")) {
      final Object rid = rs.next().getProperty("rid");
      return String.valueOf(rid);
    }
  }

  /** existing = true: export, insert Dee, export again with the clause. false: one export with the clause to a path that does not exist. */
  static Body sql(final boolean existing, final String with, final String ext) {
    return (db, n) -> {
      seed(db);
      final String file = "x-" + n + "." + ext;
      final String elsewhereName = "elsewhere-" + n + ".jsonl.tgz";
      target = Paths.get("exports", file).toAbsolutePath();
      String clause = with.replace("@FILE@", elsewhereName);
      if (with.contains("@FILE@"))
        watch = new Path[] { Paths.get("exports", elsewhereName).toAbsolutePath(), Paths.get(elsewhereName).toAbsolutePath() };
      if (clause.contains("@ANN@"))
        clause = clause.replace("@ANN@", ridOf(db, "Ann"));
      if (clause.contains("@BOB@"))
        clause = clause.replace("@BOB@", ridOf(db, "Bob"));
      if (existing) {
        exec(db, "EXPORT DATABASE file://" + file); // the first file
        insertDee(db);
      }
      before = state(target);

      final Result row = first(db, "EXPORT DATABASE file://" + file + clause);
      final Object res = row.getProperty("result");
      final Object docs = row.getProperty("documents");
      return "result=" + res + " documents=" + docs;
    };
  }

  /** The Java API: the way the Python bindings call it (Exporter(db, file), setFormat, setOverwrite, setSettings). */
  static Body api(final boolean existing, final boolean overwrite, final String includeTypes, final String verbose) {
    return (db, n) -> {
      seed(db);
      final String file = "exports/api-" + n + ".jsonl.tgz";
      target = Paths.get(file).toAbsolutePath();
      if (existing) {
        new Exporter(db, file).setFormat("jsonl").setOverwrite(false).exportDatabase();
        insertDee(db);
      }
      before = state(target);

      final Exporter exporter = new Exporter(db, file);
      exporter.setFormat("jsonl");
      exporter.setOverwrite(overwrite);
      final Map<String, String> settings = new HashMap<>();
      if (includeTypes != null)
        settings.put("includeTypes", includeTypes);
      if (verbose != null)
        settings.put("verboseLevel", verbose);
      if (!settings.isEmpty())
        exporter.setSettings(settings);
      final Map<String, Object> stats = exporter.exportDatabase();
      return "documents=" + (stats == null ? "none" : String.valueOf(stats.get("documents")));
    };
  }

  // ---- helpers -----------------------------------------------------------------------------------------------------

  /** absent | SIZE/SHA256/NAMES | unreadable:CLASS */
  static String state(final Path f) {
    if (!Files.exists(f))
      return "absent";
    try {
      final byte[] bytes = Files.readAllBytes(f);
      final StringBuilder hex = new StringBuilder();
      for (final byte b : MessageDigest.getInstance("SHA-256").digest(bytes))
        hex.append(String.format("%02x", b));
      String names;
      try (final InputStream in = new GZIPInputStream(new ByteArrayInputStream(bytes))) {
        final String text = new String(in.readAllBytes(), StandardCharsets.UTF_8);
        final StringBuilder sb = new StringBuilder();
        for (final String name : UNIVERSE) {
          if (text.contains("\"" + name + "\"")) {
            if (sb.length() > 0)
              sb.append('|');
            sb.append(name);
          }
        }
        names = sb.length() == 0 ? "none" : sb.toString();
      } catch (final Exception e) {
        names = "unreadable:" + e.getClass().getSimpleName();
      }
      return bytes.length + "/" + hex + "/" + names;
    } catch (final Exception e) {
      return "unreadable:" + e.getClass().getSimpleName();
    }
  }

  static Result first(final Database db, final String sql) {
    try (final ResultSet rs = db.command("sql", sql)) {
      return rs.hasNext() ? rs.next() : null;
    }
  }

  static void exec(final Database db, final String sql) {
    try (final ResultSet rs = db.command("sql", sql)) {
      while (rs.hasNext())
        rs.next();
    }
  }

  static String describe(final Throwable t) {
    final StringBuilder sb = new StringBuilder(t.getClass().getSimpleName()).append(": ").append(t.getMessage());
    Throwable cause = t.getCause();
    for (int i = 0; cause != null && i < 2; i++, cause = cause.getCause())
      sb.append(" <- ").append(cause.getClass().getSimpleName()).append(": ").append(cause.getMessage());
    return oneLine(sb.toString());
  }

  static String oneLine(final String s) {
    final String t = String.valueOf(s).replace('\n', ' ').replace('\r', ' ').replace('\t', ' ').trim();
    return t.length() > 500 ? t.substring(0, 500) + "..." : t;
  }
}
