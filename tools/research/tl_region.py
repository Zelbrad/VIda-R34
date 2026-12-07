"""R34 HI tris in the rear round-taillight region, per (gi, shader, bone), with bbox (Elegy space)."""
import sys
from collections import Counter
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
geoms = P.load_r34_geoms(P.R34_HI_SYS, 0)
cnt = Counter(); bb = {}
for g in geoms:
    vs, bs = g["verts"], g["bones"]
    for t in g["tris"]:
        c = tuple(sum(vs[i][k] for i in t) / 3 for k in range(3))
        if c[0] < -0.35 and c[1] < -1.95 and 0.20 < c[2] < 0.60:
            key = (g["gi"], g["shader"], bs[t[0]])
            cnt[key] += 1
            lo, hi = bb.get(key, ([9] * 3, [-9] * 3))
            bb[key] = ([min(lo[k], c[k]) for k in range(3)], [max(hi[k], c[k]) for k in range(3)])
for key, n in cnt.most_common(40):
    lo, hi = bb[key]
    print(f"  g{key[0]:2d} {key[1]:24s} {key[2]:14s} {n:5d} tris  X[{lo[0]:+.3f},{hi[0]:+.3f}] Y[{lo[1]:+.3f},{hi[1]:+.3f}] Z[{lo[2]:+.3f},{hi[2]:+.3f}]")
print(sorted(geoms[0].keys()))
