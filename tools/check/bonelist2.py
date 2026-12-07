import struct, sys, numpy as np
c0 = open(sys.argv[1], "rb").read(); c1 = open(sys.argv[2], "rb").read(); N = int(sys.argv[3]); PAR = int(sys.argv[4], 16); INV = int(sys.argv[5], 16)
flt = sys.argv[6].split(",")
c = c0 + c1
par = struct.unpack_from(f"<{N}h", c0, PAR)
for bi in range(N):
    p, = struct.unpack_from("<I", c0, 0x110 + bi * 0x50 + 0x30); o = p & 0x0fffffff
    nm = c[o:c.index(b"\0", o)].decode("ascii", "replace") if o < len(c) else "?"
    if not any(s in nm for s in flt): continue
    raw = np.array(struct.unpack_from("<16f", c0, INV + bi * 0x40)).reshape(4, 4); M = np.eye(4); M[:, :3] = raw[:, :3]
    w = np.linalg.inv(M)[3, :3]
    print(f"{bi:3d} par {par[bi]:4d} {nm:24s} ({w[0]:+.3f},{w[1]:+.3f},{w[2]:+.3f})")
