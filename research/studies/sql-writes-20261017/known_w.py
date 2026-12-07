# REMOVE WHEN: the sql-writes candidates are filed or dropped.
import re
def known(c):
    """statement shapes that hit the already filed #10186 (NOT LIKE on NULL, + / - with a NULL operand); tagged, not minimised"""
    a = c["arc"]
    if re.search(r"NOT \(.*\bLIKE\b", a) or re.search(r"\bNOT LIKE\b", a): return "NOT-LIKE"
    if c["tmpl"] in ("upd_arith_r", "upd_dbl") and re.search(r"[+-]", re.sub(r"-\d", "", a.split("SET", 1)[1])): return "PLUS-MINUS"
    return ""
