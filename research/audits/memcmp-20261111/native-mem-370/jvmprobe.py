"""Which JVM options are in effect in the arcadedb-jvm wheel after create_database (one JSON line; run once, not a measurement)."""
import json
import sys

import arcadedb
import arcadedb.jvm as jv

out = {"backend": arcadedb.__backend__, "version": arcadedb.__version__}
raw = arcadedb.create_database(sys.argv[1] + "/adb")
out["jvm_config_python_side"] = list(getattr(jv, "_JVM_CONFIG", ()))
try:
    from jpype import JClass

    mf = JClass("java.lang.management.ManagementFactory")
    rt = JClass("java.lang.Runtime").getRuntime()
    out["java_version"] = str(JClass("java.lang.System").getProperty("java.version"))
    out["java_vm_name"] = str(JClass("java.lang.System").getProperty("java.vm.name"))
    out["input_arguments"] = [str(a) for a in mf.getRuntimeMXBean().getInputArguments()]
    out["max_memory_mib"] = int(rt.maxMemory()) / 1048576
    out["total_memory_mib"] = int(rt.totalMemory()) / 1048576
    out["free_memory_mib"] = int(rt.freeMemory()) / 1048576
    out["available_processors"] = int(rt.availableProcessors())
    out["gc"] = [str(b.getName()) for b in mf.getGarbageCollectorMXBeans()]
    diag = mf.getPlatformMXBean(JClass("com.sun.management.HotSpotDiagnosticMXBean"))
    opts = {}
    for name in ("UseSerialGC", "UseG1GC", "UseParallelGC", "UseCompressedOops", "UseCompressedClassPointers", "UseCompactObjectHeaders", "InitialHeapSize", "MaxHeapSize",
                 "MaxRAMPercentage", "MaxMetaspaceSize", "ReservedCodeCacheSize", "MaxDirectMemorySize", "CICompilerCount", "TieredStopAtLevel", "UseStringDeduplication",
                 "G1HeapRegionSize", "AOTCache", "AOTMode", "SharedArchiveFile", "UseSharedSpaces"):
        try:
            opts[name] = str(diag.getVMOption(name).getValue())
        except Exception as e:  # noqa: BLE001 - a flag this JVM does not have
            opts[name] = "n/a (%s)" % type(e).__name__
    out["vm_options"] = opts
    out["threads"] = int(mf.getThreadMXBean().getThreadCount())
except Exception as e:  # noqa: BLE001
    out["jpype_error"] = "%s: %s" % (type(e).__name__, e)
raw.close()
print(json.dumps(out))
