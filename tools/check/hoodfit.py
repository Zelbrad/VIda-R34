"""Do the stock Elegy engine-bay parts fit under the R34 hood? Compare hood heights and part tops."""
import sys
sys.path.insert(0, r"D:\Games\CarWork"); sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
from collections import defaultdict
import pack_r34_into_elegy as P
from stockdraw import decode_draw, W
gpu = (W / "elegy_hi_gpu0.bin").read_bytes()
k15 = decode_draw(gpu, 0x340880, 0x70ef50)
k24 = decode_draw(gpu, 0x000000, 0x5f4c10)
def hood_tris_stock():
    out = []
    for t in k15["tris"]:
        if k15["bones"][t[0]] == 0x0b: out.append([k15["pos"][i] for i in t])
    return out
r34 = P.load_r34_geoms(P.R34_HI_SYS, 0)
def hood_tris_r34():
    return [[g["verts"][i] for i in t] for g in r34 if g["shader"] == "vehicle_paint3" for t in g["tris"] if g["bones"][t[0]] == "bonnet"]
def zmap(tris, x, y, mode=min):
    best = None
    for A, B, C in tris:
        if max(A[0], B[0], C[0]) < x or min(A[0], B[0], C[0]) > x or max(A[1], B[1], C[1]) < y or min(A[1], B[1], C[1]) > y: continue
        d = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
        if abs(d) < 1e-12: continue
        l1 = ((B[1] - C[1]) * (x - C[0]) + (C[0] - B[0]) * (y - C[1])) / d
        l2 = ((C[1] - A[1]) * (x - C[0]) + (A[0] - C[0]) * (y - C[1])) / d
        l3 = 1 - l1 - l2
        if min(l1, l2, l3) >= -1e-4:
            z = l1 * A[2] + l2 * B[2] + l3 * C[2]
            best = z if best is None else mode(best, z)
    return best
hs, hr = hood_tris_stock(), hood_tris_r34()
print("hood z (lowest surface): stock vs R34")
for y in (1.0, 1.2, 1.4, 1.6, 1.8, 1.95):
    row = []
    for x in (-0.5, -0.25, 0.0, 0.25, 0.5):
        a, b = zmap(hs, x, y), zmap(hr, x, y)
        row.append(f"{x:+.2f}:{a if a is None else round(a,3)}/{b if b is None else round(b,3)}")
    print(f" y={y:.2f} ", "  ".join(row))
ENG = {4, 29} | set(range(54, 66)) | set(range(89, 110)) | {184, 185, 186}
parts = defaultdict(list)
for t in k24["tris"]:
    b = k24["bones"][t[0]]
    if b not in ENG: continue
    c = np.mean([k24["pos"][i] for i in t], 0)
    if not (abs(c[0]) < 0.70 and 0.85 < c[1] < 2.10 and c[2] > -0.25): continue
    parts[b].append(t)
print("\nstock engine-bay parts: bone, tris, top z, clearance to R34 hood lowest surface over its verts")
tot = 0
for b, ts in sorted(parts.items()):
    vs = sorted({i for t in ts for i in t})
    P_ = np.array([k24["pos"][i] for i in vs])
    clear = []
    for p in P_[np.argsort(-P_[:, 2])[:40]]:
        h = zmap(hr, p[0], p[1])
        if h is not None: clear.append(h - p[2])
    tot += len(ts)
    print(f" {b:4d} t={len(ts):5d} X[{P_[:,0].min():+.2f},{P_[:,0].max():+.2f}] Y[{P_[:,1].min():+.2f},{P_[:,1].max():+.2f}] Z[{P_[:,2].min():+.2f},{P_[:,2].max():+.2f}] min clearance {min(clear) if clear else None}")
print("total", tot)
