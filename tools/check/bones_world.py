import struct, sys, numpy as np
from collections import Counter
path, INV, N, PAR = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3]), int(sys.argv[4], 16)
b = open(path, "rb").read()
par = struct.unpack_from(f"<{N}h", b, PAR)
W = []
for bi in range(N):
    raw = np.array(struct.unpack_from("<16f", b, INV + bi * 0x40)).reshape(4, 4); M = np.eye(4); M[:, :3] = raw[:, :3]
    try: W.append(np.linalg.inv(M)[3, :3])
    except Exception: W.append(np.array([np.nan] * 3))
W = np.array(W)
sel = [bi for bi in range(N) if np.isfinite(W[bi]).all() and (abs(W[bi][1]) > 1.6)]
kids = Counter(par)
for bi in sel:
    x, y, z = W[bi]
    print(f"bone {bi:3d} ({bi:#05x}) parent {par[bi]:4d} kids {kids.get(bi,0):3d} world ({x:+.3f},{y:+.3f},{z:+.3f})")
