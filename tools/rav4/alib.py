"""Helpers for packing a GTA V mod car into a GTA VI host page (Zelbrad's method, host = Karin Allander).
A "page" is gpu0 || gpu1 of one zft entry as one address space (draw VB/IB offsets index into it)."""
import sys, struct, math
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
import paths
import pk

RECIPE_SLOTS = (1, 3, 4, 11, 12, 13, 14, 15)
Y_OUT = 0.0


def layout(gpu, vb):
    nv, slots = pk.parse_vb_info(gpu, vb)
    st, off = {}, {}
    for k, (idx, tag, o) in enumerate(slots):
        st[idx] = (slots[k + 1][2] - o) // nv if k + 1 < len(slots) else (8 if idx == 17 else 4)
        off[idx] = o
    return nv, off, st


def positions(gpu, vb, nv):
    bias = struct.unpack_from("<3f", gpu, vb + 0x60)
    swz, = struct.unpack_from("<I", gpu, vb + 0x6c)
    sc = struct.unpack_from("<3f", gpu, vb + 0x70)
    q = np.frombuffer(gpu, "<u4", nv * 2, vb + 0x80).reshape(-1, 2).astype(np.uint64)
    pw0, pw1 = q[:, 0], q[:, 1]
    a = bias[0] + sc[0] * (pw0 >> 8).astype(np.float64)
    b = bias[1] + sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)).astype(np.float64)
    c = bias[2] + sc[2] * (pw1 >> 16).astype(np.float64)
    return np.stack([c, b, a] if swz == 0 else ([b, c, a] if swz == 1 else [a, b, c]), 1)


