# Oracle GraalVM 25.0.4 native-image crash on a build-time FFM downcall handle (repro, 2026-11-01)

Status: written, NOT built or run (laptop cores are scheduled; the builds are queued jobs). Nothing here is verified by a run yet.

Licence: Oracle GraalVM is used under its GFTC for internal evaluation only. Nothing built with it is published or shipped; the outputs stay under `$BUILD_SCRATCH/oracle-ffm-repro-20261101/`.

## The crash

Bindings native build (`--shared`, `-O3`, `-J-Dfastops.mode=1`, `--initialize-at-build-time=...cnative.FastMode,...cnative.FfmKernels`) with Oracle GraalVM 25.0.4+7.1 dies in analysis after about 10 s (log `$BUILD_SCRATCH/oracle-graalvm-eval-e353330c5c/img/O/build.log`, lines 125 to 173):

- `ParsingError` while parsing `FfmKernels.call(FfmKernels.java:35)`, reached from `NativeSimdOps.cosine_f32`.
- Cause: `NullPointerException` at `Objects.requireNonNull`, in `ValueSupplier.eagerValue`, from `SVMHostedValueProvider.readFieldValue`, from `ImageHeapScanner.readHostedFieldValue` / `createImageHeapInstance`, below `MethodTypeFlowBuilder.registerEmbeddedRoot`.
- The same source builds with GraalVM CE 25.4.4.1.1 (`25.0.4.1.1`).

## What FfmKernels does (source: `native/src/main/java/io/github/jbellis/jvector/vector/cnative/FfmKernels.java` and `FastMode.java` of the bindings, commit 4d012f3 of the `wt-oracle-eval-e353330c5c` worktree; copied unchanged into `shim/`)

`FfmKernels` is the bindings' own class (it is not in the jvector 4.0.2 jar; the jar only holds the jextract `NativeSimdOps`, as a Java 22 multi-release overlay). Line 35 is `if (FastMode.MODE == 1)`, the first statement of `call`; the next line reads the field that matters:

```java
static final MethodHandle UNBOUND = FastMode.MODE == 1
    ? Linker.nativeLinker().downcallHandle(DESC, Linker.Option.critical(true)) : null;   // line 25
...
return (float) UNBOUND.invokeExact(symbol, a, aoffset, b, boffset, length);               // line 36
```

So the special thing is: a `static final MethodHandle` created at build time by `Linker.downcallHandle(FunctionDescriptor, Option...)` (the address-less overload: the target address is an extra first argument), with `Linker.Option.critical(true)`, `DESC` using an `ADDRESS` layout with `withTargetLayout(sequenceLayout(Long.MAX_VALUE, JAVA_BYTE))`, constant-folded into `call` at analysis time. The class is initialized at build time and `FastMode.MODE` comes from `-J-Dfastops.mode=1` (the failing build had `NATIVE_IMAGE_OPTIONS=-J-Dfastops.mode=1`; with mode 0 `UNBOUND` is `null`, no handle exists). The NPE stack is the image-heap scanner reading the instance fields of a heap object, so the object is the `UNBOUND` handle (an embedded root of `call`), not the int `MODE`. Assumption: the line number 35 in the parsing context is the method's first line, not the `invokeExact` line.

## Hypothesis

