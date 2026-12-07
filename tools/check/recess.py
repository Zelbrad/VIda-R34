import sys, math
from collections import defaultdict
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
geoms = P.load_r34_geoms(P.R34_HI_SYS, 0)
cl = defaultdict(list)
for g in geoms:
    if g["gi"] not in (5, 6): continue
    for t in g["tris"]:
        A, B, C = (g["verts"][i] for i in t)
        c = [(A[k] + B[k] + C[k]) / 3 for k in range(3)]
        if not (abs(c[0]) < 0.36 and 2.10 < c[1] < 2.32 and 0.10 < c[2] < 0.32): continue
        u = [B[k] - A[k] for k in range(3)]; v = [C[k] - A[k] for k in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        l = math.sqrt(sum(x * x for x in n)) or 1; n = [x / l for x in n]
        dom = max(range(3), key=lambda k: abs(n[k])); key = "xyz"[dom] + ("+" if n[dom] > 0 else "-")
        cl[(g["gi"], key)].append(c)
for k, cs in sorted(cl.items()):
    xs, ys, zs = zip(*cs)
    print(k, len(cs), f"X[{min(xs):+.3f},{max(xs):+.3f}] Y[{min(ys):+.3f},{max(ys):+.3f}] Z[{min(zs):+.3f},{max(zs):+.3f}]")
    # z histogram
    h = defaultdict(int)
    for c in cs: h[round(c[2], 2)] += 1
    print("    z:", dict(sorted(h.items())))