def bone_array(gpu, vb):
    nv, off, st = layout(gpu, vb)
    if 8 not in st or st[8] not in (1, 2, 8):
        return None
    s = st[8]
    if s == 1:
        return np.frombuffer(gpu, np.uint8, nv, vb + off[8]).astype(int)
    return np.frombuffer(gpu, "<u2", nv * s // 2, vb + off[8]).reshape(nv, s // 2)[:, 0].astype(int)


def mat_array(gpu, vb):
    nv, off, st = layout(gpu, vb)
    return np.frombuffer(gpu, np.uint8, nv * 4, vb + off[1]).reshape(nv, 4)[:, 3].astype(int)


def recipe(gpu, vb, mask_fn=None, mat=None, bones=None):
    """Most common attribute tuple (slots 1,3,4,11..15) among the draw's vertices that pass the filters."""
    nv, off, st = layout(gpu, vb)
    sel = np.ones(nv, bool)
    if mat is not None:
        sel &= np.isin(mat_array(gpu, vb), mat if isinstance(mat, (list, tuple, set)) else [mat])
    if bones is not None:
        ba = bone_array(gpu, vb)
        sel &= np.isin(ba, list(bones))
    if mask_fn is not None:
        sel &= mask_fn(positions(gpu, vb, nv))
    idx = np.nonzero(sel)[0]
    if not len(idx):
        return None
    cols = [s for s in RECIPE_SLOTS if s in st]
    blk = {s: np.frombuffer(gpu, np.uint8, nv * st[s], vb + off[s]).reshape(nv, st[s]) for s in cols}
    cnt = Counter()
    for i in idx[:20000]:
        cnt[tuple(bytes(blk[s][i]) for s in cols)] += 1
    best = cnt.most_common(1)[0][0]
    return {s: b for s, b in zip(cols, best)}


def stock_part(gpu, vb, ib, keep_tri):
    """Triangles of a stock draw that keep_tri(bones3, pos3, mats3) accepts: (verts, norms, tris, bones, attrs);
    every vertex keeps its own stream bytes (raw slots 2/6/8/11/17)."""
    nv, off, st = layout(gpu, vb)
    P = positions(gpu, vb, nv)
    B = bone_array(gpu, vb)
    M = mat_array(gpu, vb) if 1 in st else np.full(nv, 255)
    def rawslot(v, idx):
        return bytes(gpu[vb + off[idx] + v * st[idx]: vb + off[idx] + (v + 1) * st[idx]])
    w0, nt, _ = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
    m_base = ib + 12; pt_base = m_base + nm * 16; vi_base = pt_base + nt * 4
    words = np.frombuffer(gpu, "<u4", nt, pt_base)
    desc = np.frombuffer(gpu, "<u4", nm * 4, m_base).reshape(nm, 4)
    refs = np.frombuffer(gpu, "<u2", (len(gpu) - vi_base) // 2, vi_base)
    vmap, verts, norms, tris, bones, attrs = {}, [], [], [], [], []
    for t in range(nt):
        p = int(words[t]); mid = (p >> 21) & 0x7ff
        m0, m1 = int(desc[mid, 0]), int(desc[mid, 1])
        bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
        tri = [int(refs[bvi + ((p >> sh) & 0x7f)]) for sh in (0, 7, 14)]
        if len(set(tri)) < 3:
            continue
        if not keep_tri([int(B[v]) if B is not None else 0 for v in tri], [P[v] for v in tri], [int(M[v]) for v in tri]):
            continue
        out = []
        for v in tri:
            if v not in vmap:
                vmap[v] = len(verts)
                verts.append(tuple(P[v]))
                norms.append(pk.oct10u_decode(struct.unpack("<I", rawslot(v, 2))[0]) if 2 in st else (0.0, 0.0, 1.0))
                bones.append(int(B[v]) if B is not None else 0)
                a = {idx: rawslot(v, idx) for idx in pk.STOCK_KEEP_SLOTS if idx in st}
                for idx in pk.STOCK_RAW_SLOTS:
                    if idx in st:
                        a[("raw", idx)] = rawslot(v, idx)
                attrs.append(a)
            out.append(vmap[v])
        tris.append(tuple(out))
    return verts, norms, tris, bones, attrs


def collapse_one(gpu, vb):
    nv, off, st = layout(gpu, vb)
    struct.pack_into("<3fI3f", gpu, vb + 0x60, 0.0, 0.0, 0.0, 2, 1e-6, 1e-6, 1e-6)
    gpu[vb + 0x80: vb + 0x80 + nv * 8] = bytes(nv * 8)
    if 17 in off and st[17] == 8:
        gpu[vb + off[17]: vb + off[17] + nv * 8] = bytes(nv * 8)


def caps(gpu, vb, ib):
    nv = layout(gpu, vb)[0]
    w0, nt, vi = struct.unpack_from("<3I", gpu, ib)
    return nv, nt, w0 & 0x1ffff, vi


def empty_mesh():
    return [], [], [], [], []


def concat(*meshes):
    out = empty_mesh()
    for m in meshes:
        if not m or not m[0]:
            continue
        base = len(out[0])
        out[0].extend(m[0]); out[1].extend(m[1]); out[3].extend(m[3]); out[4].extend(m[4])
        out[2].extend((a + base, b + base, c + base) for a, b, c in m[2])
    return out


def draw_mesh(gpu, vb, ib):
    """A finished draw as (P, tris) for rendering."""
    nv, off, st = layout(gpu, vb)
    P = positions(gpu, vb, nv)
    w0, nt, _ = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
    m_base = ib + 12; pt_base = m_base + nm * 16; vi_base = pt_base + nt * 4
    words = np.frombuffer(gpu, "<u4", nt, pt_base)
    desc = np.frombuffer(gpu, "<u4", nm * 4, m_base).reshape(nm, 4)
    refs = np.frombuffer(gpu, "<u2", (len(gpu) - vi_base) // 2, vi_base)
    mid = (words >> 21) & 0x7ff
    bvi = ((desc[mid, 0] << 2) & 0x10000) | (desc[mid, 1] & 0xffff)
    tri = np.stack([refs[bvi + ((words >> sh) & 0x7f)] for sh in (0, 7, 14)], 1).astype(int)
    good = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])
    tri = tri[good]
    # drop collapsed (origin) triangles
    ok = np.abs(P[tri]).sum(axis=(1, 2)) > 1e-3
    return P, tri[ok]


# ---- fallback reducer: the quadric simplifier cannot merge separate small parts (LED arrays), so cluster vertices on a grid
_orig_weld = pk.weld_and_simplify

def vox_reduce(verts, norms, tris, target_tris, target_verts):
    P = np.asarray(verts, dtype=np.float64); N = np.asarray(norms, dtype=np.float64); F = np.asarray(tris, dtype=np.int64)
    cell = 0.0015
    for _ in range(30):
        q = np.floor(P / cell).astype(np.int64)
        _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
        inv = inv.reshape(-1)
        nF = inv[F]
        good = (nF[:, 0] != nF[:, 1]) & (nF[:, 1] != nF[:, 2]) & (nF[:, 0] != nF[:, 2])
        nF = nF[good]
        if len(nF):
            nF = np.unique(np.sort(nF, axis=1), axis=0)  # dedupe (winding lost, restored below)
        if len(nF) <= target_tris and len(first) <= target_verts:
            break
        cell *= 1.3
    # rebuild with original winding: take first original triangle that maps to each deduped key
    nF_all = inv[F]
    keyed = {}
    for t_i in range(len(F)):
        a, b, c = nF_all[t_i]
        if a == b or b == c or a == c: continue
        k = tuple(sorted((a, b, c)))
        if k not in keyed: keyed[k] = (a, b, c)
    tl = list(keyed.values())
    used = np.unique(np.asarray(tl).reshape(-1)) if tl else np.array([], int)
    remap = {int(u): i for i, u in enumerate(used)}
    S = np.zeros((len(inv.max().reshape(-1)) and int(inv.max()) + 1, 3)); C = np.zeros(int(inv.max()) + 1)
    np.add.at(S, inv, P); np.add.at(C, inv, 1.0)
    NS = np.zeros_like(S); np.add.at(NS, inv, N)
    cen = S / np.maximum(C, 1)[:, None]
    nl = np.linalg.norm(NS, axis=1, keepdims=True); NS = np.where(nl > 1e-9, NS / np.maximum(nl, 1e-9), np.array([0, 0, 1.0]))
    ov = [tuple(map(float, cen[u])) for u in used]; on = [tuple(map(float, NS[u])) for u in used]
    ot = [(remap[a], remap[b], remap[c]) for a, b, c in tl]
    return ov, on, ot


def weld_and_simplify2(verts, norms, tris, target_tris, target_verts, **kw):
    out = _orig_weld(verts, norms, tris, target_tris, target_verts, **kw)
    if kw.get('no_simplify'):
        return out
    if len(out[2]) > target_tris * 1.08 or len(out[0]) > target_verts * 1.02:
        return vox_reduce(out[0], out[1], out[2], target_tris, target_verts)
    return out

pk.weld_and_simplify = weld_and_simplify2


def extract_nz(geoms, shader_filter, group_fn):
    """Like pk.extract_by_group, but group_fn(bone, centroid, gi, shader, nz) also gets the triangle's mean vertex-normal z."""
    groups = defaultdict(lambda: ([], [], []))
    for g in geoms:
        if not shader_filter(g):
            continue
        vs, ns, bs, ts = g["verts"], g["norms"], g["bones"], g["tris"]
        part = defaultdict(list)
        for v0, v1, v2 in ts:
            c = tuple((vs[v0][i] + vs[v1][i] + vs[v2][i]) / 3.0 for i in range(3))
            nz = (ns[v0][2] + ns[v1][2] + ns[v2][2]) / 3.0
            key = group_fn(bs[v0], c, g["gi"], g["shader"], nz)
            if key is not None:
                part[key].append((v0, v1, v2))
        for key, tl in part.items():
            gv, gn, gt = groups[key]
            vmap = {}
            for tri in tl:
                idx = []
                for v in tri:
                    j = vmap.get(v)
                    if j is None:
                        j = len(gv); vmap[v] = j
                        gv.append((vs[v][0], vs[v][1] + Y_OUT, vs[v][2])); gn.append(ns[v])
                    idx.append(j)
                gt.append(tuple(idx))
    return groups


def _components(tris):
    par = {}
    def f(a):
        while par.setdefault(a, a) != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for a, b, c in tris:
        ra, rb, rc = f(a), f(b), f(c)
        par[rb] = ra; par[f(c)] = ra
    comp = defaultdict(list)
    for k, t in enumerate(tris):
        comp[f(t[0])].append(k)
    return list(comp.values())


def _prereduce_one(groups, target):
    """Groups of many small separate parts (lamp internals): each part simplified on its own, the smallest parts
    dropped first, until the whole set holds about `target` triangles. No voxel remeshing, so no spikes."""
    import fast_simplification
    total = sum(len(g[2]) for g in groups.values())
    if total <= target:
        return groups
    parts = []          # (area, key, verts, norms, tris)
    for k, (v, n, t) in groups.items():
        V = np.asarray(v, float); N = np.asarray(n, float)
        for comp in _components(t):
            T = np.asarray([t[i] for i in comp])
            used, inv = np.unique(T.ravel(), return_inverse=True)
            P = V[used]; TT = inv.reshape(-1, 3)
            a = 0.5 * np.linalg.norm(np.cross(P[TT[:, 1]] - P[TT[:, 0]], P[TT[:, 2]] - P[TT[:, 0]]), axis=1).sum()
            parts.append([a, k, P, N[used], TT])
    parts.sort(key=lambda p: -p[0])
    ratio = target / total
    for _ in range(12):
        out = defaultdict(lambda: ([], [], []))
        n_out = 0
        for a, k, P, Nn, TT in parts:
            want = int(len(TT) * ratio)
            if want < 2:
                if n_out + min(len(TT), 4) > target: continue
                want = min(len(TT), 4)                 # small part: largest ones first, kept as a few triangles
            if len(TT) > 8 and want < len(TT):
                try:
                    P2, T2 = fast_simplification.simplify(P.astype(np.float32), TT.astype(np.int32), 1 - want / len(TT))
                except Exception:
                    P2, T2 = P, TT
                if len(T2) == 0: continue
                # normals: nearest source vertex
                from scipy.spatial import cKDTree
                N2 = Nn[cKDTree(P).query(P2)[1]]
            else:
                P2, T2, N2 = P, TT, Nn
            gv, gn, gt = out[k]; base = len(gv)
            gv.extend(map(tuple, P2)); gn.extend(map(tuple, N2)); gt.extend((a_ + base, b_ + base, c_ + base) for a_, b_, c_ in T2)
            n_out += len(T2)
        if n_out <= target * 1.02:
            return dict(out)
        ratio *= target / n_out * 0.97
    return dict(out)


def emblem_parts(geoms, zones, max_diag=0.24):
    """Small separate pieces (emblems, lettering) lying wholly inside one of `zones` [(lo xyz, hi xyz)]:
    {(bone name, centroid key)} set of triangle centroids, rounded, to route them."""
    keys = set()
    for g in geoms:
        if g['shader'] not in ('vehicle_mesh', 'vehicle_badges', 'vehicle_paint1'): continue
        vs = np.asarray(g['verts']); ts = g['tris']
        C = np.asarray([vs[list(t)].mean(0) for t in ts]) if ts else np.zeros((0, 3))
        for lo, hi in zones:
            m = np.all((C > lo) & (C < hi), axis=1)
            idx = np.nonzero(m)[0]
            if not len(idx): continue
            sub = [ts[i] for i in idx]
            for comp in _components(sub):
                T = [sub[i] for i in comp]
                P = vs[np.unique(np.asarray(T).ravel())]
                if np.linalg.norm(P.max(0) - P.min(0)) > max_diag: continue
                if np.any(P < np.asarray(lo) - 0.01) or np.any(P > np.asarray(hi) + 0.01): continue
                for t in T:
                    keys.add(tuple(np.round(vs[list(t)].mean(0), 4)))
    return keys


def prereduce(groups, target):
    """Per lamp group: each gets a share of `target` (by the square root of its size), then reduced on its own."""
    n = {k: len(v[2]) for k, v in groups.items() if len(v[2])}
    if sum(n.values()) <= target:
        return groups
    w = {k: np.sqrt(c) for k, c in n.items()}; W = sum(w.values())
    out = {}
    for k in n:
        share = max(8, int(target * w[k] / W))
        r = _prereduce_one({k: groups[k]}, min(share, n[k]))
        if k in r and len(r[k][2]): out[k] = r[k]
    return out


def simplify_kept(mesh, ratio, min_tris=24):
    """Stock mechanical parts (kept with their own stream bytes): each bone's part simplified on its own; every new
    vertex takes the bytes of the nearest original vertex of the same part."""
    import fast_simplification
    from scipy.spatial import cKDTree
    V, N, T, B, A = mesh
    if not len(T): return mesh
    V = np.asarray(V, float); T = np.asarray(T); B = np.asarray(B)
    oV, oN, oT, oB, oA = [], [], [], [], []
    tb = B[T[:, 0]]
    for bone in np.unique(tb):
        TT = T[tb == bone]
        used, inv = np.unique(TT.ravel(), return_inverse=True)
        P = V[used]; t2 = inv.reshape(-1, 3)
        want = max(min_tris, int(len(t2) * ratio))
        if want < len(t2):
            try:
                P2, T2 = fast_simplification.simplify(P.astype(np.float32), t2.astype(np.int32), 1 - want / len(t2))
            except Exception:
                P2, T2 = P, t2
        else:
            P2, T2 = P, t2
        near = used[cKDTree(P).query(P2)[1]]
        base = len(oV)
        oV.extend(map(tuple, np.asarray(P2, float))); oN.extend(N[i] for i in near); oB.extend(int(B[i]) for i in near)
        oA.extend(A[i] for i in near)
        oT.extend((a + base, b + base, c + base) for a, b, c in T2)
    return oV, oN, oT, oB, oA
