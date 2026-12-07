import struct, numpy as np
from collections import Counter
gpu = open(r"D:\Games\CarWork\elegy\elegy_hi_gpu0_r34.bin", "rb").read()
def decode(g):
    hdr = struct.unpack_from("<20I", gpu, g)
    sl = sorted([(i, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[1])
    nv = (sl[1][1] - 0x80) // 8; off = {i: o for i, o in sl}
    bias = struct.unpack_from("<3f", gpu, g + 0x60); sc = struct.unpack_from("<3f", gpu, g + 0x70)
    P = []; M = []
    for v in range(nv):
        pw0, pw1 = struct.unpack_from("<2I", gpu, g + 0x80 + v * 8)
        P.append((bias[0] + sc[0] * (pw0 >> 8), bias[1] + sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)), bias[2] + sc[2] * (pw1 >> 16)))
        M.append(gpu[g + off[1] + v * 4 + 3])
    return np.array(P), np.array(M)
P24, M24 = decode(0); P15, M15 = decode(0x340880)
paint24 = P24[M24 == 0]; paint15 = P15  # padding verts repeat vertex 0
print("k24 paint verts", len(paint24), "bbox", paint24.min(0).round(2), paint24.max(0).round(2))
def region(p):
    x, y, z = p
    if y > 1.6: return "front"
    if y < -1.6: return "rear"
    return "middle"
for name, P in (("k15", paint15), ("k24", paint24)):
    c = Counter(region(p) + (" low" if p[2] < 0.25 else " high") for p in P)
    print(name, dict(sorted(c.items())))
box = lambda P: P[(np.abs(P[:, 0]) > 0.55) & (P[:, 1] > 1.6) & (P[:, 2] > 0.1) & (P[:, 2] < 0.5)]
print("front bumper corners: k15", len(box(paint15)), "k24", len(box(paint24)))
