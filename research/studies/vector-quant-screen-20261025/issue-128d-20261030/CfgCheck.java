import com.arcadedb.GlobalConfiguration;

/** Prints the search cache size the engine sees, so ab1536.sh can prove its -D setting reached the configuration. */
public class CfgCheck {
  public static void main(final String[] args) {
    System.out.println("CFG searchCacheSize=" + GlobalConfiguration.VECTOR_INDEX_SEARCH_CACHE_SIZE.getValueAsInteger());
  }
}
