public class Ver {
  public static void main(String[] a) throws Exception {
    System.out.println("version=" + com.arcadedb.Constants.getRawVersion() + " build=" + com.arcadedb.Constants.getBuildNumber() + " java=" + System.getProperty("java.version") + " flags=" + java.lang.management.ManagementFactory.getRuntimeMXBean().getInputArguments());
  }
}
