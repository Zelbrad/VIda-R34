import sys
sys.path.insert(0, r"D:\Games\CarWork")
from collections import Counter, defaultdict
import pack_r34_into_elegy as P
hi = P.load_r34_geoms(P.R34_HI_SYS, 0)
cnt = Counter(); box = defaultdict(lambda: [[9,9,9],[-9,-9,-9]])
for g in hi:
    vs = g["verts"]
    for t in g["tris"]:
        if g["bones"][t[0]] != "door_dside_f": continue
        c = [sum(vs[v][k] for v in t) / 3 for k in range(3)]
        if c[2] < 0.50: continue
        k = (g["shader"], g["gi"]); cnt[k] += 1; b = box[k]
        for j in range(3): b[0][j] = min(b[0][j], c[j]); b[1][j] = max(b[1][j], c[j])
for k, n in cnt.most_common():
    b = box[k]; print(k, n, "x %.3f..%.3f y %.2f..%.2f z %.3f..%.3f" % (b[0][0], b[1][0], b[0][1], b[1][1], b[0][2], b[1][2]))
