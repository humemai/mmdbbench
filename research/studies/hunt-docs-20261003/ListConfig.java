import com.arcadedb.*;
import java.io.*;
public class ListConfig {
  public static void main(String[] a) throws Exception {
    System.out.println("version=" + Constants.getRawVersion() + " build=" + Constants.getBuildNumber());
    try (PrintWriter pw = new PrintWriter(new FileWriter(a[1]))) {
      for (GlobalConfiguration g : GlobalConfiguration.values()) {
        Object d = g.getDefValue();
        pw.println(g.name() + "\t" + g.getKey() + "\t" + g.getType().getSimpleName() + "\t" + String.valueOf(d).replace("\t", " ").replace("\n", "\\n") + "\t" + g.isHidden());
      }
    }
  }
}
