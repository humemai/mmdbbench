import com.arcadedb.database.*;

import java.util.*;

/** Extras for #9023 (PR #9127 claims): the other ARRAY_OF_* types, re-setting an equal array (new instance), changing the content
 *  or removing the property (still refused, message prints the content), a READONLY LIST / MAP holding an array, and openCypher SET.
 *  Usage: java Extra9023 DB_DIR */
public class Extra9023 {
  static Database db;

  static String attempt(Runnable r) {
    try {
      db.transaction(r::run);
      return "accepted";
    } catch (Exception e) {
      String m = String.valueOf(e.getMessage());
      return "refused (" + m.replaceAll("@[0-9a-f]+", "@...").replaceAll("\\s+", " ") + ")";
    }
  }

  static RID create(String type, String p, Object value) {
    final RID[] rid = new RID[1];
    db.transaction(() -> rid[0] = db.newDocument(type).set(p, value).set("note", "a").save().getIdentity());
    return rid[0];
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database d = new DatabaseFactory(args[0]).create()) {
      db = d;
      final Object[][] cases = { { "ARRAY_OF_SHORTS", new short[] { 1, 2 }, new short[] { 1, 2 }, new short[] { 7, 8 } },
          { "ARRAY_OF_LONGS", new long[] { 1, 2 }, new long[] { 1, 2 }, new long[] { 7, 8 } },
          { "ARRAY_OF_DOUBLES", new double[] { 0.5, 1.5 }, new double[] { 0.5, 1.5 }, new double[] { 7, 8 } },
          { "BINARY", new byte[] { 1, 2, 3 }, new byte[] { 1, 2, 3 }, new byte[] { 7, 8 } },
          { "ARRAY_OF_INTEGERS", new int[] { 1, 2 }, new int[] { 1, 2 }, new int[] { 7, 8 } } };
      for (Object[] c : cases) {
        final String t = "T_" + c[0];
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".p " + c[0] + " (readonly true)");
        final RID rid = create(t, "p", c[1]);
        System.out.println(c[0]);
        System.out.println("  SQL UPDATE of note:               " + attempt(() -> db.command("sql", "UPDATE " + rid + " SET note = 'b'").close()));
        System.out.println("  set(p, equal array, new instance): "
            + attempt(() -> db.lookupByRID(rid, true).asDocument().modify().set("p", c[2]).set("note", "c").save()));
        System.out.println("  set(p, other content):            "
            + attempt(() -> db.lookupByRID(rid, true).asDocument().modify().set("p", c[3]).save()));
        System.out.println("  remove(p):                        "
            + attempt(() -> {
              final MutableDocument m = db.lookupByRID(rid, true).asDocument().modify();
              m.remove("p");
              m.save();
            }));
        System.out.println("  stored p after the attempts:      " + db.lookupByRID(rid, true).asDocument().get("p").getClass().getSimpleName() + " "
            + arr(db.lookupByRID(rid, true).asDocument().get("p")) + ", note = " + db.lookupByRID(rid, true).asDocument().getString("note"));
      }
      // READONLY LIST and MAP holding an array
      db.command("sql", "CREATE DOCUMENT TYPE T_LIST");
      db.command("sql", "CREATE PROPERTY T_LIST.p LIST (readonly true)");
      final RID lr = create("T_LIST", "p", new ArrayList<>(List.of(new byte[] { 1, 2 })));
      System.out.println("LIST holding a byte[]");
      System.out.println("  SQL UPDATE of note:               " + attempt(() -> db.command("sql", "UPDATE " + lr + " SET note = 'b'").close()));
      System.out.println("  set(p, list with other bytes):    "
          + attempt(() -> db.lookupByRID(lr, true).asDocument().modify().set("p", new ArrayList<>(List.of(new byte[] { 7, 8 }))).save()));
      db.command("sql", "CREATE DOCUMENT TYPE T_MAP");
      db.command("sql", "CREATE PROPERTY T_MAP.p MAP (readonly true)");
      final RID mr = create("T_MAP", "p", new HashMap<>(Map.of("k", new int[] { 1, 2 })));
      System.out.println("MAP holding an int[]");
      System.out.println("  SQL UPDATE of note:               " + attempt(() -> db.command("sql", "UPDATE " + mr + " SET note = 'b'").close()));
      System.out.println("  set(p, map with other ints):      "
          + attempt(() -> db.lookupByRID(mr, true).asDocument().modify().set("p", new HashMap<>(Map.of("k", new int[] { 7, 8 }))).save()));
      // openCypher SET on a vertex with a READONLY array property
      db.command("sql", "CREATE VERTEX TYPE V_RO");
      db.command("sql", "CREATE PROPERTY V_RO.p ARRAY_OF_FLOATS (readonly true)");
      db.transaction(() -> db.newVertex("V_RO").set("p", new float[] { 0.1f, 0.2f }).set("name", "x").set("note", "a").save());
      System.out.println("openCypher SET n.note on a vertex with a READONLY ARRAY_OF_FLOATS: "
          + attempt(() -> db.command("opencypher", "MATCH (n:V_RO {name: 'x'}) SET n.note = 'b'").close()));
    }
  }

  static String arr(Object o) {
    if (o instanceof short[] a) return Arrays.toString(a);
    if (o instanceof long[] a) return Arrays.toString(a);
    if (o instanceof double[] a) return Arrays.toString(a);
    if (o instanceof byte[] a) return Arrays.toString(a);
    if (o instanceof int[] a) return Arrays.toString(a);
    if (o instanceof float[] a) return Arrays.toString(a);
    return String.valueOf(o);
  }
}
