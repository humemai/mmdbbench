// Standalone reproducer: GraalVM CE 25.4.4.1.1 native-image -O2 crashes compiling a jdk.incubator.vector dot product loop of the
// shape of jvector 4.0.2 PanamaVectorUtilSupport.dotProductPreferred (two FloatVector.zero accumulators, a loop that loads the
// next vectors before the fma of the current ones, an add, a one-vector loop, reduceLanes). No ArcadeDB, no jvector.
//   native-image -O2 --no-fallback --add-modules=jdk.incubator.vector DotRepro
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class DotRepro {
  static final VectorSpecies<Float> P = FloatVector.SPECIES_PREFERRED;

  // jvector shape: sum1/sum2 = zero; unrolled x2 loop with the loads for the next iteration issued before the fma
  static float dotPreferred(float[] a, int aoff, float[] b, int boff, int length) {
    FloatVector sum1 = FloatVector.zero(P);
    FloatVector sum2 = sum1;
    final int vl = P.length();
    if (length >= vl * 2) {
      length -= vl * 2;
      FloatVector a1 = FloatVector.fromArray(P, a, aoff);
      FloatVector b1 = FloatVector.fromArray(P, b, boff);
      FloatVector a2 = FloatVector.fromArray(P, a, aoff + vl);
      FloatVector b2 = FloatVector.fromArray(P, b, boff + vl);
      aoff += vl * 2;
      boff += vl * 2;
      while (length >= vl * 2) {
        length -= vl * 2;
        sum1 = a1.fma(b1, sum1);
        a1 = FloatVector.fromArray(P, a, aoff);
        b1 = FloatVector.fromArray(P, b, boff);
        sum2 = a2.fma(b2, sum2);
        a2 = FloatVector.fromArray(P, a, aoff + vl);
        b2 = FloatVector.fromArray(P, b, boff + vl);
        aoff += vl * 2;
        boff += vl * 2;
      }
      sum1 = a1.fma(b1, sum1);
      sum2 = a2.fma(b2, sum2);
    }
    sum1 = sum1.add(sum2);
    while (length >= vl) {
      length -= vl;
      sum1 = FloatVector.fromArray(P, a, aoff).fma(FloatVector.fromArray(P, b, boff), sum1);
      aoff += vl;
      boff += vl;
    }
    float res = sum1.reduceLanes(VectorOperators.ADD);
    float tail = 0;
    while (length > 0) {
      tail += a[aoff++] * b[boff++];
      length--;
    }
    return res + tail;
  }

  public static void main(String[] args) {
    int n = 128;
    float[] a = new float[n], b = new float[n];
    for (int i = 0; i < n; i++) { a[i] = i; b[i] = n - i; }
    double ref = 0;
    for (int i = 0; i < n; i++) ref += (double) a[i] * b[i];
    System.out.println("species=" + P.length() + " dot=" + dotPreferred(a, 0, b, 0, n) + " ref=" + ref);
  }
}
