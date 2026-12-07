import com.arcadedb.*;
import com.arcadedb.database.*;
import com.arcadedb.database.Record;
import com.arcadedb.database.async.*;
import com.arcadedb.graph.*;
import com.arcadedb.schema.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

// java-ref-database.adoc: four examples copied from the page, one method each; javac output is the result.
public class JavaRefDatabaseExamples {
  // java-ref-database.adoc, code block starting at line 195
  void asyncQuery(Database db, Database database) throws Exception {
    db.async().query("sql", "select from User", new AsyncResultsetCallback() {
      @Override
      public boolean onNext(Result result) {
        System.out.println( "Name = " + result.getProperty("name"));
        return true;
      }

      @Override
      public void onError(Exception exception) {
        System.err.println("Error on executing the query: " + exception );
      }
    });
  }

  // java-ref-database.adoc, code block starting at line 636
  void iterateBucket(Database db, Database database) throws Exception {
    Iterator<Record> result = db.iterateBucket("Customer");
    while( result.hasNext() ){
      Record record = result.next();

      Integer age = (Integer) record.get("age");
      if (age =! null && age >= 21 )
        System.out.println("Found customer: " + record.get("name") );
    }
  }

  // java-ref-database.adoc, code block starting at line 755
  void lookupByRid(Database db, Database database) throws Exception {
    Vertex v = (Vertex) db.lookupByRID(new RID(db, "#3:47"));
  }

  // java-ref-database.adoc, code block starting at line 1079
  void transactionScope(Database db, Database database) throws Exception {
    db.transaction( new Database.TransactionScope() {
      @Override
      public void execute(Database database) {
        final MutableVertex v = database.newVertex("Author");
        v.set("name", "Jay");
        v.set("surname", "Miner");
        v.save();
      }
    });
  }
}
