import sys
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
hi = P.load_r34_geoms(P.R34_HI_SYS, 0)
rows = []
for g in hi:
    if g["shader"] != "vehicle_paint3": continue
    vs, ns = g["verts"], g["norms"]
    for t in g["tris"]:
        c = [sum(vs[v][k] for v in t) / 3 for k in range(3)]; nz = sum(ns[v][2] for v in t) / 3
        if -1.85 < c[1] < 1.95: rows.append((nz, abs(c[0]), c[2]))
for thr in (-0.35, -0.6, -0.8):
    for xl in (9, 0.75, 0.70, 0.65):
        n = sum(1 for nz, ax, z in rows if nz < thr and ax < xl)
        print("nz <", thr, "|x| <", xl, ":", n)
