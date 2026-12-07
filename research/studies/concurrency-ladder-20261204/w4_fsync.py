"""W4: disk-write bound. Small appends to a file on the host's real disk, each followed by fsync (one commit per operation). Unit: commits. Reported separately."""
import os

import lcommon

cfg = lcommon.parse_args([("dir", "", str), ("rec", 4096, int), ("seed", 20261204, int)])
if not cfg["dir"]:
    raise SystemExit("--dir is required")
os.makedirs(cfg["dir"], exist_ok=True)
path = os.path.join(cfg["dir"], "w4-copy%d-%d.log" % (cfg["id"], os.getpid()))
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
buf = bytearray(os.urandom(cfg["rec"]))
state = [0]


def op():
    state[0] += 1
    buf[0:8] = state[0].to_bytes(8, "little")
    os.write(fd, buf)
    os.fsync(fd)


try:
    lcommon.run(cfg, "w4", op, 1, "commits", {"rec_bytes": cfg["rec"], "path_fs": os.path.realpath(cfg["dir"])})
finally:
    os.close(fd)
    os.unlink(path)
