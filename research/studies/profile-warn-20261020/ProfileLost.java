// REMOVE WHEN: see ProfileWarn.java.
// java -Darcadedb.profile=P ProfileLost.java: every setting whose value after the startup pass differs
// from its value once the same profile is set again at runtime (GlobalConfiguration.PROFILE.setValue), i.e. what the startup pass lost.
import com.arcadedb.GlobalConfiguration;
import java.util.*;
public class ProfileLost {
  public static void main(String[] a) {
    String p = GlobalConfiguration.PROFILE.getValueAsString();
    Map<String, Object> start = new LinkedHashMap<>();
    for (GlobalConfiguration c : GlobalConfiguration.values()) start.put(c.getKey(), c.getValue());
    GlobalConfiguration.PROFILE.setValue(p);
    int n = 0;
    for (GlobalConfiguration c : GlobalConfiguration.values())
      if (!Objects.equals(start.get(c.getKey()), c.getValue())) { n++; System.out.println("RESULT " + p + " " + c.getKey() + " startup=" + start.get(c.getKey()) + " profile=" + c.getValue()); }
    System.out.println("RESULT " + p + " lost=" + n + " engine=" + com.arcadedb.Constants.getVersion());
  }
}
