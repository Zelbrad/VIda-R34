"""R34 source triangles behind the rear seat (y < -0.95): which shader/group/bone, and where."""
import sys
sys.path.insert(0, r"D:\Games\CarWork")
from collections import Counter, defaultdict
import pack_r34_into_elegy as P
hi = P.load_r34_geoms(P.R34_HI_SYS, 0)
cnt = Counter(); box = defaultdict(lambda: [[9,9,9],[-9,-9,-9]])
for g in hi:
    vs, bs = g["verts"], g["bones"]
    for t in g["tris"]:
        c = [sum(vs[v][k] for v in t) / 3 for k in range(3)]
        if not (c[1] < -0.95 and abs(c[0]) < 0.75 and -0.05 < c[2] < 0.75): continue
        key = (g["shader"], g["gi"], bs[t[0]])
        cnt[key] += 1; b = box[key]
        for k in range(3): b[0][k] = min(b[0][k], c[k]); b[1][k] = max(b[1][k], c[k])
for k, n in sorted(cnt.items(), key=lambda kv: -kv[1]):
    b = box[k]
    print(k, n, "x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (b[0][0], b[1][0], b[0][1], b[1][1], b[0][2], b[1][2]))
