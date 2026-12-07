import com.arcadedb.database.*;
import com.arcadedb.schema.*;
import java.util.*;

// java-schema.adoc, "Creating many types at once": "If a statement fails, the changes before it are kept and the exception is rethrown."
public class BulkChangeFailure {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    final Database db0 = f.create();
    Database db = db0;
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    try {
      db0.getSchema().bulkChange(() -> {
        for (String name : List.of("Customer", "Order", "Product", "Customer")) {
          db0.getSchema().createDocumentType(name).createProperty("id", Type.LONG);
          db0.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, name, "id");
        }
      });
      System.out.println("bulkChange returned");
    } catch (Throwable t) {
      System.out.println("rethrown: " + t.getClass().getName() + ": " + t.getMessage());
    }
    System.out.println("in memory: Customer=" + db.getSchema().existsType("Customer") + " Order=" + db.getSchema().existsType("Order") + " Product=" + db.getSchema().existsType("Product"));
    db.close();
    db = f.open();
    System.out.println("after reopen: Customer=" + db.getSchema().existsType("Customer") + " Order=" + db.getSchema().existsType("Order") + " Product=" + db.getSchema().existsType("Product"));
    System.out.println("after reopen: indexes=" + java.util.Arrays.stream(db.getSchema().getIndexes()).map(i -> i.getName()).sorted().toList());
    db.close();
  }
}
