"""Distance from each taillight lens vertex to the nearest bulb (emissive) surface point, packed HI + MID."""
import sys
sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
from stockdraw import decode_draw, W
for f, lens, bulb in (("elegy_hi_gpu0_r34.bin", (0x767840, 0x8251b0), (0x6e00b0, 0x8109d0)),
                      ("elegy_mid_gpu0_r34.bin", (0x76eb00, 0x849730), (0x713590, 0x835b80))):
    g = (W / f).read_bytes()
    L = decode_draw(g, *lens); E = decode_draw(g, *bulb)
    lp = np.array(L["pos"]); ep = np.array(E["pos"])
    lt = [t for t in L["tris"] if len(set(t)) == 3]; et = [t for t in E["tris"] if len(set(t)) == 3]
    lv = sorted({i for t in lt for i in t}); ev = sorted({i for t in et for i in t})
    lp = lp[lv]; ep = ep[ev]
    rear_l = lp[lp[:, 1] < -1.9]; rear_e = ep[ep[:, 1] < -1.9]
    # sample the bulb surfaces densely: triangle centroids + vertices
    ec = np.array([np.array(E["pos"])[list(t)].mean(0) for t in et]); ec = ec[ec[:, 1] < -1.9]
    pts = np.concatenate([rear_e, ec])
    d = np.array([np.sqrt(((pts - p) ** 2).sum(1)).min() for p in rear_l])
    dy = np.array([(p[1] - pts[np.argmin(((pts - p) ** 2).sum(1)), 1]) for p in rear_l])
    print(f, "lens verts", len(rear_l), "bulb pts", len(pts))
    print("   nearest-distance mm: min %.2f p10 %.2f median %.2f p90 %.2f" % tuple(np.percentile(d, [0, 10, 50, 90]) * 1000))
    print("   lens behind bulb (dy>0) count", int((dy > 0).sum()), "within 1 mm", int((d < 0.001).sum()), "within 3 mm", int((d < 0.003).sum()))
