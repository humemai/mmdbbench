"""gen.py SRC_VKERN OUTDIR: write one VKern.java per shape of the lane sum. 'cur' is the file of main, the others replace the three sum calls."""
import pathlib
import sys

src = pathlib.Path(sys.argv[1]).read_text()
out = pathlib.Path(sys.argv[2])
H = "FloatVector.SPECIES_128"
SHAPES = {
    "par": None,
    "cur": None,
    "unroll": "v = v.add(v.slice(4)); v = v.add(v.slice(2)); v = v.add(v.slice(1)); return v.lane(0);",
    "rearr": "v = v.add(v.rearrange(R4)); v = v.add(v.rearrange(R2)); v = v.add(v.rearrange(R1)); return v.lane(0);",
    "lane8": "return ((v.lane(0) + v.lane(4)) + (v.lane(2) + v.lane(6))) + ((v.lane(1) + v.lane(5)) + (v.lane(3) + v.lane(7)));",
    "rearr_lane": "v = v.add(v.rearrange(R4)); return (v.lane(0) + v.lane(2)) + (v.lane(1) + v.lane(3));",
    "half_lane": f"FloatVector w = ((FloatVector) v.reinterpretShape({H}, 0)).add((FloatVector) v.reinterpretShape({H}, 1)); return (w.lane(0) + w.lane(2)) + (w.lane(1) + w.lane(3));",
    "half_rearr": f"FloatVector w = ((FloatVector) v.reinterpretShape({H}, 0)).add((FloatVector) v.reinterpretShape({H}, 1)); w = w.add(w.rearrange(S2)); w = w.add(w.rearrange(S1)); return w.lane(0);",
    "swap_half": f"FloatVector w = (FloatVector) v.add(v.rearrange(R4)).reinterpretShape({H}, 0); return (w.lane(0) + w.lane(2)) + (w.lane(1) + w.lane(3));",
    "array": "float[] t = new float[8]; v.intoArray(t, 0); return ((t[0] + t[4]) + (t[2] + t[6])) + ((t[1] + t[5]) + (t[3] + t[7]));",
}
CONSTS = """    static final jdk.incubator.vector.VectorShuffle<Float> R4 = jdk.incubator.vector.VectorShuffle.fromValues(FloatVector.SPECIES_256, 4, 5, 6, 7, 0, 1, 2, 3);
    static final jdk.incubator.vector.VectorShuffle<Float> R2 = jdk.incubator.vector.VectorShuffle.fromValues(FloatVector.SPECIES_256, 2, 3, 0, 1, 6, 7, 4, 5);
    static final jdk.incubator.vector.VectorShuffle<Float> R1 = jdk.incubator.vector.VectorShuffle.fromValues(FloatVector.SPECIES_256, 1, 0, 3, 2, 5, 4, 7, 6);
    static final jdk.incubator.vector.VectorShuffle<Float> S2 = jdk.incubator.vector.VectorShuffle.fromValues(FloatVector.SPECIES_128, 2, 3, 0, 1);
    static final jdk.incubator.vector.VectorShuffle<Float> S1 = jdk.incubator.vector.VectorShuffle.fromValues(FloatVector.SPECIES_128, 1, 0, 3, 2);

"""
assert src.count("VKernels.hsum(s0.add(s1))") == 2 and src.count("VKernels.hsum(s0)") == 1
marker = "    static float dot(float[] a, int ao, float[] b, int bo, int n) {"
assert src.count(marker) == 1
for name, body in SHAPES.items():
    text = src
    if name == "par":
        text = text.replace("VKernels.hsum(s0.add(s1))", "s0.add(s1).reduceLanes(VectorOperators.ADD)").replace("VKernels.hsum(s0)", "s0.reduceLanes(VectorOperators.ADD)")
    elif body is not None:
        text = text.replace("VKernels.hsum(", "laneSum(")
        text = text.replace(marker, CONSTS + f"    private static float laneSum(FloatVector v) {{\n        {body}\n    }}\n\n" + marker)
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "VKern.java").write_text(text)
print(" ".join(SHAPES))
