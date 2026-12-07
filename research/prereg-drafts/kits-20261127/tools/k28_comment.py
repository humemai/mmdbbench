"""k28_comment.py KITDIR OUTFILE DATASUMS...: the registration comment of a kit, PREREG.md followed by the checksums recorded before any run.
Refuses a PREREG.md with an unfilled @PLACEHOLDER@ and a kit that does not verify."""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

kit, out = Path(sys.argv[1]), Path(sys.argv[2])
rules = (kit / "PREREG.md").read_text()
left = re.findall(r"@[A-Z_]+@", rules)
if left:
    raise SystemExit(f"unfilled placeholders: {left}")
subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=kit, check=True)
sums = hashlib.sha256((kit / "SHA256SUMS").read_bytes()).hexdigest()
data = "".join((kit / name).read_text() for name in sys.argv[3:])
text = (rules.rstrip("\n") + "\n\n**Checksums**, recorded before any run. The kit (these rules, the scripts, and the sources of that commit) is listed in its "
        f"`SHA256SUMS`, whose sha256 is `{sums}`. The data:\n\n```\n{data}```\n")
if ", " in text:
    raise SystemExit("the comment has an em dash")
out.write_text(text)
print(f"wrote {out} ({len(text)} characters), kit sums {sums}")
