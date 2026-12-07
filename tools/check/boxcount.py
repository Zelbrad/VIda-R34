import sys
from collections import Counter
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
geoms = P.load_r34_geoms(P.R34_HI_SYS, 0)
box = [tuple(float(v) for v in a.split(":")) for a in sys.argv[1].split(",")]
cnt = Counter(); bb = {}
for g in geoms:
    for t in g["tris"]:
        c = [sum(g["verts"][i][k] for i in t) / 3 for k in range(3)]
        if all(box[k][0] < c[k] < box[k][1] for k in range(3)):
            key = (g["gi"], g["shader"], g["bones"][t[0]])
            cnt[key] += 1
            lo, hi = bb.get(key, ([9] * 3, [-9] * 3))
            bb[key] = ([min(lo[k], c[k]) for k in range(3)], [max(hi[k], c[k]) for k in range(3)])
for k, n in cnt.most_common(30):
    lo, hi = bb[k]
    print(f"g{k[0]:2d} {k[1]:24s} {k[2]:12s} {n:5d}  X[{lo[0]:+.3f},{hi[0]:+.3f}] Y[{lo[1]:+.3f},{hi[1]:+.3f}] Z[{lo[2]:+.3f},{hi[2]:+.3f}]")
