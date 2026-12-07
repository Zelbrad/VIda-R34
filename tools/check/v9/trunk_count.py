import sys
sys.path.insert(0, r"D:\Games\CarWork")
from collections import Counter
import pack_r34_into_elegy as P
hi = P.load_r34_geoms(P.R34_HI_SYS, 0)
INT_SH = {"sh_22", "sh_25", "sh_26", "sh_27", "sh_28", "vehicle_interior2", "vehicle_dash_emissive", "vehicle_decal"}
for ycut in (-1.10, -1.20, -1.28, -1.35):
    c_ = Counter()
    for g in hi:
        if g["shader"] not in INT_SH: continue
        vs = g["verts"]
        for t in g["tris"]:
            c = [sum(vs[v][k] for v in t) / 3 for k in range(3)]
            if c[1] < ycut and c[2] <= P.INT_CUT_Z: c_[(g["shader"], g["gi"])] += 1
    print(ycut, sum(c_.values()), dict(c_))
