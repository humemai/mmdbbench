import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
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
import java.util.zip.GZIPInputStream;

/**
 * Extension of Probe.java (ADDENDUM-20261112.md): what a SECOND EXPORT DATABASE to a file that already exists does, with and without the
 * overwrite setting, and whether the file was really rewritten. Probe.java and its cases are untouched.
 *
 * Per case: a fresh database with three documents (Ann, Bob, Cid); the first export writes exports/x-N.jsonl.tgz; a fourth document (Dee) is
 * inserted; the second export is the statement under test. The state of the file (size, sha256, which of the four names its decompressed content
 * holds) is read BEFORE and AFTER the second export, whatever the answer of the statement was. The control case exports to a path that does not
 * exist yet.
 *
 * Output (the --out file), one line per case and per file state:
 *   CASE EXPORT-REWRITE &lt;variant&gt; quoted=true|false RESULT ok EFFECT result=OK documents=N | RESULT error:&lt;message&gt;
 *   FILE EXPORT-REWRITE &lt;variant&gt; quoted=true|false before=&lt;state&gt; after=&lt;state&gt;      state = absent | SIZE/SHA256/NAMES | unreadable:&lt;class&gt; | n/a
 * and PROBE first, DONE last.
 *
 * usage: ExportProbe --dir SCRATCH_DIR --out CASES_FILE [--label NAME] [--only SUBSTRING_OF_A_CASE_KEY]; run it in an empty working directory.
 */
public class ExportProbe {
  interface Body {
    String run(Database db, int n) throws Exception;
  }

  static final String   STATEMENT = "EXPORT-REWRITE";
  static final String[] NAMES     = { "Ann", "Bob", "Cid" };
  static final String[] NAMES4    = { "Ann", "Bob", "Cid", "Dee" };

  static Path        root;
  static PrintWriter out;
  static String      only    = "";
  static int         planned = 0;
  static int         ran     = 0;
  static int         seq     = 0;

  // set by the body of the running case, read by run() after it
  static Path   target = null;
  static String before = "n/a";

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
      // (a) the baseline: a second export with no WITH clause
      run("no-with", false, rewriteBody("no-with", false, true));
      // (b) overwrite = true (the control that the rewrite is detected), (c) overwrite = false, (d) the short name o = false
      for (final boolean quoted : new boolean[] { false, true }) {
        run("overwrite=true", quoted, rewriteBody("overwrite=true", quoted, true));
        run("overwrite=false", quoted, rewriteBody("overwrite=false", quoted, true));
        run("o=false", quoted, rewriteBody("o=false", quoted, true));
      }
      // control: overwrite = false on a path that does not exist yet
      for (final boolean quoted : new boolean[] { false, true })
        run("new-path:overwrite=false", quoted, rewriteBody("overwrite=false", quoted, false));
    } finally {
      out.println("DONE planned=" + planned + " ran=" + ran);
      out.close();
    }
    System.exit(0);
  }

  // ---- case runner -------------------------------------------------------------------------------------------------

  static void run(final String variant, final boolean quoted, final Body body) {
    final String key = STATEMENT + " " + variant + " quoted=" + quoted;
    planned++;
    if (!only.isEmpty() && !key.contains(only))
      return;
    ran++;
    final int n = ++seq;

    String result = "error:internal";
    String effect = "";
    Database db = null;
    DatabaseFactory factory = null;
    target = null;
    before = "n/a";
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
        out.println("TEARDOWN " + key + " " + describe(td));
      }
    }
    final String after = target == null ? "n/a" : state(target);
    out.println("FILE " + key + " before=" + before + " after=" + after);
    out.println("CASE " + key + " RESULT " + result + (result.equals("ok") ? " EFFECT " + oneLine(effect) : ""));
  }

  // ---- the case ----------------------------------------------------------------------------------------------------

  static String withClause(final String variant, final boolean quoted) {
    switch (variant) {
    case "no-with":
      return "";
    case "overwrite=true":
      return " WITH " + key("overwrite", quoted) + " = true";
    case "overwrite=false":
      return " WITH " + key("overwrite", quoted) + " = false";
    case "o=false":
      return " WITH " + key("o", quoted) + " = false";
    default:
      throw new IllegalArgumentException("unknown variant " + variant);
    }
  }

  static String key(final String setting, final boolean quoted) {
    return quoted ? "`" + setting + "`" : setting;
  }

  /** existing = true: export, insert Dee, export again with the clause. existing = false: one export to a new path with the clause. */
  static Body rewriteBody(final String variant, final boolean quoted, final boolean existing) {
    return (db, n) -> {
      exec(db, "CREATE DOCUMENT TYPE Doc");
      db.begin();
      for (int i = 0; i < NAMES.length; i++)
        exec(db, "INSERT INTO Doc SET id = " + (i + 1) + ", name = '" + NAMES[i] + "'");
      db.commit();

      final String file = "x-" + n + ".jsonl.tgz";
      target = Paths.get("exports", file).toAbsolutePath();
      if (existing) {
        exec(db, "EXPORT DATABASE file://" + file); // the first file: three documents
        db.begin();
        exec(db, "INSERT INTO Doc SET id = 4, name = 'Dee'");
        db.commit();
      }
      before = state(target);

      final Result row = first(db, "EXPORT DATABASE file://" + file + withClause(variant, quoted));
      final Object res = row.getProperty("result");
      final Object docs = row.getProperty("documents");
      return "result=" + res + " documents=" + docs;
    };
  }

  // ---- helpers -----------------------------------------------------------------------------------------------------

  /** absent | SIZE/SHA256/NAMES (names of Ann, Bob, Cid, Dee found as JSON strings in the decompressed content) | unreadable:CLASS */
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
        for (final String name : NAMES4) {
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
    return t.length() > 400 ? t.substring(0, 400) + "..." : t;
  }
}
