"""What v8's in_cabin box took out of the R34 body groups (paint / mesh / badges), by region."""
import sys
sys.path.insert(0, r"D:\Games\CarWork")
from collections import Counter, defaultdict
import pack_r34_into_elegy as P
hi = P.load_r34_geoms(P.R34_HI_SYS, 0)
def in_cabin(c):
    return abs(c[0]) < 0.62 and -1.58 < c[1] < 0.95 and 0.0 < c[2] < P.INT_CUT_Z
INT_SH = {"sh_22", "sh_25", "sh_26", "sh_27", "sh_28", "vehicle_interior2", "vehicle_dash_emissive", "vehicle_decal"}
cnt = Counter(); box = defaultdict(lambda: [[9,9,9],[-9,-9,-9]])
for g in hi:
    if g["shader"] in INT_SH: continue
    if g["shader"] not in ("vehicle_paint3", "vehicle_mesh", "vehicle_badges"): continue
    vs, bs = g["verts"], g["bones"]
    for t in g["tris"]:
        c = [sum(vs[v][k] for v in t) / 3 for k in range(3)]
        if not in_cabin(c): continue
        reg = "cowl" if c[1] > 0.55 else ("rear" if c[1] < -0.95 else "mid")
        key = (reg, g["shader"], g["gi"], bs[t[0]])
        cnt[key] += 1
        b = box[key]
        for k in range(3):
            b[0][k] = min(b[0][k], c[k]); b[1][k] = max(b[1][k], c[k])
for k, n in sorted(cnt.items()):
    b = box[k]
    print(k, n, "x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (b[0][0], b[1][0], b[0][1], b[1][1], b[0][2], b[1][2]))
# glass extents
for g in hi:
    if g["gi"] in (47,):
        by = defaultdict(list)
        for i, v in enumerate(g["verts"]): by[g["bones"][i]].append(v)
        for bn, vv in by.items():
            print("glass", bn, "x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (min(v[0] for v in vv), max(v[0] for v in vv), min(v[1] for v in vv), max(v[1] for v in vv), min(v[2] for v in vv), max(v[2] for v in vv)))
