import com.arcadedb.server.monitor.MetricMeter;

/**
 * MetricMeter.getRequestsPerSecondSinceLastAsked() on a meter that has never been asked: lastAskedTimestampInSecs
 * is 0, so diffInSecs is the epoch in seconds (~1.8e9) and the loop runs that many times. Times the first, second,
 * and third ask on fresh meters.
 *
 *   java -cp "lib/*" MeterFirstAsk.java
 */
public class MeterFirstAsk {
  public static void main(String[] args) {
    System.out.println("RESULT java " + System.getProperty("java.version") + ", engine " + com.arcadedb.Constants.getRawVersion()
        + " " + com.arcadedb.Constants.getBuildNumber());
    for (int m = 0; m < 3; m++) {
      final MetricMeter meter = new MetricMeter();
      meter.hit();
      final StringBuilder sb = new StringBuilder("RESULT fresh meter " + m + ":");
      for (int ask = 1; ask <= 3; ask++) {
        final long t = System.nanoTime();
        final float rate = meter.getRequestsPerSecondSinceLastAsked();
        sb.append(String.format(" ask %d %.1f ms (rate %.3f);", ask, (System.nanoTime() - t) / 1e6, rate));
      }
      System.out.println(sb);
    }
  }
}