Oracle's 25.0.4 builder cannot read one hosted field in the object graph of a build-time-created unbound (critical) downcall `MethodHandle` (hosted read yields no value, so `eagerValue` throws NPE), where CE's 25.4.4.1.1 builder can. Candidates inside the graph: the `critical(true)` option (a different `NativeEntryPoint` / `CallingSequence`), the open-ended `targetLayout`, the unbound shape itself, or any build-time-created downcall handle (a hidden class or substituted field in the handle's LambdaForm). The variants separate these.

## Variants (`build.sh TOOLCHAIN VARIANT`)

All variants are `javac` plus `native-image` with the host toolchain's own tools, `-O3 -march=compatibility --no-fallback --enable-native-access=ALL-UNNAMED`, `--initialize-at-build-time` for the two classes. The repro classes (`repro/repro/*.java`) use `strlen` from libc through `defaultLookup()`, no jvector.

| variant | mode | what it isolates |
|---|---|---|
| `unbound-shared` | 1 | the failing pattern at minimum size: unbound critical handle, build-time init, `@CEntryPoint`, `--shared` |
| `unbound-exe` | 1 | same `Kernels`, `main()`, plain executable: is `--shared` needed? (also runs the exe, expects `strlen(hello-ffm) = 9`) |
| `nocritical-shared` | 3 | unbound handle without `Linker.Option.critical`: is `critical(true)` the trigger? |
| `buildbound-shared` | 4 | handle bound to the `strlen` address at build time: is any build-time downcall handle enough? (a run would use a builder address, so only the build result counts) |
| `runtimebound-shared` | 2 | handle created at run time (the bindings' mode 2): control, expected to build everywhere |
| `mode0-shared` | 0 | static final is `null`: control, expected to build everywhere |
| `shim-shared` | 1 | the real `FfmKernels`/`FastMode` source from the bindings plus a tiny `@CEntryPoint` that calls `FfmKernels.call` (never executed; build only): checks that the minimal variant is not missing something of the real class |

Result per run: `$OUT/result.txt` and the last line of `build.log`: `RESULT <toolchain> <variant> ok|fail <first Error line>`. A failing build also gets a `== SIGNATURE same-as-bindings` line in the log when the `SVMHostedValueProvider.readFieldValue` frame appears, so a different crash is not mistaken for this one. A successful shared build is checked with `nm -D` for the exported symbol.

Output: `$BUILD_SCRATCH/oracle-ffm-repro-20261101/<toolchain>-<variant>/` (`build.log`, `img/`, `tmp/` as `TMPDIR`).

## Expected outcome if the hypothesis holds

| variant | ce | oracle |
|---|---|---|
| `unbound-shared` | ok | fail, same signature |
| `unbound-exe` | ok | fail, same signature (if it passes, `--shared` matters) |
| `nocritical-shared` | ok | fail (critical is not the trigger) or ok (critical is the trigger) |
| `buildbound-shared` | ok | fail (any build-time downcall handle) or ok (only the unbound shape) |
| `runtimebound-shared`, `mode0-shared` | ok | ok |
| `shim-shared` | ok | fail, same signature |

If `unbound-shared` builds on Oracle but `shim-shared` fails, the trigger is in something the minimal class lacks (for example the 24 other registered downcalls, `-O3` with `NativeSimdOps`, or `FastOps`), and the next step is to bisect the real class, not to file.

## What to file where

- CE builds and Oracle fails `unbound-shared` (and the controls are ok on both): an oracle/graal issue, with the sources in `repro/repro/`, the single command (`build.sh oracle unbound-shared`), both toolchain versions, and the stack from the log. Mention oracle/graal#12219 (the unbound-handle pattern our class follows). Include the stack trace of `SVMHostedValueProvider.readFieldValue` and the note that CE 25.4.4.1.1 passes.
- Only `shim-shared` fails on both or on Oracle while the minimal variants pass: not a toolchain issue yet; bisect the class (this is our code). A jvector note applies only if the failing part is in the jextract-generated `NativeSimdOps` of the jvector jar (which has the same `FunctionDescriptor` shape), which these variants do not exercise.
- Both toolchains fail the minimal variant: our reasoning is wrong about CE (the CE build of the bindings used mode 1 too); re-read the CE log first.

## Notes on running

- No container: the failure is in the analysis stage, before any C compilation, so the host toolchain is enough. A success needs the host C toolchain (checked present: gcc 15.2, `libz.a`, `libc.a`). The bindings build ran in a container (RHEL gcc 14.2) for glibc compatibility; that only matters for the shipped library, not for this repro. If a CE build fails in the C link step on the host, rerun in the same build image and say so.
- `build.sh` takes about 1 minute per variant for a minimal image, 1 to 2 cores (`--parallelism=2`), `-J-Xmx5g`.
- javac needs the `org.graalvm.sdk:nativeimage` jar for `@CEntryPoint`; `build.sh` reads it from the build's private m2 (`SDK_M2` overrides, version 25.4.4.1.1). The same jar is used for both toolchains.
