"""Engine verts vs the PACKED hood (k15 bonnet bone + vent duct in k16): lowest clearance and where."""
import sys
sys.path.insert(0, r"D:\Games\CarWork"); sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
import pack_r34_into_elegy as P
from stockdraw import decode_draw, W
pk = (W / "elegy_hi_gpu0_r34.bin").read_bytes()
hood = []
for vb, ib in ((0x340880, 0x70ef50),):
    d = decode_draw(pk, vb, ib)
    hood += [np.array([d["pos"][i] for i in t]) for t in d["tris"] if len(set(t)) == 3 and d["bones"][t[0]] == 0x0b]
hood = np.array(hood)
print("hood tris", len(hood))
eng = P.stock_draw_part(W / "elegy_hi_gpu0.bin", 0x000000, 0x5f4c10, P.elegy_engine_tri)
V = np.array(eng[0]); B = np.array(eng[3])
# vectorised: for each engine vert, min hood z above it (any hood tri covering its xy)
A, Bv, C = hood[:, 0], hood[:, 1], hood[:, 2]
d = (Bv[:, 1] - C[:, 1]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - Bv[:, 0]) * (A[:, 1] - C[:, 1])
ok = np.abs(d) > 1e-12
A, Bv, C, d = A[ok], Bv[ok], C[ok], d[ok]
worst = []
for k in range(len(V)):
    x, y, z = V[k]
    l1 = ((Bv[:, 1] - C[:, 1]) * (x - C[:, 0]) + (C[:, 0] - Bv[:, 0]) * (y - C[:, 1])) / d
    l2 = ((C[:, 1] - A[:, 1]) * (x - C[:, 0]) + (A[:, 0] - C[:, 0]) * (y - C[:, 1])) / d
    l3 = 1 - l1 - l2
    m = (l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4)
    if not m.any(): continue
    hz = (l1 * A[:, 2] + l2 * Bv[:, 2] + l3 * C[:, 2])[m].min()
    worst.append((hz - z, x, y, z, B[k]))
worst.sort()
per = {}
for w in worst:
    if w[4] not in per: per[w[4]] = w
for b, w in sorted(per.items(), key=lambda kv: kv[1][0])[:15]: print(f"bone {b:4d} min clear {w[0]*100:+.1f} cm at ({w[1]:+.3f},{w[2]:+.3f},{w[3]:+.3f})")
