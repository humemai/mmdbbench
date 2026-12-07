# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# usage: python3 -I evict.py <dir>   drops the OS page cache of every file under <dir> (POSIX_FADV_DONTNEED; clean pages only, so sync first)
import os, sys
os.sync()
n = 0
for r, _, fs in os.walk(sys.argv[1]):
    for f in fs:
        fd = os.open(os.path.join(r, f), os.O_RDONLY)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED); os.close(fd); n += 1
print("evicted", n, "files")
