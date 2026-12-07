public class Version {
  public static void main(String[] args) {
    System.out.println(com.arcadedb.Constants.getVersion() + " | " + com.arcadedb.Constants.class.getProtectionDomain().getCodeSource().getLocation());
  }
}
