"""Old vs new 'behind the grille' paint test: render the front paint with flagged triangles black."""
import sys, math
sys.path.insert(0, r"D:\Games\CarWork"); sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
import pack_r34_into_elegy as P
from render import render, look
geoms = P.load_r34_geoms(P.R34_HI_SYS, 0)
g25 = [g for g in geoms if g["gi"] == 25][0]
sheet = [tuple(g25["verts"][i] for i in t) for t in g25["tris"]]
def sheet_y(x, z):
    for A, B, C in sheet:
        d = (B[0] - A[0]) * (C[2] - A[2]) - (C[0] - A[0]) * (B[2] - A[2])
        if abs(d) < 1e-9: continue
        l1 = ((x - A[0]) * (C[2] - A[2]) - (C[0] - A[0]) * (z - A[2])) / d
        l2 = ((B[0] - A[0]) * (z - A[2]) - (x - A[0]) * (B[2] - A[2])) / d
        if l1 >= 0 and l2 >= 0 and l1 + l2 <= 1:
            return A[1] + l1 * (B[1] - A[1]) + l2 * (C[1] - A[1])
    return None
def old(c):
    ys = sheet_y(c[0], c[2]); return ys is not None and c[1] < ys - 0.004
def new(tri, margin=0.012):
    for p in tri:
        ys = sheet_y(p[0], p[2])
        if ys is None or p[1] > ys - margin: return False
    return True
mode = sys.argv[1]
T, C = [], []
n_old = n_new = 0
for g in geoms:
    if g["shader"] != "vehicle_paint3": continue
    for t in g["tris"]:
        tri = [g["verts"][i] for i in t]
        c = [sum(p[k] for p in tri) / 3 for k in range(3)]
        if not (c[1] > 1.6 and c[2] < 0.5): continue
        if g["bones"][t[0]] not in ("misc_d", "bodyshell", "chassis"): f = False
        else: f = old(c) if mode == "old" else new(tri)
        n_old += f
        T.append(tri); C.append((20, 20, 20) if f else (200, 200, 205))
print(mode, "flagged", n_old)
O = r"renders"
render(np.array(T), np.array(C, float), look((0.0, 4.2, 0.25), (0.0, 2.2, 0.02)), f"{O}/bt_{mode}.png", fov=22)
render(np.array(T), np.array(C, float), look((0.25, 3.1, 0.35), (0.35, 2.2, -0.05)), f"{O}/bt_{mode}_lip.png", fov=18)
