/*
 * Copyright DataStax, Inc.
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

package io.github.jbellis.jvector.bench;

import io.github.jbellis.jvector.vector.VectorUtil;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;
import org.openjdk.jmh.annotations.*;

import java.util.Random;
import java.util.concurrent.TimeUnit;

/**
 * Per-call cost of the single-pair float distance functions through {@link VectorUtil}, the way graph
 * construction and search call them: one fixed query against a shuffled pool of candidates.
 * The provider is chosen by the JVM flags, so one jar covers all three arms:
 * <ul>
 *   <li>native (Highway): the default on Linux x86-64 / AArch64 with JDK 22+, or {@code -Djvector.vectorization_provider=native}</li>
 *   <li>Panama: {@code -Djvector.enable_native_vectorization=false}</li>
 * </ul>
 * jv771: copy of the benchmark of the 2026-10-22 and 2026-11-03 runs; only the provenance line in setup() differs.
 * Run with {@code --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED}. Compare the same benchmark
 * from the jar built before and after a change. The score is time per distance call.
 */
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 3, time = 2)
@Measurement(iterations = 5, time = 2)
@Fork(2)
@State(Scope.Benchmark)
public class NativeDistanceBenchmark {
    private static final VectorTypeSupport VTS = VectorizationProvider.getInstance().getVectorTypeSupport();
    private static final int POOL = 4096;

    @Param({"128", "768", "1536"})
    public int dim;

    private VectorFloat<?> query;
    private VectorFloat<?>[] pool;

    @Setup(Level.Trial)
    public void setup() {
        Random rnd = new Random(42);
        query = randomVector(rnd);
        // Allocate in order, then shuffle the reference array: the walk is not sequential in memory.
        pool = new VectorFloat<?>[POOL];
        for (int i = 0; i < POOL; i++) {
            pool[i] = randomVector(rnd);
        }
        for (int i = POOL - 1; i > 0; i--) {
            int j = rnd.nextInt(i + 1);
            VectorFloat<?> t = pool[i];
            pool[i] = pool[j];
            pool[j] = t;
        }
        Prov.print("jmh", dim); // jv771: provider, jar and the mapped libjvector with its SHA-256, checked by study.py
    }

    private VectorFloat<?> randomVector(Random rnd) {
        float[] data = new float[dim];
        for (int i = 0; i < dim; i++) {
            data[i] = rnd.nextFloat() - 0.5f;
        }
        return VTS.createFloatVector(data);
    }

    @Benchmark
    @OperationsPerInvocation(POOL)
    public float squareL2() {
        float sum = 0;
        for (VectorFloat<?> v : pool) {
            sum += VectorUtil.squareL2Distance(query, v);
        }
        return sum;
    }

    @Benchmark
    @OperationsPerInvocation(POOL)
    public float dotProduct() {
        float sum = 0;
        for (VectorFloat<?> v : pool) {
            sum += VectorUtil.dotProduct(query, v);
        }
        return sum;
    }
}
