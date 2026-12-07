import sys
sys.path.insert(0, r"D:\Games\CarWork"); sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
import pack_r34_into_elegy as P
from stockdraw import decode_draw, W
hi = P.load_r34_geoms(P.R34_HI_SYS, 0)
for bn in ("door_dside_f",):
    pts = np.array([g["verts"][i] for g in hi for i in range(len(g["verts"])) if g["bones"][i] == bn and g["shader"] == "vehicle_paint3"])
    print("R34", bn, "x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f" % (pts[:,0].min(), pts[:,0].max(), pts[:,1].min(), pts[:,1].max(), pts[:,2].min(), pts[:,2].max()))
    for zl in np.arange(0.0, 0.8, 0.1):
        m = (pts[:,2] >= zl) & (pts[:,2] < zl + 0.1)
        if m.any(): print("   z %.1f  y %.3f..%.3f  x %.3f..%.3f" % (zl, pts[m,1].min(), pts[m,1].max(), pts[m,0].min(), pts[m,0].max()))
st = (W / "elegy_hi_gpu0.bin").read_bytes()
d = decode_draw(st, 0x67bc40, 0x7fbdf0); p = np.array(d["pos"]); b = np.array(d["bones"])
q = p[b == 0x44]
print("Elegy card 0x44 x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f" % (q[:,0].min(), q[:,0].max(), q[:,1].min(), q[:,1].max(), q[:,2].min(), q[:,2].max()))
for zl in np.arange(0.0, 0.8, 0.1):
    m = (q[:,2] >= zl) & (q[:,2] < zl + 0.1)
    if m.any(): print("   z %.1f  y %.3f..%.3f  x %.3f..%.3f" % (zl, q[m,1].min(), q[m,1].max(), q[m,0].min(), q[m,0].max()))
