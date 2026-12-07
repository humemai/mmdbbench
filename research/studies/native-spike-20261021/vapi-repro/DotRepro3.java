// Standalone reproducer DotRepro3 (control: second implementation never instantiated): GraalVM CE 25.4.4.1.1 native-image -O2 fails compiling DotRepro3.dotProductPreferred (jdk.incubator.vector).
// Same shape as jvector 4.0.2 PanamaVectorUtilSupport.dotProductPreferred: VectorFloat interface with two implementations, a checkcast to
// the array-backed one before FloatVector.fromArray, two FloatVector.zero accumulators, a software-pipelined loop, reduceLanes, an interface tail loop.
//   native-image -O2 --no-fallback --add-modules=jdk.incubator.vector DotRepro3
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class DotRepro3 {
  interface Vec { float get(int i); }
  static final class ArrVec implements Vec {
    final float[] a;
    ArrVec(float[] a) { this.a = a; }
    public float get(int i) { return a[i]; }
    float[] arr() { return a; }
  }
  static final class OtherVec implements Vec {   // a second implementation, reachable (jvector: MemorySegmentVectorFloat)
    final float[] a;
    OtherVec(float[] a) { this.a = a; }
    public float get(int i) { return a[i]; }
  }
  static final VectorSpecies<Float> P = FloatVector.SPECIES_PREFERRED;

  static FloatVector load(Vec v, int off) {
    return FloatVector.fromArray(P, ((ArrVec) v).arr(), off);
  }

  static float dotPreferred(Vec a, int aoff, Vec b, int boff, int length) {
    FloatVector sum1 = FloatVector.zero(P);
    FloatVector sum2 = sum1;
    final int vl = P.length();
    if (length >= vl * 2) {
      length -= vl * 2;
      FloatVector a1 = load(a, aoff), b1 = load(b, boff), a2 = load(a, aoff + vl), b2 = load(b, boff + vl);
      aoff += vl * 2; boff += vl * 2;
      while (length >= vl * 2) {
        length -= vl * 2;
        sum1 = a1.fma(b1, sum1); a1 = load(a, aoff); b1 = load(b, boff);
        sum2 = a2.fma(b2, sum2); a2 = load(a, aoff + vl); b2 = load(b, boff + vl);
        aoff += vl * 2; boff += vl * 2;
      }
      sum1 = a1.fma(b1, sum1);
      sum2 = a2.fma(b2, sum2);
    }
    sum1 = sum1.add(sum2);
    while (length >= vl) {
      length -= vl;
      sum1 = load(a, aoff).fma(load(b, boff), sum1);
      aoff += vl; boff += vl;
    }
    float res = sum1.reduceLanes(VectorOperators.ADD);
    float tail = 0;
    while (length > 0) { tail += a.get(aoff++) * b.get(boff++); length--; }
    return res + tail;
  }

  public static void main(String[] args) {
    int n = 128;
    float[] x = new float[n], y = new float[n];
    for (int i = 0; i < n; i++) { x[i] = i; y[i] = n - i; }
    Vec a = new ArrVec(x), b = new ArrVec(y);
    System.out.println("species=" + P.length() + " dot=" + dotPreferred(a, 0, b, 0, n));
  }
}
