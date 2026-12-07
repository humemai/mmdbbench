/*
 * Prototype for a columnar insert in the Python bindings (hunt perf-docs-ingest-20261004, not shipped):
 * each column crosses JPype as one Java array (long[] / double[] from a numpy buffer, String[] from a list),
 * and the rows are built Java-side with typed values, committing every commitEvery records.
 */
package perfdocs;

import com.arcadedb.database.Database;
import com.arcadedb.database.MutableDocument;

public final class ColumnBatcher {
  private ColumnBatcher() {
  }

  public static long insertColumns(final Database db, final String typeName, final String[] names, final Object[] columns,
      final int n, final int commitEvery) {
    final int k = names.length;
    final boolean wasActive = db.isTransactionActive();
    if (!wasActive)
      db.begin();
    try {
      for (int i = 0; i < n; i++) {
        final MutableDocument doc = db.newDocument(typeName);
        for (int c = 0; c < k; c++) {
          final Object col = columns[c];
          final Object v;
          if (col instanceof long[] a)
            v = a[i];
          else if (col instanceof double[] a)
            v = a[i];
          else
            v = ((Object[]) col)[i];
          doc.set(names[c], v);
        }
        doc.save();
        if (!wasActive && commitEvery > 0 && (i + 1) % commitEvery == 0) {
          db.commit();
          db.begin();
        }
      }
      if (!wasActive)
        db.commit();
    } catch (final Throwable e) {
      if (!wasActive && db.isTransactionActive())
        db.rollback();
      throw e;
    }
    return n;
  }
}
