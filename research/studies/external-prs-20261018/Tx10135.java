import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import java.util.concurrent.atomic.*;

public class Tx10135 {
  interface Thrower { void run() throws Throwable; }
  static void sneak(Throwable t) { Tx10135.<RuntimeException>sn(t); }
  @SuppressWarnings("unchecked") static <T extends Throwable> void sn(Throwable t) throws T { throw (T) t; }

  static void scenario(String dir, String name, Runnable inner) {
    try (DatabaseFactory f = new DatabaseFactory(dir + "/" + name.replaceAll("\\W", "_"))) {
      if (f.exists()) f.open().drop();
      Database db = f.create();
      db.getSchema().createDocumentType("R");
      String res;
      try {
        db.transaction(() -> {
          db.newDocument("R").set("k", "outer").save();
          try { runInner(db, name); } catch (Throwable ignore) { }
          boolean act = db.isTransactionActive();
          System.out.println("  [" + name + "] after inner: tx active=" + act + " nested=" + db.getNestedTransactions());
          db.newDocument("R").set("k", "outer2").save();
        });
        res = "outer committed, count=" + db.countType("R", true);
      } catch (Throwable t) { res = "outer FAILED " + t.getClass().getSimpleName() + ": " + t.getMessage() + " count=" + db.countType("R", true); }
      System.out.println("RESULT " + name + ": " + res);
      db.close();
    }
  }
  static void runInner(Database db, String name) {
    switch (name) {
      case "IllegalState": db.transaction(() -> { throw new IllegalStateException("boom"); }); break;
      case "Retryable": db.transaction(() -> { throw new ConcurrentModificationException("cme"); }); break;
      case "Error": db.transaction(() -> { throw new AssertionError("err"); }); break;
      case "Nested2": db.transaction(() -> db.transaction(() -> { throw new IllegalStateException("deep"); })); break;
      case "InnerCatches": db.transaction(() -> { try { throw new IllegalStateException("x"); } catch (IllegalStateException e) { } }); break;
      case "InnerWritesThenThrows": db.transaction(() -> { db.newDocument("R").set("k", "inner").save(); throw new IllegalStateException("x"); }); break;
      case "NoJoin": db.transaction(() -> { throw new IllegalStateException("nj"); }, false); break;
      case "BlockBeginLeak": db.transaction(() -> { db.begin(); throw new IllegalStateException("leak"); }); break;
    }
  }
  public static void main(String[] a) {
    for (String n : new String[]{"IllegalState","Retryable","Error","Nested2","InnerCatches","InnerWritesThenThrows","NoJoin","BlockBeginLeak"})
      scenario(a[0], n, null);
    // owned tx, block throws: must roll back and leave none active
    try (DatabaseFactory f = new DatabaseFactory(a[0] + "/owned")) {
      if (f.exists()) f.open().drop();
      Database db = f.create(); db.getSchema().createDocumentType("R");
      try { db.transaction(() -> { db.newDocument("R").set("k","o").save(); throw new IllegalStateException("o"); }); } catch (Throwable t) {}
      System.out.println("RESULT Owned: active=" + db.isTransactionActive() + " count=" + db.countType("R", true));
      db.close();
    }
  }
}
