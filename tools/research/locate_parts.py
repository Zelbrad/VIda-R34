"""Where the user's problem parts sit in the R34 HI mesh: tri counts per (gi, shader, bone) inside given boxes (Elegy space)."""
import sys
from collections import Counter
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
geoms = P.load_r34_geoms(P.R34_HI_SYS, 0)
BOXES = {
    "bonnet tris (any shader)": lambda c, b: b == "bonnet",
    "headlight L box": lambda c, b: -0.86 < c[0] < -0.40 and 1.80 < c[1] < 2.20 and 0.18 < c[2] < 0.45,
    "rear bumper lights": lambda c, b: 0.35 < abs(c[0]) < 0.85 and c[1] < -2.05 and -0.05 < c[2] < 0.30 and b in ("misc_e", "chassis", "bodyshell", "boot"),
}
for label, f in BOXES.items():
    cnt = Counter(); bb = {}
    for g in geoms:
        vs, bs = g["verts"], g["bones"]
        for t in g["tris"]:
            c = tuple(sum(vs[i][k] for i in t) / 3 for k in range(3))
            if f(c, bs[t[0]]):
                key = (g["gi"], g["shader"], bs[t[0]])
                cnt[key] += 1
                lo, hi = bb.get(key, ([9] * 3, [-9] * 3))
                bb[key] = ([min(lo[k], c[k]) for k in range(3)], [max(hi[k], c[k]) for k in range(3)])
    print(f"== {label}")
    for key, n in cnt.most_common(20):
        lo, hi = bb[key]
        print(f"  g{key[0]:2d} {key[1]:24s} {key[2]:14s} {n:5d} tris  X[{lo[0]:+.2f},{hi[0]:+.2f}] Y[{lo[1]:+.2f},{hi[1]:+.2f}] Z[{lo[2]:+.2f},{hi[2]:+.2f}]")
