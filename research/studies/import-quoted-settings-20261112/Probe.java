import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

/**
 * Back-tick quoted WITH setting names in the five SQL statements that carry a free-form settings map (engine API, no server).
 * Verification of ArcadeData/arcadedb#11367 (IMPORT DATABASE `parallel`) on the merge commit of PR 11441, and the same probe of
 * EXPORT DATABASE, BACKUP DATABASE, REBUILD TYPE and REBUILD INDEX, which the review of PR 11441 named for the same pattern.
 *
 * One fresh database per case. One line per case in the --out file:
 *   CASE <statement> <setting> quoted=true|false RESULT ok [EFFECT <what the statement did>]
 *   CASE <statement> <setting> quoted=true|false RESULT error:<message>
 * and PROBE (the identity of the engine) first, DONE last. stdout and stderr carry only the engine's own logging.
 *
 * usage: Probe --dir SCRATCH_DIR --out CASES_FILE [--label NAME] [--only SUBSTRING_OF_A_CASE_KEY]
 * EXPORT and BACKUP write below the working directory (exports/, backups/): run it in an empty directory.
 */
public class Probe {
  /** What a case does; returns the EFFECT text, throws when the statement is refused. */
  interface Body {
    String run(Database db, int n) throws Exception;
  }

  /** An IMPORT that answered result=FAIL (the statement does not throw for that, it reports it in the row). */
  static final class Fail extends Exception {
    Fail(final String message) {
      super(message);
    }
  }

  static final String[] NAMES = { "Ann", "Bob", "Cid" };

  static Path        root;
  static PrintWriter out;
  static String      only    = "";
  static int         planned = 0;
  static int         ran     = 0;
  static int         seq     = 0;

