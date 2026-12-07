import struct, sys, os, numpy as np
from collections import Counter
sys.path.insert(0, r"D:\Games\CarWork")
gpu = open(r"D:\Games\CarWork\elegy\elegy_hi_gpu0_r34.bin", "rb").read()
def vb_slots(g):
    hdr = struct.unpack_from("<20I", gpu, g)
    sl = sorted([(i, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[1])
    nv = (sl[1][1] - 0x80) // 8
    return nv, {i: (o, (sl[j+1][1] - o) // nv if j + 1 < len(sl) else 8) for j, (i, o) in enumerate(sl)}
nv, s = vb_slots(0)
print("big draw mats:", Counter(gpu[s[1][0] + v*4 + 3] for v in range(nv)).most_common(5))
nv, s = vb_slots(0x6e00b0)
by = {}
for v in range(nv):
    b = struct.unpack_from("<H", gpu, 0x6e00b0 + s[8][0] + v*s[8][1])[0]
    a3 = gpu[0x6e00b0 + s[3][0] + v*4: 0x6e00b0 + s[3][0] + v*4 + 4].hex()
    by.setdefault(b, Counter())[a3] += 1
for b in (0x140, 0x146, 0x2e):
    print(f"bulbs bone {b:#x} slot3:", by.get(b, Counter()).most_common(2))
nv, s = vb_slots(0x767840)
by = {}
for v in range(nv):
    b = struct.unpack_from("<H", gpu, 0x767840 + s[8][0] + v*s[8][1])[0]
    a3 = gpu[0x767840 + s[3][0] + v*4: 0x767840 + s[3][0] + v*4 + 4].hex()
    by.setdefault(b, Counter())[a3] += 1
for b in (0x141, 0x147, 0x2f):
    print(f"lens bone {b:#x} slot3:", by.get(b, Counter()).most_common(2))
cpu = open(r"D:\Games\CarWork\elegy\elegy_hi_cpu0_r34.bin", "rb").read()
raw = np.array(struct.unpack_from("<16f", cpu, 0xca70 + 0x2e*0x40)).reshape(4, 4); M = np.eye(4); M[:, :3] = raw[:, :3]
print("0x2e world now", np.linalg.inv(M)[3, :3].round(3))
bad = 0; n = 0
for l in open(r"D:\Games\CarWork\ganado\patches.txt", encoding="utf-8"):
    l = l.strip()
    if not l or l.startswith("#"): continue
    f, off, sz, p = l.split("\t"); n += 1
    if not os.path.exists(p) or os.path.getsize(p) != int(sz): bad += 1
print("manifest entries", n, "bad", bad)
