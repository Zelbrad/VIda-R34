"""List every R34 HI geometry: gi, shader, verts/tris, bbox in Elegy space (packer transform), top bones."""
import sys
from collections import Counter
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
geoms = P.load_r34_geoms(P.R34_HI_SYS, 0)
for g in geoms:
    vs = g["verts"]
    if not vs: continue
    xs = [v[0] for v in vs]; ys = [v[1] for v in vs]; zs = [v[2] for v in vs]
    tb = Counter(g["bones"]).most_common(4)
    print(f"g{g['gi']:2d} sh{g['sh_idx']:2d} {g['shader']:24s} v={len(vs):6d} t={len(g['tris']):6d} X[{min(xs):+.2f},{max(xs):+.2f}] Y[{min(ys):+.2f},{max(ys):+.2f}] Z[{min(zs):+.2f},{max(zs):+.2f}] {tb}")
