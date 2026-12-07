"""Front arch: the R34 fender's arch edge (open paint edges) vs the Elegy arch liners (bones 2/3) x."""
import sys
sys.path.insert(0, r"D:\Games\CarWork")
from collections import Counter
import numpy as np
import pack_r34_into_elegy as P
hi = P.load_r34_geoms(P.R34_HI_SYS, 0)
for side, sgn in (("R", 1), ("L", -1)):
    pts = []
    for g in hi:
        if g["shader"] != "vehicle_paint3": continue
        vs = g["verts"]; ec = Counter()
        for t in g["tris"]:
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                ec[(min(a, b), max(a, b))] += 1
        for (a, b), n in ec.items():
            if n != 1: continue
            for v in (a, b):
                p = vs[v]
                if sgn * p[0] > 0.55 and 0.85 < p[1] < 1.95 and -0.05 < p[2] < 0.55: pts.append(p)
    pts = np.array(pts)
    print(side, "R34 open paint edges near front arch:", len(pts))
    for ylo in np.arange(0.9, 1.95, 0.1):
        m = (pts[:, 1] >= ylo) & (pts[:, 1] < ylo + 0.1)
        if m.any(): print("  y %.1f..%.1f  |x| %.3f..%.3f  z %.2f..%.2f" % (ylo, ylo + 0.1, np.abs(pts[m, 0]).min(), np.abs(pts[m, 0]).max(), pts[m, 2].min(), pts[m, 2].max()))
stock = P.Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin")
v, n, t, bn, a = P.stock_draw_part(stock, 0x000000, 0x5f4c10, lambda b3, P3, m3: b3[0] in (2, 3))
v = np.array(v); bn = np.array(bn)
print("liner verts", len(v), "tris", len(t))
for b in (2, 3):
    vv = v[bn == b]
    print("bone", b, "x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f" % (vv[:,0].min(), vv[:,0].max(), vv[:,1].min(), vv[:,1].max(), vv[:,2].min(), vv[:,2].max()))
    ax = np.abs(vv[:, 0])
    for lim in (0.70, 0.74, 0.78, 0.80, 0.82, 0.84, 0.86):
        print("   |x| >", lim, (ax > lim).sum())
    print("   raw keys", Counter(k for i in np.where(bn == b)[0][:200] for k in a[i].keys()))
