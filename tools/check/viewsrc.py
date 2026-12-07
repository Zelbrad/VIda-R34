"""Render the R34 GTA 5 source geoms (packer transform), colored by geom index; label list printed."""
import sys
sys.path.insert(0, r"D:\Games\CarWork"); sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
import pack_r34_into_elegy as P
from render import render, look
geoms = P.load_r34_geoms(P.R34_HI_SYS, 0)
O = r"renders"
view = sys.argv[1]; only = set(int(x) for x in sys.argv[2].split(",")) if len(sys.argv) > 2 and sys.argv[2] else None
PAL = [(230, 60, 60), (60, 200, 60), (60, 90, 230), (230, 200, 40), (200, 60, 200), (40, 200, 200), (240, 140, 30), (140, 80, 30),
       (160, 160, 160), (250, 250, 250), (100, 0, 160), (0, 120, 80)]
T, C, G = [], [], []
for g in geoms:
    if only and g["gi"] not in only: continue
    for t in g["tris"]:
        T.append([g["verts"][i] for i in t]); C.append(PAL[g["gi"] % len(PAL)]); G.append(g["gi"])
T = np.array(T); C = np.array(C, float); G = np.array(G)
cams = {
    "front": (look((0.0, 4.2, 0.25), (0.0, 2.2, 0.02)), ((-1, 1), (1.6, 2.6), (-0.4, 0.5))),
    "plate": (look((0.0, 3.0, 0.30), (0.0, 2.2, 0.17)), ((-1, 1), (1.6, 2.6), (-0.4, 0.5))),
    "shelf34": (look((0.7, 3.0, 0.75), (0.0, 2.15, 0.15)), ((-1, 1), (1.6, 2.6), (-0.4, 0.5))),
    "ventc": (look((-0.10, 2.05, 0.95), (-0.33, 1.43, 0.49)), ((-1, 1), (0.9, 2.0), (0.2, 0.8))),
    "ventt": (look((-0.33, 1.40, 1.25), (-0.33, 1.43, 0.49), up=(0, 1, 0)), ((-1, 1), (0.9, 2.0), (0.2, 0.8))),
    "lip": (look((0.0, 2.9, 0.25), (0.0, 2.2, -0.08)), ((-1, 1), (1.6, 2.6), (-0.4, 0.5))),
    "vent": (look((0.0, 0.6, 1.6), (0.0, 1.0, 0.6), up=(0, 1, 0)), ((-1, 1), (-0.5, 2.4), (-0.4, 1.0))),
    "bay": (look((0.0, 0.9, 2.0), (0.0, 1.5, 0.3), up=(0, 1, 0)), ((-1, 1), (0.6, 2.4), (-0.4, 1.0))),
}
cam, box = cams[view]
c = T.mean(1); m = np.ones(len(T), bool)
for k, (a, b) in enumerate(box): m &= (c[:, k] > a) & (c[:, k] < b)
if view == "bay":
    bon = np.array([any(True for _ in []) for _ in range(0)])
render(T[m], C[m], cam, f"{O}/src_{view}{'_' + sys.argv[2].replace(',', '-') if only else ''}.png", fov=24)
from collections import Counter
print(sorted(Counter(G[m]).items()))
print({gi: PAL[gi % len(PAL)] for gi in sorted(set(G[m]))})
