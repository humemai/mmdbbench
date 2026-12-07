// REMOVE WHEN: the low-ram profile warning (found 2026-10-20 by the low-RAM differential) is filed or dropped.
// java -Darcadedb.profile=low-ram ProfileWarn.java DIR [touch]: opens a new database and prints the page manager's max RAM and the
// configured MAX_PAGE_RAM; with "touch", GlobalConfiguration is loaded before the database is created.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.engine.PageManager;
public class ProfileWarn {
  public static void main(String[] a) {
    if (a.length > 1 && a[1].equals("touch")) System.out.println("RESULT touched profile=" + GlobalConfiguration.PROFILE.getValueAsString());
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    System.out.println("RESULT engine=" + com.arcadedb.Constants.getVersion() + " profile=" + GlobalConfiguration.PROFILE.getValueAsString()
        + " MAX_PAGE_RAM=" + GlobalConfiguration.MAX_PAGE_RAM.getValueAsLong() + "MB pageManager.maxRAM=" + PageManager.INSTANCE.getStats().maxRAM / 1024 / 1024 + "MB heap=" + Runtime.getRuntime().maxMemory() / 1024 / 1024 + "MB");
    db.drop();
  }
}
