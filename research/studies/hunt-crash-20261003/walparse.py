#!/usr/bin/env python3
"""Reads ArcadeDB WAL files (txlog_*.wal): [txId:8][ts:8][segments:4][segmentSize:4] { [fileId:4][page:4][from:4][to:4][version:4][pageSize:4][delta] }* [segmentSize:4][magic:8]. Big endian."""
import struct, sys, glob, os
MAGIC = 9371515385058702

def parse(path):
    """returns list of dicts {tx, start, end, pages:[(fileId, page, from, to, version, pageSize)]} for every intact record, stops at the first bad one"""
    data = open(path, 'rb').read()
    pos, out = 0, []
    while pos + 24 <= len(data):
        tx, ts, nseg, segsz = struct.unpack_from('>qqii', data, pos)
        start = pos
        p = pos + 24
        pages = []
        ok = True
        for _ in range(nseg):
            if p + 24 > len(data):
                ok = False
                break
            fid, pg, a, b, ver, psz = struct.unpack_from('>iiiiii', data, p)
            p += 24
            n = b - a + 1
            if n <= 0 or p + n > len(data):
                ok = False
                break
            p += n
            pages.append((fid, pg, a, b, ver, psz))
        if not ok or p + 12 > len(data):
            break
        s2, magic = struct.unpack_from('>iq', data, p)
        if magic != MAGIC or s2 != segsz:
            break
        p += 12
        out.append({'tx': tx, 'start': start, 'end': p, 'pages': pages})
        pos = p
    return out, len(data), pos

if __name__ == '__main__':
    for f in sorted(glob.glob(sys.argv[1] + '/*.wal')):
        recs, size, end = parse(f)
        print(os.path.basename(f), 'size', size, 'intact records', len(recs), 'parsed to', end, 'first tx', recs[0]['tx'] if recs else None, 'last tx', recs[-1]['tx'] if recs else None)
