public class TzCheck {
  public static void main(String[] a) {
    System.out.println("default zone: " + java.util.TimeZone.getDefault().getID() + ", 1791000000000 ms as local: "
        + java.time.LocalDateTime.ofInstant(java.time.Instant.ofEpochMilli(1791000000000L), java.time.ZoneId.systemDefault()));
  }
}
