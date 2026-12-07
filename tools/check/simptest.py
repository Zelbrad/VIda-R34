"""Paint simplification: holes (boundary length growth) with/without preserve_border, and reachable counts."""
import sys, math
from collections import defaultdict, Counter
sys.path.insert(0, r"D:\Games\CarWork")
import numpy as np, fast_simplification
import pack_r34_into_elegy as P
geoms = P.load_r34_geoms(P.R34_HI_SYS, 0)
groups = defaultdict(lambda: ([], [], []))
for g in geoms:
    if g["shader"] != "vehicle_paint3": continue
    for t in g["tris"]:
        b = g["bones"][t[0]]
        if b in ("door_dside_f", "door_pside_f"): continue
        ns = [g["norms"][i] for i in t]
        if sum(n[2] for n in ns) / 3 < -0.35: continue
        key = {"bonnet": "bonnet", "boot": "boot", "misc_c": "wing"}.get(b, "chassis")
        vs, nn, ts = groups[key]
        base = len(vs)
        for i in t: vs.append(g["verts"][i]); nn.append(g["norms"][i])
        ts.append((base, base + 1, base + 2))
def weld(vs, ts):
    pts = np.array(vs, np.float64); f = np.array(ts, np.int64)
    q = np.round(pts * 5000.0).astype(np.int64)
    _, idx, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    w = inv[f]; good = (w[:, 0] != w[:, 1]) & (w[:, 1] != w[:, 2]) & (w[:, 0] != w[:, 2])
    return pts[idx], w[good]
def blen(p, f):
    e = Counter()
    for a, b, c in f:
        for u, v in ((a, b), (b, c), (c, a)): e[(min(u, v), max(u, v))] += 1
    return sum(np.linalg.norm(p[u] - p[v]) for (u, v), n in e.items() if n == 1)
tot = {}
for key, (vs, nn, ts) in groups.items():
    p, f = weld(vs, ts)
    b0 = blen(p, f)
    print(f"{key:8s} raw t={len(f):6d} v={len(p):6d} border={b0:7.2f} m")
    for frac in (0.70, 0.60):
        for pb in (False, True):
            sp, sf = fast_simplification.simplify(p, f.astype(np.int32), target_reduction=1 - frac, agg=2, preserve_border=pb)
            good = (sf[:, 0] != sf[:, 1]) & (sf[:, 1] != sf[:, 2]) & (sf[:, 0] != sf[:, 2]); sf = sf[good]
            print(f"   keep {frac:.2f} pb={pb!s:5s}: t={len(sf):6d} v={len(np.unique(sf)):6d} border={blen(sp, sf):7.2f} m (+{blen(sp, sf) - b0:.2f})")
