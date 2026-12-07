import re, sys
src, out = sys.argv[1], sys.argv[2]
lines = open(src, encoding='utf-8', errors='replace').read().split('\n')
start = lines.index('[MachCode]'); end = lines.index('[/MachCode]')
buf = bytearray(); base = None; notes = []
for ln in lines[start+1:end]:
    m = re.match(r'^\s+0x([0-9a-f]{16}): ((?:[0-9a-f]{2,4}(?: \| | )?)+)\s*$', ln)
    if not m: continue
    addr = int(m.group(1), 16)
    hx = m.group(2).replace('|', '').replace(' ', '')
    if base is None: base = addr
    assert addr - base == len(buf), (hex(addr), len(buf))
    buf += bytes.fromhex(hx)
open(out, 'wb').write(buf)
print(hex(base), len(buf))
