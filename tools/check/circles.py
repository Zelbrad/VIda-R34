import struct, numpy as np
gpu = open(r"D:\Games\CarWork\elegy\elegy_hi_gpu0_r34.bin", "rb").read()
def decode(g, nmax=None):
    hdr = struct.unpack_from("<20I", gpu, g)
    sl = sorted([(i, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[1])
    nv = (sl[1][1] - 0x80) // 8; off = {i: o for i, o in sl}
    st8 = (sl[[i for i, _ in sl].index(8) + 1][1] - off[8]) // nv
    bias = struct.unpack_from("<3f", gpu, g + 0x60); sc = struct.unpack_from("<3f", gpu, g + 0x70)
    P, B = [], []
    for v in range(nv):
        pw0, pw1 = struct.unpack_from("<2I", gpu, g + 0x80 + v * 8)
        P.append((bias[0] + sc[0] * (pw0 >> 8), bias[1] + sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)), bias[2] + sc[2] * (pw1 >> 16)))
        B.append(struct.unpack_from("<H", gpu, g + off[8] + v * st8)[0])
    return np.array(P), np.array(B)
for g, name in ((0x6e00b0, "bulbs"), (0x767840, "lenses")):
    P, B = decode(g)
    for b in sorted(set(B)):
        q = P[B == b]
        q = q[(q[:, 1] < -1.9)]
        if len(q) < 4: continue
        for side in (q[q[:, 0] < 0], q[q[:, 0] >= 0]):
            if len(side) < 4: continue
            lo, hi = side.min(0), side.max(0)
            print(f"{name} bone {b:#x} n={len(side):4d} centre {((lo+hi)/2).round(3)} size {(hi-lo).round(3)}")
