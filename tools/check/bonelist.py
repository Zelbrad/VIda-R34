import struct, sys, numpy as np
d, name, N, PAR, INV = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4], 16), int(sys.argv[5], 16)
c0 = open(rf"D:\Games\CarWork\{d}\{name}_cpu0.bin", "rb").read(); c1 = open(rf"D:\Games\CarWork\{d}\{name}_cpu1.bin", "rb").read()
c = c0 + c1
par = struct.unpack_from(f"<{N}h", c0, PAR)
flt = sys.argv[6] if len(sys.argv) > 6 else ""
for bi in range(N):
    p, = struct.unpack_from("<I", c0, 0x110 + bi * 0x50 + 0x30)
    o = p & 0x0fffffff
    nm = c[o:c.index(b"\0", o)].decode("ascii", "replace") if p >> 28 == 5 and o < len(c) else "?"
    raw = np.array(struct.unpack_from("<16f", c0, INV + bi * 0x40)).reshape(4, 4); M = np.eye(4); M[:, :3] = raw[:, :3]
    w = np.linalg.inv(M)[3, :3]
    if flt and not any(s in nm for s in flt.split(",")): continue
    print(f"{bi:3d} {bi:#05x} par {par[bi]:4d} {nm:28s} ({w[0]:+.3f},{w[1]:+.3f},{w[2]:+.3f})")
