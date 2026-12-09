"""Hidden-surface removal for the source car: a triangle stays if a ray from outside reaches it from some direction.
Glass and lens covers do not block rays. Second pass without the moving parts (doors, hood, tailgate) keeps what shows
when they are open; the moving parts are also tested on their own."""
import numpy as np, os, hashlib, pickle
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector


def fib_dirs(n):
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n); th = np.pi * (1 + 5 ** 0.5) * i
    return np.c_[np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)]


def visible(V, T, step=0.004, ndir=64):
    """bool per triangle of (V, T): hit first by some ray of an orthographic grid from each direction."""
    if len(T) == 0: return np.zeros(0, bool)
    m = trimesh.Trimesh(V, T, process=False)
    rmi = RayMeshIntersector(m)
    lo, hi = V.min(0), V.max(0); c = (lo + hi) / 2; R = np.linalg.norm(hi - lo) / 2 + 0.05
    seen = np.zeros(len(T), bool); front = np.zeros(len(T), bool); back = np.zeros(len(T), bool); prom = np.zeros(len(T), bool)
    FN = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for d in fib_dirs(ndir):
        a = np.cross(d, [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0]); a /= np.linalg.norm(a); b = np.cross(d, a)
        # grid over the projected box
        P = V - c
        ua, ub = P @ a, P @ b
        ga = np.arange(ua.min() - step, ua.max() + step, step); gb = np.arange(ub.min() - step, ub.max() + step, step)
        A, B = np.meshgrid(ga, gb)
        org = c + A.reshape(-1, 1) * a + B.reshape(-1, 1) * b - d * (R + 1)
        for s in range(0, len(org), 400000):
            o = org[s:s + 400000]
            tri = rmi.intersects_first(o, np.repeat(d[None], len(o), 0))
            tri = tri[tri >= 0]; seen[tri] = True
            if d[2] < 0.25: prom[tri] = True      # rays travelling level or downward: what a person around the car sees
            f = FN[tri] @ d < 0
            front[tri[f]] = True; back[tri[~f]] = True
    return seen, front, back, prom


def dilate(T, keep):
    """Also keep triangles sharing a vertex with a kept one (thin parts below the ray spacing)."""
    vk = np.zeros(T.max() + 1, bool); vk[T[keep].ravel()] = True
    return keep | vk[T].any(1)


def cull(geoms, is_moving, see_through, cache=None):
    """geoms: the source list (dicts with verts, tris, bones, shader, gi). Returns a keep mask per geom (list of bool arrays)."""
    key = hashlib.md5(pickle.dumps([(len(g['verts']), len(g['tris']), g['shader'], g['gi']) for g in geoms])).hexdigest()
    cache = cache or str(__import__("paths").WORK / "cull_cache.pkl")
    if os.path.exists(cache):
        d = pickle.load(open(cache, 'rb'))
        if d.get('key') == key and len(d['masks'][0]) == 3: return d['masks']
    Vs, Ts, owner, mov, thru = [], [], [], [], []
    off = 0
    for gi, g in enumerate(geoms):
        V = np.asarray(g['verts'], float); T = np.asarray(g['tris'], int).reshape(-1, 3)
        Vs.append(V); Ts.append(T + off); off += len(V)
        owner.append(np.full(len(T), gi))
        C = V[T].mean(1) if len(T) else np.zeros((0, 3))
        mov.append(np.array([is_moving(g, g['bones'][t[0]], c) for t, c in zip(T, C)], bool))
        thru.append(np.full(len(T), see_through(g), bool))
    V = np.vstack(Vs); T = np.vstack(Ts); owner = np.concatenate(owner); mov = np.concatenate(mov); thru = np.concatenate(thru)
    keep = np.zeros(len(T), bool); fr = np.zeros(len(T), bool); bk = np.zeros(len(T), bool); pr = np.zeros(len(T), bool)
    occ = ~thru
    for n, sel in enumerate((occ, occ & ~mov, occ & mov)):      # A closed car, B moving parts removed (open), C moving parts alone
        idx = np.nonzero(sel)[0]
        s, f, b, p = visible(V, T[idx])
        keep[idx[s]] = True; fr[idx[f]] = True; bk[idx[b]] = True
        if n != 1: pr[idx[p]] = True
    keep = dilate(T, keep)
    keep |= thru
    # side: 0 = front (as is), 1 = seen only from behind (flip), 2 = seen from both sides (add a flipped copy)
    side = np.where(bk & ~fr, 1, np.where(bk & fr, 2, 0))
    side[thru] = 0
    masks = [(keep[owner == i], side[owner == i], pr[owner == i]) for i in range(len(geoms))]
    pickle.dump({'key': key, 'masks': masks}, open(cache, 'wb'))
    return masks
