import sys
sys.path.insert(0, r"D:\Games\CarWork")
from collections import Counter, defaultdict
import pack_r34_into_elegy as P
hi = P.load_r34_geoms(P.R34_HI_SYS, 0)
INT_SH = {"sh_22", "sh_25", "sh_26", "sh_27", "sh_28", "vehicle_interior2", "vehicle_dash_emissive", "vehicle_decal"}
cnt = Counter(); box = defaultdict(lambda: [[9,9,9],[-9,-9,-9]])
for g in hi:
    if g["shader"] not in INT_SH: continue
    vs = g["verts"]
    for t in g["tris"]:
        c = [sum(vs[v][k] for v in t) / 3 for k in range(3)]
        if 0.60 < c[2] <= P.INT_CUT_Z and abs(c[0]) > 0.40 and c[1] > -0.1:
            k = (g["shader"], g["gi"], g["bones"][t[0]]); cnt[k] += 1; b = box[k]
            for j in range(3): b[0][j] = min(b[0][j], c[j]); b[1][j] = max(b[1][j], c[j])
for k, n in cnt.most_common():
    b = box[k]; print(k, n, "x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (b[0][0], b[1][0], b[0][1], b[1][1], b[0][2], b[1][2]))
