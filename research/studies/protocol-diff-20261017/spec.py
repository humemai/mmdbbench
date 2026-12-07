# REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
# Shared data spec: one document type (Doc), one vertex type (PV, same rows), edges (PE), numbers (Num), write target (Wr).
COLS = [("c_bool", "BOOLEAN"), ("c_byte", "BYTE"), ("c_short", "SHORT"), ("c_int", "INTEGER"), ("c_long", "LONG"),
        ("c_float", "FLOAT"), ("c_double", "DOUBLE"), ("c_dec", "DECIMAL"), ("c_str", "STRING"), ("c_bin", "BINARY"),
        ("c_date", "DATE"), ("c_dtm", "DATETIME"), ("c_dtu", "DATETIME_MICROS"), ("c_dtn", "DATETIME_NANOS"),
        ("c_list", "LIST"), ("c_map", "MAP"), ("c_emb", "EMBEDDED"), ("c_link", "LINK"), ("c_null", "STRING")]
NAMES = [c for c, _ in COLS]
LONGSTR = "é" * 69990 + "😀😀😀end"
ROWS = {
 1: dict(c_bool=True, c_byte=127, c_short=32767, c_int=2147483647, c_long=9223372036854775807, c_float="3.4028235E38",
         c_double="1.7976931348623157E308", c_dec="12345678901234567890123456789.123456789", c_str="héllo 世界 😀",
         c_bin=[0, 1, -2, -1], c_date="2026-10-17", c_dtm="2026-10-17T12:34:56.123Z", c_dtu="2026-10-17T12:34:56.123456Z",
         c_dtn="2026-10-17T12:34:56.123456789Z", c_list=[1, 2.5, "a", None, [1, 2], {"k": "v"}, True],
         c_map={"a": 1, "b": [1, 2], "c": {"d": None}, "e": 2.5, "f": "s"}, c_emb={"@type": "Emb", "x": 1, "y": "z", "n": None}),
 2: dict(c_bool=False, c_byte=-128, c_short=-32768, c_int=-2147483648, c_long=-9223372036854775808, c_float="1.4E-45",
         c_double="4.9E-324", c_dec="-0.000000000000000000000000001", c_str="", c_bin=[], c_date="1970-01-01",
         c_dtm="1969-12-31T23:59:59.999Z", c_dtu="1970-01-01T00:00:00.000001Z", c_dtn="1970-01-01T00:00:00.000000001Z",
         c_list=[], c_map={}),
 3: dict(c_float="NaN", c_double="Infinity", c_list=["x", "y"], c_map={"k": 9223372036854775807}, c_int=0, c_long=0, c_dec="0"),
 4: dict(c_float="Infinity", c_double="-Infinity", c_list=[1, 2, 3], c_int=1, c_long=1, c_dec="1"),
 5: dict(c_float="-0.0", c_double="-0.0", c_dec="0.00", c_int=2, c_long=2, c_str="line\ttab\nnl \\ ' \"q\""),
 6: dict(),
 7: dict(c_str="a\u0000b", c_dec="1E+3", c_int=3, c_long=3),
 8: dict(c_str="x😀y", c_dec="100", c_bool=False, c_int=4, c_long=4),
 9: dict(c_str=LONGSTR, c_dec="1.500", c_int=5, c_long=5),
 10: dict(c_dtm="2026-10-17T12:34:56.123+05:30", c_date="9999-12-31", c_dtu="9999-12-31T23:59:59.999999Z", c_int=6, c_long=6),
 11: dict(c_long=9007199254740993, c_double="9007199254740992", c_dec="0.1", c_float="0.1", c_int=7),
 12: dict(c_dec="99999999999999999999999999999999999999.99999999999999999999", c_double="1E-300", c_int=8, c_long=8),
 13: dict(c_dec="1E-400", c_float="1.17549435E-38", c_int=9, c_long=9, c_short=1, c_byte=1),
}
LINKS = {2: 1, 3: 2, 4: 1}   # id -> id it links to
NUMS = [(1, 1, "0.10", "0.1"), (2, 2, "0.20", "0.2"), (3, 4, "0.30", "0.3")]
EDGES = [(1, 2, 1.5, "ü", "2026-10-17T00:00:00.123456789Z"), (2, 3, "NaN", "", "1970-01-01T00:00:00.000000001Z"),
         (1, 3, "-0.0", "😀", "2026-10-17T00:00:00Z"), (3, 1, 2.0, "x", "2026-10-17T00:00:00.5Z")]
