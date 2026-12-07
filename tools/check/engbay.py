"""R34 HI triangles inside the engine bay box, by geom/shader/bone (packer transform)."""
import sys
from collections import Counter
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
geoms = P.load_r34_geoms(P.R34_HI_SYS, 0)
box = dict(eng=((-0.72, 0.72), (0.95, 1.95), (-0.05, 0.62)),
           cabin=((-0.75, 0.75), (-1.6, 0.85), (-0.05, 0.9)))
for name, ((x0, x1), (y0, y1), (z0, z1)) in box.items():
    cnt = Counter()
    for g in geoms:
        for t in g["tris"]:
            c = [sum(g["verts"][i][k] for i in t) / 3 for k in range(3)]
            if x0 < c[0] < x1 and y0 < c[1] < y1 and z0 < c[2] < z1:
                cnt[(g["gi"], g["shader"], g["bones"][t[0]])] += 1
    print(f"== {name}: {sum(cnt.values())} tris")
    for k, n in cnt.most_common(40):
        print(f"  g{k[0]:2d} {k[1]:24s} {k[2]:14s} {n}")
