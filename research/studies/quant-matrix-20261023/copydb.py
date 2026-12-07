#!/usr/bin/env python3
"""copydb.py SRC DST: fresh copy of a database directory, then every file of the copy is flushed and dropped from the OS page cache (fsync + POSIX_FADV_DONTNEED).
Why: pages already cached on the host are not charged to a container's cgroup, so a warm copy would hide the memory cap. Stdlib only."""
import os, shutil, sys
src, dst = sys.argv[1:3]
shutil.rmtree(dst, ignore_errors=True)
shutil.copytree(src, dst)
for root, _, files in os.walk(dst):
    for f in files:
        fd = os.open(os.path.join(root, f), os.O_RDONLY)
        try:
            os.fsync(fd); os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        finally:
            os.close(fd)
