import struct
from collections import Counter
from pathlib import Path
gpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin").read_bytes()
g = 0
hdr = struct.unpack_from("<20I", gpu, g)
slots = sorted([(i, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[1])
nv = (slots[1][1] - 0x80) // 8
off = {}
for j, (i, o) in enumerate(slots):
    off[i] = (o, (slots[j+1][1] - o) // nv if j + 1 < len(slots) else 8)
print("k24 strides", {i: s for i, (o, s) in off.items()})
c = Counter()
for v in range(nv):
    mat = gpu[g + off[1][0] + v*4 + 3]
    b = struct.unpack_from("<H", gpu, g + off[8][0] + v*8)[0]
    u0 = struct.unpack_from("<H", gpu, g + off[17][0] + v*8)[0]
    c[(mat, b, hex(u0 & 0x8000))] += 1
for (m, b, r), n in sorted(c.items(), key=lambda t: -t[1])[:30]:
    print(f"mat {m:#04x} bone {b:#05x} rigid {r}: {n}")
print("mat 0x17 bones:", Counter(b for (m, b, r), n in c.items() for _ in range(n) if m == 0x17).most_common(12))