  public static void main(final String[] args) throws Exception {
    String dir = null;
    String outFile = null;
    String label = "probe";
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
      // IMPORT DATABASE, in the form of the PR test (no URL) and in the form of the issue (URL and documents setting)
      for (final boolean issueForm : new boolean[] { false, true }) {
        final String tag = issueForm ? "IMPORT-ISSUE" : "IMPORT";
        final String type = issueForm ? "Document" : "Doc";
        run(tag, "(none)", false, importBody(issueForm, type, null, false, null));
        run(tag, "parallel", false, importBody(issueForm, type, "parallel", false, "1"));
        run(tag, "parallel", true, importBody(issueForm, type, "parallel", true, "1"));
        run(tag, "commitEvery", false, importBody(issueForm, type, "commitEvery", false, "100"));
        run(tag, "commitEvery", true, importBody(issueForm, type, "commitEvery", true, "100"));
      }
      // does the quoted name reach the setting's own parser? a non-number value must give the number parser's refusal
      run("IMPORT", "parallel:non-number", true, importBody(false, "Doc", "parallel", true, "'abc'"));
      run("IMPORT", "commitEvery:non-number", false, importBody(false, "Doc", "commitEvery", false, "'abc'"));
      run("IMPORT", "commitEvery:non-number", true, importBody(false, "Doc", "commitEvery", true, "'abc'"));
      // a typo stays refused, and the refusal names the plain name
      run("IMPORT", "paralell:typo", false, importBody(false, "Doc", "paralell", false, "1"));
      run("IMPORT", "paralell:typo", true, importBody(false, "Doc", "paralell", true, "1"));
      // a setting name that is not an identifier at all (it has a dot): quoting is the only way to write it
      run("IMPORT", "arcadedb.typeDefaultBuckets", false, importBody(false, "Doc", "arcadedb.typeDefaultBuckets", false, "2"));
      run("IMPORT", "arcadedb.typeDefaultBuckets", true, importBody(false, "Doc", "arcadedb.typeDefaultBuckets", true, "2"));

      // EXPORT DATABASE: overwrite needs a second export to the same file to show whether it was applied
      for (final boolean quoted : new boolean[] { false, true }) {
        run("EXPORT", "overwrite", quoted, exportBody("overwrite", quoted, "true", true));
        run("EXPORT", "overwrite:false", quoted, exportBody("overwrite", quoted, "false", true));
        run("EXPORT", "includeTypes", quoted, exportBody("includeTypes", quoted, "'Doc'", false));
        run("EXPORT", "format", quoted, exportBody("format", quoted, "'jsonl'", false));
        run("EXPORT", "bogusSetting", quoted, exportBody("bogusSetting", quoted, "1", false));
      }

      // BACKUP DATABASE
      for (final boolean quoted : new boolean[] { false, true }) {
        run("BACKUP", "compressionLevel", quoted, backupBody("compressionLevel", quoted, "5"));
        run("BACKUP", "compressionThreads", quoted, backupBody("compressionThreads", quoted, "1"));
        run("BACKUP", "maxMBPerSecond", quoted, backupBody("maxMBPerSecond", quoted, "100"));
        run("BACKUP", "bogusSetting", quoted, backupBody("bogusSetting", quoted, "1"));
      }

      // REBUILD TYPE
      for (final boolean quoted : new boolean[] { false, true }) {
        run("REBUILD-TYPE", "batchSize", quoted, rebuildBody("REBUILD TYPE Doc", false, "batchSize", quoted, "100"));
        run("REBUILD-TYPE", "repartition", quoted, rebuildBody("REBUILD TYPE Doc", false, "repartition", quoted, "false"));
        run("REBUILD-TYPE", "bogusSetting", quoted, rebuildBody("REBUILD TYPE Doc", false, "bogusSetting", quoted, "1"));
      }

      // REBUILD INDEX (the * form: no index name to quote)
      for (final boolean quoted : new boolean[] { false, true }) {
        run("REBUILD-INDEX", "batchSize", quoted, rebuildBody("REBUILD INDEX *", true, "batchSize", quoted, "100"));
        run("REBUILD-INDEX", "maxAttempts", quoted, rebuildBody("REBUILD INDEX *", true, "maxAttempts", quoted, "3"));
        run("REBUILD-INDEX", "statsOnly", quoted, rebuildBody("REBUILD INDEX *", true, "statsOnly", quoted, "true"));
        run("REBUILD-INDEX", "bogusSetting", quoted, rebuildBody("REBUILD INDEX *", true, "bogusSetting", quoted, "1"));
      }
    } finally {
      out.println("DONE planned=" + planned + " ran=" + ran);
      out.close();
    }
    // the importer and the async executors may keep non-daemon threads alive
    System.exit(0);
  }

  // ---- case runner -------------------------------------------------------------------------------------------------

  static void run(final String statement, final String setting, final boolean quoted, final Body body) {
    final String key = statement + " " + setting + " quoted=" + quoted;
    planned++;
    if (!only.isEmpty() && !key.contains(only))
      return;
    ran++;
    final int n = ++seq;

    String result = "error:internal";
    String effect = "";
    Database db = null;
    DatabaseFactory factory = null;
    try {
      factory = new DatabaseFactory(root.resolve("db-" + n).toString());
      db = factory.create();
      effect = body.run(db, n);
      result = "ok";
    } catch (final Fail f) {
      result = "error:FAIL: " + oneLine(f.getMessage());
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
        out.println("TEARDOWN " + key + " " + describe(td));
      }
    }
    out.println("CASE " + key + " RESULT " + result + (result.equals("ok") ? " EFFECT " + oneLine(effect) : ""));
  }

  // ---- statements --------------------------------------------------------------------------------------------------

  static String key(final String setting, final boolean quoted) {
    return quoted ? "`" + setting + "`" : setting;
  }

  static Body importBody(final boolean issueForm, final String type, final String setting, final boolean quoted, final String value) {
    return (db, n) -> {
      final Path csv = root.resolve("docs-" + n + ".csv");
      Files.writeString(csv, "id,name\n1,Ann\n2,Bob\n3,Cid\n", StandardCharsets.UTF_8);
      final StringBuilder sql = new StringBuilder("IMPORT DATABASE ");
      if (issueForm)
        sql.append(csv.toUri()).append(' ');
      sql.append("WITH documents = '").append(csv.toUri()).append("', documentsFileType = 'csv', documentType = '").append(type)
          .append("'");
      if (setting != null)
        sql.append(", ").append(key(setting, quoted)).append(" = ").append(value);

      final Result row = first(db, sql.toString());
      final Object res = row.getProperty("result");
      if (!"OK".equals(res)) {
        final Object reason = row.getProperty("reason");
        throw new Fail(String.valueOf(reason));
      }
      return "count=" + db.countType(type, true) + " names=" + names(db, type);
    };
  }

  static Body exportBody(final String setting, final boolean quoted, final String value, final boolean exportFirst) {
    return (db, n) -> {
      seed(db, false);
      final String file = "ex-" + n + ".jsonl.tgz";
      if (exportFirst)
        exec(db, "EXPORT DATABASE file://" + file); // the file the case has to overwrite
      final Result row = first(db, "EXPORT DATABASE file://" + file + " WITH " + key(setting, quoted) + " = " + value);
      final Object res = row.getProperty("result");
      final Object docs = row.getProperty("documents");
      return "result=" + res + " documents=" + docs;
    };
  }

  static Body backupBody(final String setting, final boolean quoted, final String value) {
    return (db, n) -> {
      seed(db, false);
      final Result row = first(db, "BACKUP DATABASE 'bk-" + n + ".zip' WITH " + key(setting, quoted) + " = " + value);
      final Object res = row.getProperty("result");
      return "result=" + res;
    };
  }

  static Body rebuildBody(final String head, final boolean withIndex, final String setting, final boolean quoted, final String value) {
    return (db, n) -> {
      seed(db, withIndex);
      exec(db, head + " WITH " + key(setting, quoted) + " = " + value);
      return "count=" + db.countType("Doc", true);
    };
  }

  // ---- helpers -----------------------------------------------------------------------------------------------------

  /** A type Doc with three records (name Ann, Bob, Cid), optionally with an index on id. */
  static void seed(final Database db, final boolean withIndex) {
    exec(db, "CREATE DOCUMENT TYPE Doc");
    if (withIndex) {
      exec(db, "CREATE PROPERTY Doc.id INTEGER");
      exec(db, "CREATE INDEX ON Doc (id) NOTUNIQUE");
    }
    db.begin();
    for (int i = 0; i < NAMES.length; i++)
      exec(db, "INSERT INTO Doc SET id = " + (i + 1) + ", name = '" + NAMES[i] + "'");
    db.commit();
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

  static String names(final Database db, final String type) {
    final StringBuilder sb = new StringBuilder();
    try (final ResultSet rs = db.query("sql", "SELECT name FROM " + type + " ORDER BY name")) {
      while (rs.hasNext()) {
        final Object name = rs.next().getProperty("name");
        if (sb.length() > 0)
          sb.append('|');
        sb.append(name);
      }
    }
    return sb.toString();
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
    return t.length() > 400 ? t.substring(0, 400) + "..." : t;
  }
}
