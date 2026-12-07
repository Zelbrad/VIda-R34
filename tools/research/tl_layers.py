"""Left outer R34 taillight: depth layers of g22 (emissive) vs g20 (chrome bowl), by radius from the lamp axis."""
import sys, math
from collections import defaultdict
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
geoms = {g["gi"]: g for g in P.load_r34_geoms(P.R34_HI_SYS, 0)}
def tris(gi, bone):
    g = geoms[gi]; out = []
    for t in g["tris"]:
        if g["bones"][t[0]] != bone: continue
        c = [sum(g["verts"][i][k] for i in t) / 3 for k in range(3)]
        if c[0] < -0.57 and c[1] < -1.95 and 0.35 < c[2] < 0.65:
            n = [sum(g["norms"][i][k] for i in t) / 3 for k in range(3)]
            out.append((c, n))
    return out
e = tris(22, "taillight_l"); ch = tris(20, "bodyshell")
cx = sum(c[0] for c, n in e) / len(e); cz = sum(c[2] for c, n in e) / len(e)
print(f"lamp axis x={cx:.3f} z={cz:.3f}  emissive {len(e)} tris, chrome {len(ch)} tris")
for name, L in (("emissive g22", e), ("chrome g20", ch)):
    rows = defaultdict(list)
    for c, n in L:
        r = math.hypot(c[0] - cx, c[2] - cz); rows[round(r / 0.01)].append((c[1], n[1]))
    print("==", name, " r(cm): count  Y min/max  mean normal.y")
    for k in sorted(rows):
        ys = [y for y, _ in rows[k]]; ny = sum(v for _, v in rows[k]) / len(rows[k])
        print(f"  r~{k:2d}: {len(ys):4d}  Y[{min(ys):+.3f},{max(ys):+.3f}]  ny={ny:+.2f}")
