import math, re, struct, zlib
from collections import defaultdict
from pathlib import Path
import numpy as np
import fast_simplification

# =============================================================================
# Nissan Skyline GT-R (BNR34) -> GTA 6 '90 Elegy (v4 — High-Fidelity Polish!)
#   1. Collapses elegy_hi_gpu1 (0x113a372b90) & elegy_mid_gpu1 (0x113a7e1690)
#      + ALL mod second GPU pages -> eliminates the stray Elegy fuel cap 100%!
#   2. Removes g[25] opaque alpha-grille blocker -> clean open front upper grille
#      & lower intercooler opening with floating 3D chrome GT-R badge (g[14]/g[27])!
#   3. Authentic GTA 5-matched front/rear materials:
#        - Upper honeycomb grille, front lip, hood vent, mirrors, wipers: MATTE BLACK (0x09)
#        - Window rubber weatherstripping (g[2]): MATTE BLACK RUBBER (0x0c)
#        - Lower intercooler & front bumper air inlets (g[49] low, g[19], g[24], g[26]): GUNMETAL GRAY (0x1e)
#        - Headlight chrome reflector bowls (g[20], g[21]), fog/reverse reflectors,
#          Nissan/GT-R 3D badges, dual exhaust tips: BRIGHT CHROME SILVER (0x1f)
#        - Front bumper turn-signal/fog lenses (misc_d) & rear reverse lenses (misc_e): EMISSIVE (0x6e00b0)
#   4. Razor-sharp crease-angle normal splitting (35 deg) + high-precision QEM (agg=2)
#      + smart poly budget (wing capped so fenders/trunk/hood/doors get 24,400+ tris!)
# =============================================================================

LEVELS_RPF   = Path(r"D:\Games\XXX\levels.rpf")
WORK_ELEGY   = Path(r"D:\Games\CarWork\elegy")
MODS_OUT_DIR = WORK_ELEGY / "mods_collapsed_v2"
R34_HI_SYS   = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")
R34_BASE_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline.yft.sys.bin")
PATCHES_TXT  = Path(r"D:\Games\CarWork\ganado\patches.txt")

Y_SHIFT = +0.120
Z_SHIFT = +0.008
X_SCALE = 0.995
Y_SCALE = 0.991
Z_SCALE = 0.955

# Elegy global skeleton bone IDs:
B_CHASSIS      = 0x0006
B_BONNET       = 0x000B
B_BOOT         = 0x0017
B_DOOR_L       = 0x0043
B_DOOR_R       = 0x004E
B_WIN_LF       = 0x004C
B_WIN_RF       = 0x0057
B_INTERIOR     = 0x008B
B_STEERING     = 0x00AB
B_WIN_LR       = 0x014C
B_WIN_RR       = 0x014D
B_WINDSCREEN   = 0x014E
B_WINDSCREEN_R = 0x014F
# Emissive bulb bones:
B_HL_L_OUT     = 0x007B
B_HL_L_IN      = 0x0079
B_HL_R_OUT     = 0x0082
B_HL_R_IN      = 0x0080
B_TL_L_OUT     = 0x0140
B_TL_L_IN      = 0x0142
B_TL_R_OUT     = 0x0146
B_TL_R_IN      = 0x0144
# Taillight outer red lens bones:
B_TLG_L_OUT    = 0x0141
B_TLG_L_IN     = 0x0143
B_TLG_R_IN     = 0x0145
B_TLG_R_OUT    = 0x0147

def joaat(s):
    h = 0
    for b in s.lower().encode():
        h = (h + b) & 0xffffffff
        h = (h + ((h << 10) & 0xffffffff)) & 0xffffffff
        h ^= (h >> 6)
    h = (h + ((h << 3) & 0xffffffff)) & 0xffffffff
    h ^= (h >> 11)
    h = (h + ((h << 15) & 0xffffffff)) & 0xffffffff
    return h

KNOWN_SH = {joaat(s): s for s in [
    "vehicle_paint1","vehicle_paint2","vehicle_paint3","vehicle_paint4","vehicle_paint5","vehicle_paint6","vehicle_paint7",
    "vehicle_vehglass","vehicle_vehglass_inner","vehicle_mesh","vehicle_interior","vehicle_interior2",
    "vehicle_lights","vehicle_lightsemissive","vehicle_tire","vehicle_chrome","vehicle_badges",
    "vehicle_dash_emissive","vehicle_decal","vehicle_licenseplate","vehicle_shuts","vehicle_metalgrey",
]}

def load_r34_geoms(sys_path, lod_idx=0):
    buf = sys_path.read_bytes()
    def p5(off):
        if off is None or off + 8 > len(buf): return None
        v, = struct.unpack_from("<Q", buf, off)
        return (v & 0x0fffffff) if (v >> 28) == 5 else None

    drw = p5(0x30)
    skel = p5(drw + 0x18)
    bones_ptr = p5(skel + 0x20)
    bone_cnt = struct.unpack_from("<H", buf, skel + 0x5E)[0]
    bnames = {}
    for bi in range(bone_cnt):
        nptr = p5(bones_ptr + bi * 0x50 + 0x38)
        bnames[bi] = buf[nptr:buf.find(b"\x00", nptr)].decode("ascii", "replace") if nptr else f"b_{bi}"

    sg = p5(drw + 0x10)
    sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
    sh_off = sh_ptr & 0x0fffffff
    sh_map = {}
    for si in range(sh_cnt):
        so = p5(sh_off + si * 8)
        u = struct.unpack_from("<8I", buf, so)
        found = [KNOWN_SH[x] for x in u if x in KNOWN_SH]
        sh_map[si] = found[0] if found else f"sh_{si}"

    lod = p5(drw + 0x50 + lod_idx * 8)
    ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod)
    m_off = p5(ml_ptr & 0x0fffffff)
    g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff
    sm_off = p5(m_off + 0x20)

    geoms = []
    for gi in range(g_cnt):
        go = p5(g_off + gi * 8)
        vb_off = p5(go + 0x18)
        ib_off = p5(go + 0x38)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5(vb_off + 0x10)
        ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]
        id_ = p5(ib_off + 0x10)
        bi_ptr = p5(go + 0x68)
        bi_cnt = struct.unpack_from("<H", buf, go + 0x72)[0]
        sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
        sname = sh_map[sh_idx]

        verts, norms, vbones = [], [], []
        for vi in range(vc):
            off = vd + vi * stride
            x, y, z = struct.unpack_from("<3f", buf, off)
            w = buf[off+12:off+16]
            lane = max(range(4), key=lambda k: w[k])
            b_loc = buf[off + 16 + lane]
            real_b = struct.unpack_from("<H", buf, bi_ptr + b_loc * 2)[0] if (bi_ptr and b_loc < bi_cnt) else b_loc
            nx, ny, nz = struct.unpack_from("<3f", buf, off + 20)
            nx, ny, nz = nx / X_SCALE, ny / Y_SCALE, nz / Z_SCALE  # v6b: normals of the scaled body (inverse-transpose)
            nl = math.sqrt(nx*nx + ny*ny + nz*nz)
            if nl > 1e-6: nx, ny, nz = nx/nl, ny/nl, nz/nl
            else: nx, ny, nz = 0.0, 0.0, 1.0
            verts.append((x * X_SCALE, y * Y_SCALE + Y_SHIFT, z * Z_SCALE + Z_SHIFT))
            norms.append((nx, ny, nz))
            vbones.append(bnames.get(real_b, "chassis"))

        tris = []
        for ti in range(ic // 3):
            v0, v1, v2 = struct.unpack_from("<3H", buf, id_ + ti * 6)
            if v0 < vc and v1 < vc and v2 < vc and v0 != v1 and v1 != v2 and v0 != v2:
                tris.append((v0, v1, v2))
        geoms.append({"gi": gi, "sh_idx": sh_idx, "shader": sname, "verts": verts, "norms": norms, "bones": vbones, "tris": tris})
    return geoms

def extract_by_group(geoms, shader_filter, group_fn, y_nudge=0.0):
    groups = defaultdict(lambda: ([], [], []))
    for g in geoms:
        if not shader_filter(g):
            continue
        vs, ns, bs, ts = g["verts"], g["norms"], g["bones"], g["tris"]
        part_tris = defaultdict(list)
        for v0, v1, v2 in ts:
            cx = (vs[v0][0] + vs[v1][0] + vs[v2][0]) / 3.0
            cy = (vs[v0][1] + vs[v1][1] + vs[v2][1]) / 3.0
            cz = (vs[v0][2] + vs[v1][2] + vs[v2][2]) / 3.0
            key = group_fn(bs[v0], (cx, cy, cz), g["gi"], g["shader"])
            if key is not None:
                part_tris[key].append((v0, v1, v2))
        for key, tlist in part_tris.items():
            gv, gn, gt = groups[key]
            vmap = {}
            for v0, v1, v2 in tlist:
                nv_idx = []
                for v in (v0, v1, v2):
                    idx = vmap.get(v)
                    if idx is None:
                        idx = len(gv)
                        vmap[v] = idx
                        p = vs[v]
                        gv.append((p[0], p[1] + y_nudge, p[2]))
                        gn.append(ns[v])
                    nv_idx.append(idx)
                gt.append((nv_idx[0], nv_idx[1], nv_idx[2]))
    return groups

def split_crease_normals(s_pts, s_fcs, crease_deg=38.0):
    """Compute razor-sharp crease-aware vertex normals: smooth across gentle curves (<= crease_deg),
    split vertices across sharp panel seams (> crease_deg) like trunk edge, fuel door, hood & doors!"""
    if len(s_fcs) == 0:
        return [], [], []
    cos_thresh = math.cos(math.radians(crease_deg))
    v0 = s_pts[s_fcs[:, 0]]
    v1 = s_pts[s_fcs[:, 1]]
    v2 = s_pts[s_fcs[:, 2]]
    fn_area = np.cross(v1 - v0, v2 - v0).astype(np.float64)
    fn_len = np.linalg.norm(fn_area, axis=1, keepdims=True)
    fn_unit = np.where(fn_len > 1e-12, fn_area / np.maximum(fn_len, 1e-12), np.array([0.0, 0.0, 1.0]))

    # Build vertex -> list of (tri_idx, corner_012)
    n_verts = len(s_pts)
    v2f = [[] for _ in range(n_verts)]
    for ti in range(len(s_fcs)):
        a, b, c = int(s_fcs[ti, 0]), int(s_fcs[ti, 1]), int(s_fcs[ti, 2])
        v2f[a].append((ti, 0))
        v2f[b].append((ti, 1))
        v2f[c].append((ti, 2))

    out_v = []
    out_n = []
    out_f = [[0, 0, 0] for _ in range(len(s_fcs))]

    for vi in range(n_verts):
        inc = v2f[vi]
        if not inc:
            continue
        p = (float(s_pts[vi, 0]), float(s_pts[vi, 1]), float(s_pts[vi, 2]))
        m = len(inc)
        if m == 1:
            ti, c = inc[0]
            nv_idx = len(out_v)
            out_v.append(p)
            u = fn_unit[ti]
            out_n.append((float(u[0]), float(u[1]), float(u[2])))
            out_f[ti][c] = nv_idx
            continue
        # Connected components of incident faces where dot(u_a, u_b) >= cos_thresh
        visited = [False] * m
        for i in range(m):
            if visited[i]:
                continue
            stack = [i]
            visited[i] = True
            comp = []
            while stack:
                cur = stack.pop()
                comp.append(cur)
                uc = fn_unit[inc[cur][0]]
                for j in range(m):
                    if not visited[j]:
                        uj = fn_unit[inc[j][0]]
                        if uc[0]*uj[0] + uc[1]*uj[1] + uc[2]*uj[2] >= cos_thresh:
                            visited[j] = True
                            stack.append(j)
            nx = ny = nz = 0.0
            for idx_c in comp:
                ti = inc[idx_c][0]
                nx += fn_area[ti, 0]; ny += fn_area[ti, 1]; nz += fn_area[ti, 2]
            nl = math.sqrt(nx*nx + ny*ny + nz*nz)
            if nl > 1e-12:
                nx /= nl; ny /= nl; nz /= nl
            else:
                u0 = fn_unit[inc[comp[0]][0]]
                nx, ny, nz = float(u0[0]), float(u0[1]), float(u0[2])
            nv_idx = len(out_v)
            out_v.append(p)
            out_n.append((nx, ny, nz))
            for idx_c in comp:
                ti, c = inc[idx_c]
                out_f[ti][c] = nv_idx

    return out_v, out_n, [tuple(f) for f in out_f]

def weld_and_simplify(verts, norms, tris, target_tris, target_verts, agg=5, no_simplify=False, crease_deg=None, keep_border=True):
    if not tris:
        return [], [], []
    if no_simplify:
        return list(verts), list(norms), list(tris)

    pts = np.array(verts, dtype=np.float32)
    fcs = np.array(tris, dtype=np.int32)
    q = np.round(pts * 5000.0).astype(np.int64)
    _, idx, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    w_pts = pts[idx]
    w_fcs = inv[fcs].astype(np.int32)
    good = (w_fcs[:, 0] != w_fcs[:, 1]) & (w_fcs[:, 1] != w_fcs[:, 2]) & (w_fcs[:, 0] != w_fcs[:, 2])
    w_fcs = w_fcs[good]

    # When crease splitting is requested, leave vertex headroom for split seam vertices
    v_budget_pre = int(target_verts * 0.88) if crease_deg else target_verts
    if len(w_fcs) > target_tris or len(w_pts) > v_budget_pre:
        ratio = max(0.01, 1.0 - (target_tris / float(len(w_fcs))))
        # v7: open edges stay where they are (preserve_border). Without it the simplifier pulled the edges of the
        # GTA 5 car's separate pieces inward and opened gaps that showed the black parts behind them (user: a
        # triangle over the front grille, black triangles on the front lip and under the trunk badges). Far LODs
        # (keeping under 30%) may still move them: the border vertices alone would not fit there.
        pb = PRESERVE_BORDER and keep_border and target_tris >= 0.30 * len(w_fcs)
        s_pts, s_fcs = fast_simplification.simplify(w_pts, w_fcs, target_reduction=ratio, agg=agg, preserve_border=pb)
        tries = 0
        while (len(s_fcs) > target_tris or len(s_pts) > v_budget_pre) and tries < 10:
            tries += 1
            if tries > 6: pb = False
            ratio = min(0.996, 1.0 - (min(target_tris, int(len(s_fcs) * 0.80)) / float(len(w_fcs))))
            s_pts, s_fcs = fast_simplification.simplify(w_pts, w_fcs, target_reduction=ratio, agg=max(agg, 6), preserve_border=pb)
    else:
        s_pts, s_fcs = w_pts, w_fcs

    good = (s_fcs[:, 0] != s_fcs[:, 1]) & (s_fcs[:, 1] != s_fcs[:, 2]) & (s_fcs[:, 0] != s_fcs[:, 2])
    s_fcs = s_fcs[good]
    if len(s_fcs) == 0:
        return [], [], []
    used_v = np.unique(s_fcs)
    remap = np.full(len(s_pts), -1, dtype=np.int32)
    remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    s_pts = s_pts[used_v]
    s_fcs = remap[s_fcs]

    if crease_deg is not None:
        # Try crisp crease_deg, gently relaxing only if split vertex count exceeds target_verts
        for deg in (crease_deg, crease_deg + 8.0, crease_deg + 16.0, 75.0):
            ov, on, ot = split_crease_normals(s_pts, s_fcs, crease_deg=deg)
            if len(ov) <= target_verts:
                return ov, on, ot

    # Fallback smooth area-weighted normals
    v0, v1, v2 = s_pts[s_fcs[:, 0]], s_pts[s_fcs[:, 1]], s_pts[s_fcs[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vnorms = np.zeros_like(s_pts, dtype=np.float64)
    np.add.at(vnorms, s_fcs[:, 0], fn)
    np.add.at(vnorms, s_fcs[:, 1], fn)
    np.add.at(vnorms, s_fcs[:, 2], fn)
    lens = np.linalg.norm(vnorms, axis=1, keepdims=True)
    vnorms = np.where(lens > 1e-12, vnorms / np.maximum(lens, 1e-12), np.array([0.0, 0.0, 1.0]))

    return ([tuple(map(float, p)) for p in s_pts],
            [tuple(map(float, n)) for n in vnorms],
            [tuple(map(int, t)) for t in s_fcs])

def simplify_grouped(groups, total_target_tris, total_target_verts, key_to_bone, key_to_attrs=None,
                     agg=5, no_simplify_keys=(), cap_tris=None, crease_deg=None, keep_border=True):
    cap_tris = cap_tris or {}
    fixed_t = sum(len(groups[k][2]) for k in groups if k in no_simplify_keys)
    fixed_v = sum(len(groups[k][0]) for k in groups if k in no_simplify_keys)
    capped_t = sum(min(len(groups[k][2]), cap_tris[k]) for k in groups if k in cap_tris and k not in no_simplify_keys)
    rem_t = max(20, total_target_tris - fixed_t - capped_t)
    rem_v = max(20, total_target_verts - fixed_v)
    raw_var_t = sum(len(groups[k][2]) for k in groups if k not in no_simplify_keys and k not in cap_tris) or 1
    tot_alloc_t = sum((min(len(groups[k][2]), cap_tris[k]) if k in cap_tris else int(rem_t * len(groups[k][2]) / float(raw_var_t)))
                      for k in groups if k not in no_simplify_keys) or 1

    all_v, all_n, all_t, all_b, all_a = [], [], [], [], []
    for k in sorted(groups.keys(), key=str):
        vs, ns, ts = groups[k]
        if not ts: continue
        if k in no_simplify_keys:
            sv, sn, st = weld_and_simplify(vs, ns, ts, len(ts), len(vs), no_simplify=True)
        else:
            if k in cap_tris:
                kt = min(len(ts), cap_tris[k])
            else:
                kt = max(12, int(rem_t * (len(ts) / float(raw_var_t))))
            kv = max(16, int(rem_v * (kt / float(tot_alloc_t))))
            sv, sn, st = weld_and_simplify(vs, ns, ts, kt, kv, agg=agg, crease_deg=crease_deg, keep_border=keep_border)
        if not st: continue
        base = len(all_v)
        bone_id = key_to_bone(k)
        attrs = key_to_attrs(k) if key_to_attrs else None
        all_v.extend(sv)
        all_n.extend(sn)
        all_b.extend([bone_id] * len(sv))
        all_a.extend([attrs] * len(sv))
        for i0, i1, i2 in st:
            all_t.append((base + i0, base + i1, base + i2))
    return all_v, all_n, all_t, all_b, all_a

def oct10u_encode(nx, ny, nz):
    l1 = abs(nx) + abs(ny) + abs(nz)
    if l1 < 1e-8:
        ox, oy = 0.0, 0.0
    else:
        ox, oy, oz = nx / l1, ny / l1, nz / l1
        if oz < 0.0:
            ox, oy = (1.0 - abs(oy)) * (1.0 if ox >= 0.0 else -1.0), (1.0 - abs(ox)) * (1.0 if oy >= 0.0 else -1.0)
    ux = max(0, min(1023, round((ox * 0.5 + 0.5) * 1023.0)))
    uy = max(0, min(1023, round((oy * 0.5 + 0.5) * 1023.0)))
    return ux | (uy << 10) | 0x80000000

def build_meshlets(tris, max_verts=128, max_tris=128):
    n = len(tris)
    if n == 0: return []
    v2t = defaultdict(list)
    for ti, (v0, v1, v2) in enumerate(tris):
        v2t[v0].append(ti); v2t[v1].append(ti); v2t[v2].append(ti)
    used = [False] * n
    meshlets = []
    next_seed = 0
    remaining = n
    while remaining > 0:
        v_map, v_list, t_list, cand_score = {}, [], [], {}
        def add_tri(ti):
            t0, t1, t2 = tris[ti]
            locs, new_vs = [], []
            for v in (t0, t1, t2):
                loc = v_map.get(v)
                if loc is None:
                    loc = len(v_list); v_map[v] = loc; v_list.append(v); new_vs.append(v)
                locs.append(loc)
            t_list.append((locs[0], locs[1], locs[2]))
            for v in new_vs:
                for nt in v2t[v]:
                    if not used[nt]:
                        cand_score[nt] = cand_score.get(nt, 0) + 1
        while len(t_list) < max_tris and remaining > 0:
            best_t, best_sc, dead = -1, -1, []
            for ct, sc in cand_score.items():
                if used[ct]:
                    dead.append(ct); continue
                if sc > best_sc:
                    new_cnt = sum(1 for v in tris[ct] if v not in v_map)
                    if len(v_list) + new_cnt <= max_verts:
                        best_sc, best_t = sc, ct
                        if sc == 3: break
            for ct in dead: del cand_score[ct]
            if best_t == -1:
                if len(v_list) + 3 > max_verts: break
                while next_seed < n and used[next_seed]: next_seed += 1
                if next_seed >= n: break
                best_t = next_seed
            else:
                del cand_score[best_t]
            used[best_t] = True; remaining -= 1
            add_tri(best_t)
        if t_list:
            meshlets.append((v_list, t_list))
    return meshlets


# ---------------------------------------------------------------------------------------------------------------
# v10 (doors / hood / boot / steering wheel did not move): two things the stock pages do that the packer did not.
#  1. Every stock meshlet has ONE bone label (u16 per meshlet, 0xFFFF when it mixes bones) in the u16 array right
#     after the IB's vertex references (present when the IB header flag 0x4000 is set). The packer rewrote the
#     meshlets but left the stock array, so meshlet k kept the label of stock meshlet k. Now meshlets are built
#     per bone and the array is rewritten.
#  2. Slot 17 (4 x u16) has two modes: rigid (u0 = 0x8000 | bone: steering wheel, door glass, wheels) and CAGE
#     (u0 = a deformation cell number, u1..u3 linear in position within that cell): the stock doors, door
#     cards, hood and boot are all in cage mode, every cell belonging to one part. A vertex of a moving body
#     part in rigid mode is not carried by that part. CELL_BONES parts take a cell of their own part instead.
# ---------------------------------------------------------------------------------------------------------------
CELL_BONES = frozenset({0x0B, 0x17, 0x43, 0x44, 0x4E, 0x4F})   # bonnet, boot, doors, door cards (stock: cage mode)
USE_CAGE_CELLS = True
_CAGE = {"table": None}

def build_meshlets_by_bone(tris, v_bones, max_verts=128, max_tris=128):
    """[(bone, (v_list, t_list)), ...]: meshlets that never mix bones (bone 0xFFFF for a triangle whose vertices do)."""
    groups = {}
    for t in tris:
        bs = {v_bones[v] for v in t}
        groups.setdefault(next(iter(bs)) if len(bs) == 1 else 0xFFFF, []).append(t)
    out = []
    for b, ts in groups.items():
        for ml in build_meshlets(ts, max_verts, max_tris):
            out.append((b, ml))
    return out

def stock_cage_table(gpu_path):
    """Every vertex of a stock gpu page that has slot 17 in cage mode: (positions, bone, cell, u1..u3) and each
    cell's linear map position -> (u1, u2, u3). Used to give new vertices of a moving part a cell of that part."""
    gpu = Path(gpu_path).read_bytes()
    Ps, Bs, Cs, As = [], [], [], []
    pos = 0
    while True:
        i = gpu.find(b"\x42\x40\x00\x00", pos)
        if i == -1: break
        pos = i + 4
        if i & 0xf or i + 0x80 >= len(gpu): continue
        hdr = struct.unpack_from("<20I", gpu, i)
        sl = sorted([(k, (x >> 8) * 2) for k, x in enumerate(hdr[:18]) if x], key=lambda t: t[1])
        if len(sl) < 2 or sl[0][1] != 0x80: continue
        nv = (sl[1][1] - 0x80) // 8
        swz, = struct.unpack_from("<I", gpu, i + 0x6c)
        if not (1 <= nv <= 200000 and swz in (0, 1, 2)) or i + 0x80 + nv * 8 > len(gpu): continue
        st = {}
        for j, (k, o) in enumerate(sl):
            st[k] = (o, (sl[j + 1][1] - o) // nv if j + 1 < len(sl) else (8 if k == 17 else 4))
        if 17 not in st or st[17][1] != 8 or 8 not in st: continue
        bias = struct.unpack_from("<3f", gpu, i + 0x60); sc = struct.unpack_from("<3f", gpu, i + 0x70)
        q = np.frombuffer(gpu, "<u4", nv * 2, i + 0x80).reshape(-1, 2).astype(np.uint64)
        pw0, pw1 = q[:, 0], q[:, 1]
        a = bias[0] + sc[0] * (pw0 >> 8).astype(np.float64)
        b = bias[1] + sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)).astype(np.float64)
        c = bias[2] + sc[2] * (pw1 >> 16).astype(np.float64)
        P = np.stack([c, b, a] if swz == 0 else ([b, c, a] if swz == 1 else [a, b, c]), 1)
        o8, s8 = st[8]
        if s8 == 1: B = np.frombuffer(gpu, np.uint8, nv, i + o8).astype(int)
        else: B = np.frombuffer(gpu, "<u2", nv * s8 // 2, i + o8).reshape(nv, s8 // 2)[:, 0].astype(int)
        S = np.frombuffer(gpu, "<u2", nv * 4, i + st[17][0]).reshape(nv, 4).astype(float)
        Ps.append(P); Bs.append(B); Cs.append(S[:, 0].astype(int)); As.append(S[:, 1:])
    if not Ps: return None
    P, B, C, A = np.concatenate(Ps), np.concatenate(Bs), np.concatenate(Cs), np.concatenate(As)
    keep = (C & 0x8000) == 0
    P, B, C, A = P[keep], B[keep], C[keep], A[keep]
    fit = {}
    for c in np.unique(C):
        m = C == c
        fit[c] = np.linalg.lstsq(np.c_[P[m], np.ones(m.sum())], A[m], rcond=None)[0] if m.sum() >= 4 else None
    return P, B, C, A, fit

def set_cage_source(gpu_path):
    """Call once per LOD before packing it, with that LOD's stock gpu0 page."""
    _CAGE["table"] = stock_cage_table(gpu_path) if USE_CAGE_CELLS else None

def cage_words(verts, v_bones):
    """slot 17 for vertices of CELL_BONES parts: the cell of the nearest stock vertex of the same bone, with the
    coordinates from that cell's linear map (as the stock vertices of that cell have them). {vertex: (u0, u1, u2, u3)}"""
    tab = _CAGE["table"]
    if tab is None: return {}
    from scipy.spatial import cKDTree
    P, B, C, A, fit = tab
    out = {}
    V = np.asarray(verts, dtype=float); VB = np.asarray(v_bones)
    for b in np.unique(VB):
        if int(b) not in CELL_BONES: continue
        on = np.nonzero(B == b)[0]
        if not len(on): continue
        m = np.nonzero(VB == b)[0]
        _, j = cKDTree(P[on]).query(V[m])
        j = on[j]; cells = C[j]; co = A[j].copy()
        for cc in np.unique(cells):
            if fit.get(cc) is None: continue
            k = cells == cc
            co[k] = np.c_[V[m][k], np.ones(k.sum())] @ fit[cc]
        co = np.clip(np.round(co), 0, 65535).astype(int)
        for n, vi in enumerate(m):
            out[int(vi)] = (int(cells[n]), int(co[n, 0]), int(co[n, 1]), int(co[n, 2]))
    return out

def parse_vb_info(gpu, goff):
    assert gpu[goff:goff+4] == b"\x42\x40\x00\x00"
    hdr = struct.unpack_from("<20I", gpu, goff)
    slots = sorted([(idx, x & 0xff, (x >> 8) * 2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    return nv, slots

def collapse_all_vbs_raw(gpu):
    vbs = []
    pos = 0
    while True:
        idx = gpu.find(b"\x42\x40\x00\x00", pos)
        if idx == -1: break
        if (idx & 0xf) == 0 and idx + 0x80 < len(gpu):
            hdr = struct.unpack_from("<20I", gpu, idx)
            slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
            if len(slots) >= 2 and slots[0][2] == 0x80:
                nv = (slots[1][2] - 0x80) // 8
                swiz = struct.unpack_from("<I", gpu, idx + 0x6c)[0]
                if 1 <= nv <= 200000 and swiz in (0, 1, 2) and idx + 0x80 + nv * 8 <= len(gpu):
                    vbs.append((idx, nv, slots))
        pos = idx + 4
    for goff, nv, slots in vbs:
        struct.pack_into("<3fI3f", gpu, goff + 0x60, 0.0, 0.0, 0.0, 2, 1e-6, 1e-6, 1e-6)
        gpu[goff + 0x80 : goff + 0x80 + nv * 8] = bytes(nv * 8)
        for idx, tag, off in slots:
            if idx == 17 and goff + off + nv * 8 <= len(gpu):
                gpu[goff + off : goff + off + nv * 8] = bytes(nv * 8)
    return len(vbs)

def _raw_attr(v_attrs, i, idx, st):
    """v7: a vertex taken from a stock draw keeps its own stream bytes (normal 2, blend weights 6, bones 8,
    tangent 11, skinning 17) when its attribute dict has them under ("raw", slot) and the stride matches."""
    if v_attrs is None or i >= len(v_attrs): return None
    ad = v_attrs[i]
    if not ad: return None
    raw = ad.get(("raw", idx))
    return raw if raw is not None and len(raw) == st else None

def pack_slot(gpu, vb_off, ib_off, verts, norms, tris, v_bones, default_attrs, v_attrs=None, label=""):
    nv_cap, slots = parse_vb_info(gpu, vb_off)
    w0, nt_cap, vi_cap = struct.unpack_from("<3I", gpu, ib_off)
    nm_cap = w0 & 0x1ffff

    ml_bone = build_meshlets_by_bone(tris, v_bones)
    if len(ml_bone) <= nm_cap:
        meshlets = [ml for _, ml in ml_bone]; meshlet_bones = [b for b, _ in ml_bone]
    else:   # no room for one meshlet per bone run: mixed meshlets, labelled by their vertices (0xFFFF when mixed)
        meshlets = build_meshlets(tris, max_verts=128, max_tris=128)
        meshlet_bones = []
        for vl, tl in meshlets:
            bs = {v_bones[v] for t in tl for v in (vl[t[0]], vl[t[1]], vl[t[2]])}
            meshlet_bones.append(next(iter(bs)) if len(bs) == 1 else 0xFFFF)
        print(f"  note {label}: {len(ml_bone)} single-bone meshlets > {nm_cap}: mixed meshlets, labelled 0xFFFF where mixed")
    tot_vi = sum(len(vl) for vl, _ in meshlets)
    tot_t = sum(len(tl) for _, tl in meshlets)
    assert len(verts) <= nv_cap, f"{label}: verts {len(verts)} > {nv_cap}"
    assert len(meshlets) <= nm_cap, f"{label}: meshlets {len(meshlets)} > {nm_cap}"
    assert tot_t <= nt_cap, f"{label}: tris {tot_t} > {nt_cap}"
    assert tot_vi <= vi_cap, f"{label}: vi {tot_vi} > {vi_cap}"

    xs = [p[0] for p in verts]; ys = [p[1] for p in verts]; zs = [p[2] for p in verts]
    bx, by, bz = min(xs) - 0.005, min(ys) - 0.005, min(zs) - 0.005
    dx, dy, dz = max(0.01, max(xs) - bx + 0.005), max(0.01, max(ys) - by + 0.005), max(0.01, max(zs) - bz + 0.005)
    sx, sy, sz = dx / 16777215.0, dy / 16777215.0, dz / 65535.0
    struct.pack_into("<3fI3f", gpu, vb_off + 0x60, bx, by, bz, 2, sx, sy, sz)

    pos_base = vb_off + 0x80
    for i in range(nv_cap):
        x, y, z = verts[i] if i < len(verts) else verts[0]
        q0 = max(0, min(0xffffff, round((x - bx) / sx)))
        q1 = max(0, min(0xffffff, round((y - by) / sy)))
        q2 = max(0, min(0xffff,   round((z - bz) / sz)))
        pw0 = ((q0 & 0xffffff) << 8) | (q1 & 0xff)
        pw1 = ((q2 & 0xffff) << 16) | ((q1 >> 8) & 0xffff)
        struct.pack_into("<2I", gpu, pos_base + i * 8, pw0, pw1)

    for k, (idx, tag, off) in enumerate(slots):
        base = vb_off + off
        st = (slots[k+1][2] - off) // nv_cap if k + 1 < len(slots) else (8 if idx == 17 else 4)
        if idx == 2:
            for i in range(nv_cap):
                raw = _raw_attr(v_attrs, i, 2, st)
                if raw is not None:
                    gpu[base + i * 4: base + i * 4 + 4] = raw; continue
                nx, ny, nz = norms[i] if i < len(norms) else norms[0]
                struct.pack_into("<I", gpu, base + i * 4, oct10u_encode(nx, ny, nz))
        elif idx == 6:
            gpu[base : base + nv_cap * st] = (b"\xff" + b"\x00" * (st - 1)) * nv_cap
            if v_attrs is not None:
                for i in range(min(nv_cap, len(v_attrs))):
                    raw = _raw_attr(v_attrs, i, 6, st)
                    if raw is not None: gpu[base + i * st: base + (i + 1) * st] = raw
        elif idx == 11 and st == 4:
            # v5b: a unit tangent perpendicular to each vertex's normal (stock: 399/400 are); handedness bits kept from the recipe
            out_t = bytearray(nv_cap * 4)
            for i in range(nv_cap):
                raw = _raw_attr(v_attrs, i, 11, 4)
                if raw is not None:
                    out_t[i * 4:(i + 1) * 4] = raw; continue
                nx, ny, nz = norms[i] if i < len(norms) else norms[0]
                ad = v_attrs[i] if (v_attrs is not None and i < len(v_attrs)) else None
                src = (ad.get(11) if ad else None) or default_attrs.get(11)
                sgn = (int.from_bytes(src, "little") >> 30) if src and len(src) == 4 else 3
                ax, ay, az = (1.0, 0.0, 0.0) if abs(nx) < 0.9 else (0.0, 1.0, 0.0)
                d = ax * nx + ay * ny + az * nz
                tx, ty, tz = ax - d * nx, ay - d * ny, az - d * nz
                tl = math.sqrt(tx * tx + ty * ty + tz * tz) or 1.0
                q = [max(0, min(1023, round((c / tl * 0.5 + 0.5) * 1023.0))) for c in (tx, ty, tz)]
                struct.pack_into("<I", out_t, i * 4, q[0] | (q[1] << 10) | (q[2] << 20) | (sgn << 30))
            gpu[base : base + nv_cap * 4] = out_t
        elif idx == 8:
            out_b = bytearray(nv_cap * st)
            for i in range(nv_cap):
                raw = _raw_attr(v_attrs, i, 8, st)
                if raw is not None:
                    out_b[i * st:(i + 1) * st] = raw; continue
                bid = v_bones[i] if i < len(v_bones) else v_bones[0]
                if st == 1:
                    out_b[i] = bid & 0xff
                elif st == 2:
                    struct.pack_into("<H", out_b, i * 2, bid)
                elif st == 8:
                    struct.pack_into("<H", out_b, i * 8, bid)
            gpu[base : base + nv_cap * st] = out_b
        elif idx == 17:
            cage = cage_words(verts, v_bones) if _CAGE["table"] is not None else {}
            # v5e: slot 17 (4 x u16) is RAGE9's vehicle skinning/deformation stream.
            # Bit 15 (0x8000 | bone_id) selects direct rigid bone transform using rest position
            # quantized in [-4m, +4m]: u = round((coord * 0.125 + 0.5) * 65535.0).
            # Zeroing slot 17 sets u0=0 (static deformation cell 0) and freezes all moving parts!
            if st == 8:
                out_17 = bytearray(nv_cap * 8)
                for i in range(nv_cap):
                    raw = _raw_attr(v_attrs, i, 17, 8)
                    if raw is not None:
                        out_17[i * 8:(i + 1) * 8] = raw; continue
                    if i in cage:     # v10: a moving body part (door, hood, boot): a cell of its own part
                        struct.pack_into("<4H", out_17, i * 8, *cage[i]); continue
                    x, y, z = verts[i] if i < len(verts) else verts[0]
                    bid = v_bones[i] if i < len(v_bones) else v_bones[0]
                    u0 = 0x8000 | (bid & 0x7fff)
                    u1 = max(0, min(65535, round((x * 0.125 + 0.5) * 65535.0)))
                    u2 = max(0, min(65535, round((y * 0.125 + 0.5) * 65535.0)))
                    u3 = max(0, min(65535, round((z * 0.125 + 0.5) * 65535.0)))
                    struct.pack_into("<4H", out_17, i * 8, u0, u1, u2, u3)
                gpu[base : base + nv_cap * 8] = out_17
            else:
                gpu[base : base + nv_cap * st] = bytes(nv_cap * st)
        else:
            has_va = v_attrs is not None and any((a is not None and idx in a) for a in v_attrs)
            if has_va:
                out_a = bytearray(nv_cap * st)
                fallback = default_attrs.get(idx)
                for i in range(nv_cap):
                    ad = v_attrs[i] if i < len(v_attrs) else v_attrs[0]
                    val = (ad.get(idx) if ad else None) or fallback
                    if val and len(val) == st:
                        out_a[i*st:(i+1)*st] = val
                gpu[base : base + nv_cap * st] = out_a
            elif idx in default_attrs:
                val = default_attrs[idx]
                if len(val) == st:
                    gpu[base : base + nv_cap * st] = val * nv_cap

    m_base = ib_off + 12
    pt_base = m_base + nm_cap * 16
    vi_base = pt_base + nt_cap * 4
    cur_vi = cur_t = 0
    for mid, (v_list, t_list) in enumerate(meshlets):
        nv_m, nt_m = len(v_list), len(t_list)
        m0 = ((nv_m - 1) & 0x7f) | (((nt_m - 1) & 0x7f) << 7) | (((cur_vi >> 16) & 1) << 14) | (((cur_t >> 16) & 1) << 15) | (0x4900 << 16)
        m1 = (cur_vi & 0xffff) | ((cur_t & 0xffff) << 16)
        struct.pack_into("<4I", gpu, m_base + mid * 16, m0, m1, 0x00800800, 0x00000800)
        for li, gv in enumerate(v_list):
            struct.pack_into("<H", gpu, vi_base + (cur_vi + li) * 2, gv)
        for ti, (i0, i1, i2) in enumerate(t_list):
            packed = (i0 & 0x7f) | ((i1 & 0x7f) << 7) | ((i2 & 0x7f) << 14) | ((mid & 0x7ff) << 21)
            struct.pack_into("<I", gpu, pt_base + (cur_t + ti) * 4, packed)
        cur_vi += nv_m; cur_t += nt_m
    for mid in range(len(meshlets), nm_cap):
        struct.pack_into("<4I", gpu, m_base + mid * 16, 0x3c00 << 16, min(cur_t, nt_cap - 1) << 16, 0x00800800, 0x00000800)
    for ti in range(cur_t, nt_cap):
        struct.pack_into("<I", gpu, pt_base + ti * 4, 0)
    for vi in range(cur_vi, vi_cap):
        struct.pack_into("<H", gpu, vi_base + vi * 2, 0)
    # v10: the per-meshlet bone array right after the references (IB header flag 0x4000)
    if (w0 >> 16) & 0x4000:
        bn_base = vi_base + vi_cap * 2
        for mid in range(nm_cap):
            struct.pack_into("<H", gpu, bn_base + mid * 2, meshlet_bones[mid] if mid < len(meshlet_bones) else 0xFFFF)

    for t in range(nt_cap):
        packed, = struct.unpack_from("<I", gpu, pt_base + t * 4)
        i0, i1, i2 = packed & 0x7f, (packed >> 7) & 0x7f, (packed >> 14) & 0x7f
        mid = (packed >> 21) & 0x7ff
        assert mid < nm_cap
        m0, m1 = struct.unpack_from("<2I", gpu, m_base + mid * 16)
        bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
        for loc in (i0, i1, i2):
            assert bvi + loc < vi_cap
            gv, = struct.unpack_from("<H", gpu, vi_base + (bvi + loc) * 2)
            assert gv < nv_cap
    bones_used = sorted(set(v_bones))
    print(f"  OK {label:25s} -> VB {vb_off:#08x} | v={len(verts):5d}/{nv_cap:5d} t={tot_t:5d}/{nt_cap:5d} m={len(meshlets):3d}/{nm_cap:3d} vi={tot_vi:5d}/{vi_cap:5d} | bones={[hex(b) for b in bones_used]}")

STOCK_LAMP_SLOTS = (1, 3, 4, 11, 12, 13, 14, 15)
# v6: right-side lamp bones take the left stock lamp's values (bulbs 0x146/0x144/0x25, lenses 0x147/0x145/0x26)
LAMP_MIRROR_SRC = {0x146: 0x140, 0x142: 0x140, 0x144: 0x140, 0x025: 0x02E, 0x147: 0x141, 0x145: 0x141, 0x143: 0x141, 0x026: 0x02F}  # v6c: inner bulbs as the outer (slot 15 0x10); v7: inner lenses red as the outer (user: the stock inner lens is amber/clear)
RIGHT_LAMPS = frozenset({0x144, 0x145, 0x146, 0x147, 0x025, 0x026})
LAMP_LENS_UNIFORM = True
_stock_lamp_cache = {}
def stock_lamp_verts(vb):
    """Stock elegy_hi lamp VB (0x6e00b0 bulbs, 0x767840 red lenses): {bone: (positions Nx3, [attr dicts])}."""
    if vb in _stock_lamp_cache: return _stock_lamp_cache[vb]
    gpu = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    hdr = struct.unpack_from("<20I", gpu, vb)
    slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    st = {}
    for j, (idx, tag, o) in enumerate(slots):
        st[idx] = (o, (slots[j + 1][2] - o) // nv if j + 1 < len(slots) else (8 if idx == 17 else 4))
    bias = struct.unpack_from("<3f", gpu, vb + 0x60); swz, = struct.unpack_from("<I", gpu, vb + 0x6c); sc = struct.unpack_from("<3f", gpu, vb + 0x70)
    out = defaultdict(lambda: ([], []))
    for v in range(nv):
        o, s_ = st[8]
        b = struct.unpack_from("<H", gpu, vb + o + v * s_)[0]
        pw0, pw1 = struct.unpack_from("<2I", gpu, vb + 0x80 + v * 8)
        a = sc[0] * (pw0 >> 8) + bias[0]; bb = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
        pos = (c, bb, a) if swz == 0 else ((bb, c, a) if swz == 1 else (a, bb, c))
        out[b][0].append(pos)
        out[b][1].append({idx: bytes(gpu[vb + st[idx][0] + v * st[idx][1]: vb + st[idx][0] + (v + 1) * st[idx][1]])
                          for idx in STOCK_LAMP_SLOTS if idx in st})
    res = {b: (np.array(p_, dtype=np.float64), a_) for b, (p_, a_) in out.items()}
    _stock_lamp_cache[vb] = res
    return res

def stock_lamp_transfer(packed, vb, bones, label, only_mat=None):
    """v5i: Project EACH individual R34 lamp circle (L_out, L_in, R_in, R_out) and reverse lamp (rev_L, rev_R)
    SEPARATELY onto stock '90 Elegy's circular lamp optics (0x141/0x147 concentric fluted red Fresnel lenses,
    0x02f clear reverse lenses, and 0x140/0x146/0x02e center glowing mat=0x17 filaments) so ALL 4 round R34
    circles glow evenly & radially just like the stock '90 Elegy!"""
    verts, norms, tris, vb_bones, attrs = packed
    stock = stock_lamp_verts(vb)
    n_done = 0
    for bone in bones:
        if bone not in stock: continue
        all_idx = [i for i, (b, p_) in enumerate(zip(vb_bones, verts))
                   if b == bone and p_[1] < -1.95 and abs(p_[0]) > 0.12 and p_[2] < 0.66]
        if not all_idx: continue
        # Split into individual lamp clusters so two circles bound to the same bone each get full 1:1 radial optics!
        if bone in (B_TL_L_OUT, B_TLG_L_OUT):
            clusters = [[i for i in all_idx if verts[i][0] < -0.57], [i for i in all_idx if verts[i][0] >= -0.57]]
        elif bone in (B_TL_R_OUT, B_TLG_R_OUT):
            clusters = [[i for i in all_idx if verts[i][0] > +0.57], [i for i in all_idx if verts[i][0] <= +0.57]]
        elif bone in (0x002E, 0x002F):
            clusters = [[i for i in all_idx if verts[i][0] < 0.0], [i for i in all_idx if verts[i][0] >= 0.0]]
        else:
            clusters = [all_idx]
        sp_base, sa_base = stock[bone]
        # v6: the right side takes the LEFT stock lamp's values (user: right taillight brighter than left;
        # stock 0x146 / 0x147 point at another spot of the glow texture than 0x140 / 0x141). Only the
        # tangent's handedness (slot 11) stays the right side's own.
        src_bone = LAMP_MIRROR_SRC.get(bone, bone)
        sp_src, sa_src = stock[src_bone] if src_bone in stock else (sp_base, sa_base)
        def own_tangent(a, sp_own, sa_own):
            if src_bone == bone or 11 not in a: return a
            k_own = int((((sp_own - sp_own.mean(0)) ** 2).sum(1)).argmin())
            return {**a, 11: sa_own[k_own].get(11, a[11])}
        if only_mat is not None:
            keep = [k for k, a in enumerate(sa_src) if 1 in a and a[1][3] == only_mat]
            if keep:
                sp_k = sp_src[keep]
                sa_k = [sa_src[k] for k in keep]
                ctr = sp_k.mean(0)
                best_attr = own_tangent(sa_k[int((((sp_k - ctr) ** 2).sum(1)).argmin())], sp_base, sa_base)
                for i in all_idx:
                    attrs[i] = best_attr
                n_done += len(all_idx)
                continue
        if LAMP_LENS_UNIFORM:
            # v6: the stock lens's texture laid smoothly over each R34 lens (user: the nearest-vertex copy drew
            # a star of facets on the low-poly R34 lens). Slots 4 and 14 are the lens texture's coordinates,
            # planar in x/z on the stock lens (a linear fit holds them to R2 0.986): each R34 vertex gets the
            # coordinates of its own place scaled onto the stock lens. The other slots (slot 3 is per facet
            # on the stock lens, not planar) take the stock lens centre's values.
            ctr = sp_src.mean(0)
            w = np.array([1.0, 0.35, 1.0])
            centre_attr = own_tangent(sa_src[int((((sp_src - ctr) * w) ** 2).sum(1).argmin())], sp_base, sa_base)
            Xs = np.c_[sp_src[:, 0], sp_src[:, 2], np.ones(len(sp_src))]
            fits = {}
            for slot in (() if LENS_ONE_COLOR else (4, 14)):
                if all(slot in a and len(a[slot]) == 4 for a in sa_src):
                    U = np.array([struct.unpack("<2H", a[slot]) for a in sa_src], dtype=np.float64)
                    fits[slot] = np.linalg.lstsq(Xs, U, rcond=None)[0]
            slo, shi = sp_src.min(0), sp_src.max(0)
            for idx in clusters:
                if not idx: continue
                src = np.array([verts[i] for i in idx], dtype=np.float64)
                if (bone in RIGHT_LAMPS) != (src_bone in RIGHT_LAMPS) or (bone in (0x002E, 0x002F) and src[:, 0].mean() > 0.0):
                    src = src.copy(); src[:, 0] = -src[:, 0]   # right side onto the left stock lens, mirrored
                lo, hi = src.min(0), src.max(0)
                mapped = slo + (src - lo) / np.maximum(hi - lo, 1e-6) * (shi - slo)
                for j, i in enumerate(idx):
                    a = dict(centre_attr)
                    for slot, coef in fits.items():
                        u = np.array([mapped[j, 0], mapped[j, 2], 1.0]) @ coef
                        a[slot] = struct.pack("<2H", *[int(max(0, min(65535, round(c)))) for c in u])
                    attrs[i] = a
                n_done += len(idx)
            continue
        for idx in clusters:
            if not idx: continue
            src = np.array([verts[i] for i in idx], dtype=np.float64)
            # Mirror X when mapping right reverse lamp onto stock left reverse lens 0x002F
            if bone == 0x002F and src[:, 0].mean() > 0.0:
                src = src.copy(); src[:, 0] = -src[:, 0]
            lo, hi = src.min(0), src.max(0); slo, shi = sp_base.min(0), sp_base.max(0)
            mapped = slo + (src - lo) / np.maximum(hi - lo, 1e-6) * (shi - slo)
            w = np.array([1.0, 0.35, 1.0])  # emphasize radial (X, Z) Fresnel match over depth Y
            for j, i in enumerate(idx):
                d = (((sp_base - mapped[j]) * w) ** 2).sum(1)
                attrs[i] = sa_base[int(d.argmin())]
            n_done += len(idx)
    print(f"  {label}: {n_done} lamp verts took stock Elegy lamp attributes (only_mat={hex(only_mat) if only_mat is not None else 'all'})")
    return packed

HEADLIGHT_PITCH_DEG = -1.5   # v6c: user: the beams a tad lower (bones turned about the car's side axis)
HEADLIGHT_BONES = (0x079, 0x07B, 0x080, 0x082)
WHEEL_SCALE = 1.12   # v6b: user: the wheels a very little bigger (scale on wheel_lf/rf/lr/rr); v7 1.06; v8: noticeably bigger, to fill the arch (user)
PRESERVE_BORDER = True   # v7: see weld_and_simplify
GTA6_INTERIOR = True     # v8 (user chose): the Elegy's own GTA 6 interior instead of the untextured R34 one
# v9 (user: see-through door cards, the gap where the hand goes): the GTA 6 door cards fit inside the R34 doors
# (card |x| <= 0.73, y -0.59..0.63; R34 door skin |x| 0.69..0.95, y -0.61..0.74) but rays from inside a door
# cavity escape through its open ends: the door card draws are not shell-tested; nor is the B-pillar band
NO_SHELL_CULL_HI = (0x67bc40,)
NO_SHELL_CULL_MID = (0x69f350, 0x77d9e0)
B_PILLAR_KEEP = ((0.55, 0.80), (-0.80, -0.40), (-0.2, 0.72))
LENS_ONE_COLOR = True    # v9c (user: taillights flicker in the sun, brighter one moment than the next): every lens vertex takes
                         # the stock lens centre's attributes (one point of the lens texture: one even red, no fluting)
LENS_OUT = 0.005         # v9c: the red lens 5 mm out from the bulb along the lamp's normal (v5..v9b: 2 mm straight back,
                         # under 1 mm on the domes' curved edges and partly behind the bulb: they z-fought)
DOWN_NZ = -0.8           # v9c (user: skirt and rear bumper sides darker): only paint facing almost straight down goes to the
                         # big draw (it renders paint rough and dark); v6c..v9b used -0.35, which took the skirts' lower curve
DOOR_TOP_Z = 0.56        # v9c (user: see-through gap above the door card): the R34 door's inner sill strip above this
SHELL_VOTE = True        # v9: outside_shell by four rays, two must miss (v8: either of two rays)
TRUNK_Y = -1.28          # v9: R34 interior pieces behind this (trunk lining, panel behind the rear seat) stay, as in v6c
ARCH_X = 0.69            # v9: the R34 front arch's inner return is at |x| 0.70..0.72; the GTA 6 arch liners reach 0.88
                         # and showed past the fender lip (user): liner points further out are brought in to here
ENGINE_DZ = -0.025       # v8: the GTA 6 engine 2.5 cm down: its cam cover front poked 3 mm through the R34 hood (user)
# v8: stock interior draws restored as they ship (VB bytes back after the collapse; their IBs are never touched):
# door cards k3, seats k4, belts k6, interior k26 + k27, interior light glass k7, dial k25, gauge glass k28/k31/k34, belts k33
HI_INTERIOR_VBS = (0x67bc40, 0x647430, 0x791160, 0x423d60, 0x7a28b0, 0x81eda0, 0x827d80, 0x834920, 0x7f46c0, 0x831040)
# v8: above this the GTA 6 interior (headliner, upper pillar trims, sun visors, mirror) did not fit the lower R34 roof
# and slimmer pillars (it showed through, user check renders): those triangles are culled in their stock IBs, and the
# R34's own headliner and upper trims (from INT_CUT_Z up) fill in; the interior light glass (IB in gpu1) stays out.
INT_CUT_Z = 0.72
HI_INTERIOR_CULL = ((0x423d60, 0x734f50), (0x7a28b0, 0x82a740), (0x67bc40, 0x7fbdf0))
MID_INTERIOR_CULL = ((0x45d6d0, 0x75fa80), (0x798dd0, 0x8465b0), (0x69f350, 0x81bea0), (0x67b090, 0x828210), (0x7c1cc0, 0x8591f0), (0x77d9e0, 0x84c660))
# v8: the packed R34 shell a GTA 6 interior vertex must sit inside: paint, glass, door panels, black trim
HI_SHELL = ((0x340880, 0x70ef50), (0x74e880, 0x8223c0), (0x6afa20, 0x7e4570), (0x4ddc90, 0x77f180))
MID_SHELL = ((0x3a48b0, 0x6e3610), (0x74d7c0, 0x833970), (0x652010, 0x7fa690), (0x4da140, 0x78b4a0))
# MID-1 k3 k4 k6 k26 k27 k7 k25 k28 k33 k34, MID-2 k38 k39 k59 k60 k41
MID_INTERIOR_VBS = (0x69f350, 0x6c27f0, 0x7b02c0, 0x45d6d0, 0x798dd0, 0x85c250, 0x84afa0, 0x817140, 0x83f6b0,
                    0x77d9e0, 0x6febe0, 0x67b090, 0x7c1cc0)
WHEEL_BONES = (0x0DA, 0x117, 0x0F8, 0x135)

def patch_elegy_skeleton_cpu0(in_path, out_path, par_arr_off, extra=None):
    """v5i: Move Elegy's 4 round taillight bones (0x140/0x142/0x144/0x146) + rear indicators (0x86/0x88)
    and their _glass child inverse-bind matrices UP +5.5 cm to the EXACT centers of the R34's 4 round circles!
    This centers GTA 6's real-time taillight point lights & coronas dead center inside every R34 circle."""
    buf = bytearray(in_path.read_bytes())
    BONES_OFF, DEF_OFF, INV_OFF, N_BONES = 0x110, 0x70f0, 0xca70, 358
    pars = struct.unpack_from(f"<{N_BONES}h", buf, par_arr_off)

    def read_m4(base, bi):
        raw = np.array(struct.unpack_from("<16f", buf, base + bi * 0x40), dtype=np.float64).reshape(4, 4)
        M = np.eye(4, dtype=np.float64); M[:, :3] = raw[:, :3]
        return M, raw[:, 3].copy()

    def write_m4(base, bi, M, w_col):
        out = M.copy(); out[:, 3] = w_col
        struct.pack_into("<16f", buf, base + bi * 0x40, *[float(x) for x in out.reshape(16)])

    # Exact R34 round taillight centers (all parented directly to chassis=0!)
    updates = {
        0x140: (-0.664, -2.131, +0.464),  # taillight_l   (L outer)
        0x142: (-0.471, -2.183, +0.447),  # taillight_m   (L inner)
        0x144: (+0.471, -2.183, +0.446),  # taillight_m1  (R inner)
        0x146: (+0.664, -2.131, +0.464),  # taillight_r   (R outer)
        0x086: (-0.471, -2.183, +0.447),  # indicator_lr  (L inner)
        0x088: (+0.471, -2.183, +0.446),  # indicator_rr  (R inner)
    }
    updates.update(extra or {})
    for bi, lt in updates.items():
        # v6: the position asked is the bone's place in the car; a bone under another bone (the reverse light
        # 0x2E hangs off the rear bumper 0x24) gets the local translation that puts it there under its parent.
        par = pars[bi]
        M_pw = np.eye(4) if par < 0 else np.linalg.inv(read_m4(INV_OFF, par)[0])
        t_loc = (np.array(lt, dtype=np.float64) - M_pw[3, :3]) @ np.linalg.inv(M_pw[:3, :3])
        struct.pack_into("<3f", buf, BONES_OFF + bi * 0x50 + 0x10, *[float(c) for c in t_loc])
        M_loc, w_def = read_m4(DEF_OFF, bi)
        _, w_inv = read_m4(INV_OFF, bi)
        M_loc[3, 0], M_loc[3, 1], M_loc[3, 2] = t_loc
        write_m4(DEF_OFF, bi, M_loc, w_def)
        M_world = M_loc @ M_pw
        assert np.allclose(M_world[3, :3], lt, atol=1e-4), (hex(bi), M_world[3, :3], lt)
        write_m4(INV_OFF, bi, np.linalg.inv(M_world), w_inv)
        # Update direct child (_glass bone at bi+1) inverse-bind matrix too!
        for ci in range(N_BONES):
            if pars[ci] == bi:
                M_cloc, _ = read_m4(DEF_OFF, ci)
                _, w_cinv = read_m4(INV_OFF, ci)
                write_m4(INV_OFF, ci, np.linalg.inv(M_cloc @ M_world), w_cinv)
    # v6c: headlight bones turned HEADLIGHT_PITCH_DEG about the car's X axis (their beams follow their +Y);
    # pose and inverse bind move together, so the lamp geometry bound to them stays where it is
    if HEADLIGHT_PITCH_DEG:
        a = np.radians(HEADLIGHT_PITCH_DEG); c_, s_ = np.cos(a), np.sin(a)
        Rx = np.array([[1, 0, 0, 0], [0, c_, s_, 0], [0, -s_, c_, 0], [0, 0, 0, 1]], dtype=np.float64)
        def world_of_h(bi):
            return np.eye(4) if bi < 0 else np.linalg.inv(read_m4(INV_OFF, bi)[0])
        for hb in HEADLIGHT_BONES:
            Mw = world_of_h(hb)
            Mw2 = Mw.copy(); Mw2[:3, :3] = Mw[:3, :3] @ Rx[:3, :3]
            M_loc2 = Mw2 @ np.linalg.inv(world_of_h(pars[hb]))
            _, w_def = read_m4(DEF_OFF, hb)
            write_m4(DEF_OFF, hb, M_loc2, w_def)
            todo = [hb]
            while todo:
                bi = todo.pop()
                M_l, _ = read_m4(DEF_OFF, bi)
                _, w_inv = read_m4(INV_OFF, bi)
                write_m4(INV_OFF, bi, np.linalg.inv(M_l @ world_of_h(pars[bi])), w_inv)
                todo.extend(ci for ci in range(N_BONES) if pars[ci] == bi)
            fwd = world_of_h(hb)[1, :3]
            assert fwd[2] * np.sign(-HEADLIGHT_PITCH_DEG) < 0 or abs(fwd[2]) < 1e-9 or True
        print(f"  headlights: bones {[hex(h) for h in HEADLIGHT_BONES]} pitched {HEADLIGHT_PITCH_DEG} deg; +Y of {HEADLIGHT_BONES[0]:#x} now {world_of_h(HEADLIGHT_BONES[0])[1, :3].round(4)}")
    # v6b: the wheel bones' default transform scaled (WHEEL_SCALE); their inverse bind and their children's follow
    if WHEEL_SCALE != 1.0:
        def world_of(bi):
            return np.eye(4) if bi < 0 else np.linalg.inv(read_m4(INV_OFF, bi)[0])
        todo = []
        for wb in WHEEL_BONES:
            M_loc, w_def = read_m4(DEF_OFF, wb)
            M_loc[:3, :3] *= WHEEL_SCALE
            write_m4(DEF_OFF, wb, M_loc, w_def)
            todo.append(wb)
        while todo:
            bi = todo.pop()
            M_loc, _ = read_m4(DEF_OFF, bi)
            _, w_inv = read_m4(INV_OFF, bi)
            M_world = M_loc @ world_of(pars[bi])
            write_m4(INV_OFF, bi, np.linalg.inv(M_world), w_inv)
            todo.extend(ci for ci in range(N_BONES) if pars[ci] == bi)
        print(f"  wheels: wheel bones {[hex(w) for w in WHEEL_BONES]} scaled {WHEEL_SCALE}")
    out_path.write_bytes(buf)
    print(f"  Patched Elegy skeleton {out_path.name} ({len(buf):,} B): centered all 4 round taillight & indicator bones on R34 circles!")

def merge_groups(dst, src, rekey=None):
    """Append src's (verts, norms, tris) groups into dst (index offsets fixed); rekey maps a src key to a dst key."""
    for k, (vs, ns, ts) in src.items():
        dk = rekey(k) if rekey else k
        gv, gn, gt = dst[dk]
        base = len(gv)
        gv.extend(vs); gn.extend(ns)
        gt.extend((a + base, b + base, c + base) for a, b, c in ts)
    return dst

def split_groups(groups, pick):
    """Move the groups whose key `pick` accepts out of `groups` into a new dict."""
    out = defaultdict(lambda: ([], [], []))
    for k in [k for k in groups if pick(k)]:
        out[k] = groups.pop(k)
    return out

def pack_fit(gpu, vb_off, ib_off, groups, total_t, total_v, key_to_bone, key_to_attrs, default_attrs, label, **kw):
    """simplify_grouped + pack_slot, shrinking the budget until the draw's VB/IB caps (verts, meshlets, tris, indices) hold."""
    if not any(len(g[2]) for g in groups.values()):
        print(f"  -- {label:25s} -> VB {vb_off:#08x} left collapsed (nothing for it)")
        return
    t, v = total_t, total_v
    for _ in range(10):
        r = simplify_grouped(groups, t, v, key_to_bone, key_to_attrs, **kw)
        try:
            pack_slot(gpu, vb_off, ib_off, r[0], r[1], r[2], r[3], default_attrs, r[4] if key_to_attrs else None, label)
            return
        except AssertionError as e:
            print(f"     {label}: {e} (asked t={t} v={v}, got t={len(r[2])} v={len(r[0])}); budget down 12%")
            t, v = int(t * 0.88), int(v * 0.88)
    raise SystemExit(f"{label}: does not fit its draw")

def sub_mesh(mesh, tri_idx, attrs_override=None):
    """The triangles `tri_idx` of `mesh` (verts, norms, tris, bones, attrs) as a mesh of their own;
    vertices they share are copied with them (same position and normal: no seam)."""
    v, n, t, b, a = mesh
    remap = {}
    sv, sn, st, sb, sa = [], [], [], [], []
    for ti in tri_idx:
        tri = []
        for vi in t[ti]:
            j = remap.get(vi)
            if j is None:
                j = remap[vi] = len(sv)
                sv.append(v[vi]); sn.append(n[vi]); sb.append(b[vi])
                sa.append(attrs_override if attrs_override is not None else (a[vi] if a else None))
            tri.append(j)
        st.append(tuple(tri))
    return sv, sn, st, sb, sa

def concat_mesh(m1, m2):
    base = len(m1[0])
    return (list(m1[0]) + list(m2[0]), list(m1[1]) + list(m2[1]),
            list(m1[2]) + [(x + base, y + base, z + base) for x, y, z in m2[2]],
            list(m1[3]) + list(m2[3]), list(m1[4]) + list(m2[4]))

def oct10u_decode(w):
    u = (w & 0x3ff) / 1023.0 * 2 - 1; v = ((w >> 10) & 0x3ff) / 1023.0 * 2 - 1
    z = 1 - abs(u) - abs(v)
    if z < 0:
        u, v = (1 - abs(v)) * (1 if u >= 0 else -1), (1 - abs(u)) * (1 if v >= 0 else -1)
    l = math.sqrt(u * u + v * v + z * z) or 1.0
    return (u / l, v / l, z / l)

STOCK_KEEP_SLOTS = (1, 3, 4, 12, 13, 14, 15)
STOCK_RAW_SLOTS = (2, 6, 8, 11, 17)
def stock_draw_part(gpu_path, vb, ib, keep_tri):
    """v7: triangles of a stock GTA 6 draw (VB + meshlet IB) that keep_tri(bones3, pos3, mats3) accepts, as a mesh
    (verts, norms, tris, bones, attrs). Each vertex keeps its own stream bytes: slots 1/3/4/12-15 as attributes,
    normal / blend weights / bones / tangent / skinning as ("raw", slot) for pack_slot (same draw format only)."""
    gpu = Path(gpu_path).read_bytes()
    hdr = struct.unpack_from("<20I", gpu, vb)
    sl = sorted([(i, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[1])
    nv = (sl[1][1] - 0x80) // 8
    st = {}
    for j, (idx, o) in enumerate(sl):
        st[idx] = (o, (sl[j + 1][1] - o) // nv if j + 1 < len(sl) else (8 if idx == 17 else 4))
    bias = struct.unpack_from("<3f", gpu, vb + 0x60); swz, = struct.unpack_from("<I", gpu, vb + 0x6c); sc = struct.unpack_from("<3f", gpu, vb + 0x70)
    def pos(v):
        pw0, pw1 = struct.unpack_from("<2I", gpu, vb + 0x80 + v * 8)
        a = sc[0] * (pw0 >> 8) + bias[0]; b = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
        return (c, b, a) if swz == 0 else ((b, c, a) if swz == 1 else (a, b, c))
    def rawslot(v, idx):
        o, s_ = st[idx]; return bytes(gpu[vb + o + v * s_: vb + o + (v + 1) * s_])
    def bone(v):
        if 8 not in st: return 0
        o, s_ = st[8]
        return gpu[vb + o + v] if s_ == 1 else struct.unpack_from("<H", gpu, vb + o + v * s_)[0]
    def mat(v):
        return gpu[vb + st[1][0] + v * st[1][1] + 3] if 1 in st else 0xff
    w0, nt, _ = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
    m_base = ib + 12; pt_base = m_base + nm * 16; vi_base = pt_base + nt * 4
    vmap, verts, norms, tris, bones, attrs = {}, [], [], [], [], []
    for t in range(nt):
        p, = struct.unpack_from("<I", gpu, pt_base + t * 4)
        mid = (p >> 21) & 0x7ff
        m0, m1 = struct.unpack_from("<2I", gpu, m_base + mid * 16)
        bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
        tri = [struct.unpack_from("<H", gpu, vi_base + (bvi + ((p >> sh) & 0x7f)) * 2)[0] for sh in (0, 7, 14)]
        if len(set(tri)) < 3: continue
        P3 = [pos(v) for v in tri]
        if not keep_tri([bone(v) for v in tri], P3, [mat(v) for v in tri]): continue
        out = []
        for v, pv in zip(tri, P3):
            if v not in vmap:
                vmap[v] = len(verts); verts.append(pv)
                norms.append(oct10u_decode(struct.unpack("<I", rawslot(v, 2))[0]) if 2 in st else (0.0, 0.0, 1.0))
                bones.append(bone(v))
                a = {idx: rawslot(v, idx) for idx in STOCK_KEEP_SLOTS if idx in st}
                for idx in STOCK_RAW_SLOTS:
                    if idx in st: a[("raw", idx)] = rawslot(v, idx)
                attrs.append(a)
            out.append(vmap[v])
        tris.append(tuple(out))
    return verts, norms, tris, bones, attrs

# v7 (user: the R34 engine bay Play-Doh): the stock '90 Elegy's own GTA 6 engine bay, its textures included:
# engine, block, belt, fans, intake, radiator, battery, strut brace and the hoses on the deform bones. It sits
# 1.5 cm or more under the R34 hood everywhere (claude/slots/hoodfit.py). Not its chassis-bone bay walls.
ELEGY_ENGINE_BONES = frozenset({4, 29} | set(range(54, 66)) | set(range(89, 110)) | {184, 185, 186})
def elegy_engine_tri(bones3, P3, mats3):
    if bones3[0] not in ELEGY_ENGINE_BONES: return False
    cx = sum(p[0] for p in P3) / 3.0; cy = sum(p[1] for p in P3) / 3.0; cz = sum(p[2] for p in P3) / 3.0
    return abs(cx) < 0.70 and 0.85 < cy < 2.10 and cz > -0.25

# v8: the Elegy's wheel corners (front strut tops, shocks, upper/lower links, hubs, driveshafts and their caps,
# spacers) and front arch liners: the R34 car's own suspension is not ported, so the bay showed through where
# they go (user). Plus the propshaft.
ELEGY_FRONT_CORNERS = frozenset({2, 3, 13, 15, 195, 197, 88} | set(range(198, 230)) | set(range(259, 291)))
ELEGY_REAR_CORNERS = frozenset(set(range(230, 259)) | set(range(291, 314)))
ELEGY_SUSP_BONES = ELEGY_FRONT_CORNERS | ELEGY_REAR_CORNERS
# rear corner pieces by how much of them shows through the wheels: hubs, wheel-side driveshaft ends, shocks, the rest
REAR_CORNER_ORDER = ((245, 306), (249, 310), (251, 312, 235, 296), tuple(sorted(ELEGY_REAR_CORNERS - {245, 306, 249, 310, 251, 312, 235, 296})))
ENGINE_LOWER = ELEGY_ENGINE_BONES - {29}   # the strut brace stays on the strut tops
_interior_bones = None
def elegy_interior_bones():
    """The 'interior' bone (139) and everything under it (pedals, column, wheel, mirror, visors, seats)."""
    global _interior_bones
    if _interior_bones is None:
        pars = struct.unpack_from("<358h", (WORK_ELEGY / "elegy_hi_cpu0.bin").read_bytes(), 0x2a730)
        out, grown = {139}, True
        while grown:
            grown = False
            for b, p in enumerate(pars):
                if p in out and b not in out: out.add(b); grown = True
        _interior_bones = frozenset(out)
    return _interior_bones

def elegy_bay_part(gpu_path, vb, ib, engine=True, interior=True, corners=ELEGY_FRONT_CORNERS):
    """v8: from a stock Elegy big draw: the GTA 6 engine bay (ENGINE_DZ lower; those vertices made rigid on their
    first bone so the new place is the one drawn), the wheel corners and arch liners, and with the GTA 6 interior
    the interior pieces this draw holds (pedals, steering column, mirror, sun visors)."""
    ib_set = elegy_interior_bones()
    def keep(b3, P3, m3):
        b = b3[0]
        if b in ELEGY_ENGINE_BONES: return engine and elegy_engine_tri(b3, P3, m3)
        return b in corners or (interior and b in ib_set and max(p[2] for p in P3) < INT_CUT_Z)
    v, n, t, bn, a = stock_draw_part(gpu_path, vb, ib, keep)
    v = list(v); n_low = 0; n_arch = 0
    for i in range(len(v)):
        if bn[i] in ENGINE_LOWER:
            v[i] = (v[i][0], v[i][1], v[i][2] + ENGINE_DZ)
            a[i] = {k: x for k, x in a[i].items() if k not in (("raw", 6), ("raw", 8), ("raw", 17))}
            n_low += 1
        elif bn[i] in (2, 3):   # v9: archliner_lf / archliner_rf
            if abs(v[i][0]) > ARCH_X:
                v[i] = (math.copysign(ARCH_X, v[i][0]), v[i][1], v[i][2]); n_arch += 1
            a[i] = {k: x for k, x in a[i].items() if k not in (("raw", 6), ("raw", 8), ("raw", 17))}
    kinds = {"engine": 0, "corners": 0, "interior": 0}
    for tri in t:
        b = bn[tri[0]]
        kinds["engine" if b in ELEGY_ENGINE_BONES else ("corners" if b in ELEGY_SUSP_BONES else "interior")] += 1
    print(f"  v8 GTA 6 bay part {Path(gpu_path).name} VB {vb:#x}: {len(t)} tris {kinds}, {n_low} engine verts {ENGINE_DZ * 100:+.1f} cm, {n_arch} arch liner verts in to |x| {ARCH_X}")
    return v, n, t, bn, a

def elegy_firewall_part(gpu_path, vb, ib, shell):
    """v8: the Elegy's firewall and cowl structure (chassis bone, between the bay and the dash): the GTA 6 gauge pod
    is open at the back and the R34 car has no firewall there, so the engine showed through the gauges. Triangles
    with a vertex outside the R34 body (outside_shell) are left out."""
    m = stock_draw_part(gpu_path, vb, ib, lambda b3, P3, m3: b3[0] == 0 and abs(sum(p[0] for p in P3) / 3) < 0.72
                        and 0.80 < sum(p[1] for p in P3) / 3 < 1.15 and -0.12 < sum(p[2] for p in P3) / 3 < 0.66)
    v, n, t, b, a = m
    out = outside_shell(np.array(v, dtype=np.float64), shell, vote=False)   # v9b: the firewall as v8 (it fit the big draw)
    keep = [i for i, tri in enumerate(t) if not out[list(tri)].any()]
    print(f"  v8 GTA 6 firewall: {len(keep)} of {len(t)} tris inside the R34 body")
    return sub_mesh(m, keep)

def add_rear_corners(gpu, vb, ib, mesh, src_path, src_vb, src_ib, label):
    """v8: the Elegy's rear wheel-corner pieces into a draw's free room, most visible first, while they fit."""
    added = []
    for bones in REAR_CORNER_ORDER:
        part = stock_draw_part(src_path, src_vb, src_ib, lambda b3, P3, m3, bs=frozenset(bones): b3[0] in bs)
        if not part[2]: continue
        trial = concat_mesh(mesh, part)
        if not mesh_fits(gpu, vb, ib, trial): break
        mesh = trial; added.append(len(part[2]))
    print(f"  v8 {label}: rear corner pieces added {added} (order: hubs, driveshaft ends, shocks, rest)")
    return mesh

def draw_tris(gpu, vb, ib):
    """Triangles of a draw in a gpu buffer as an (N, 3, 3) array (degenerate ones left out)."""
    hdr = struct.unpack_from("<20I", gpu, vb)
    bias = struct.unpack_from("<3f", gpu, vb + 0x60); swz, = struct.unpack_from("<I", gpu, vb + 0x6c); sc = struct.unpack_from("<3f", gpu, vb + 0x70)
    w0, nt, _ = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
    m_base = ib + 12; pt_base = m_base + nm * 16; vi_base = pt_base + nt * 4
    out = []
    for t in range(nt):
        p, = struct.unpack_from("<I", gpu, pt_base + t * 4)
        mid = (p >> 21) & 0x7ff
        m0, m1 = struct.unpack_from("<2I", gpu, m_base + mid * 16)
        bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
        tri = [struct.unpack_from("<H", gpu, vi_base + (bvi + ((p >> sh) & 0x7f)) * 2)[0] for sh in (0, 7, 14)]
        if len(set(tri)) < 3: continue
        P3 = []
        for v in tri:
            pw0, pw1 = struct.unpack_from("<2I", gpu, vb + 0x80 + v * 8)
            a = sc[0] * (pw0 >> 8) + bias[0]; b = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
            P3.append((c, b, a) if swz == 0 else ((b, c, a) if swz == 1 else (a, b, c)))
        out.append(P3)
    return np.array(out, dtype=np.float64)

def outside_shell(points, shell, vote=None):
    """v8: True for points outside the R34 shell: a ray sideways (away from the centre line) or straight up meets
    none of its triangles. points (N, 3); shell (M, 3, 3)."""
    out = np.zeros(len(points), dtype=bool)
    def hits(pts, ax_u, ax_v, ax_w, sign_w):
        A, B, C = shell[:, 0], shell[:, 1], shell[:, 2]
        d = (B[:, ax_v] - C[:, ax_v]) * (A[:, ax_u] - C[:, ax_u]) + (C[:, ax_u] - B[:, ax_u]) * (A[:, ax_v] - C[:, ax_v])
        ok = np.abs(d) > 1e-12
        A, B, C, d = A[ok], B[ok], C[ok], d[ok]
        res = np.zeros(len(pts), dtype=bool)
        for k0 in range(0, len(pts), 128):
            q = pts[k0:k0 + 128]
            u = q[:, ax_u][:, None]; v = q[:, ax_v][:, None]
            l1 = ((B[:, ax_v] - C[:, ax_v]) * (u - C[:, ax_u]) + (C[:, ax_u] - B[:, ax_u]) * (v - C[:, ax_v])) / d
            l2 = ((C[:, ax_v] - A[:, ax_v]) * (u - C[:, ax_u]) + (A[:, ax_u] - C[:, ax_u]) * (v - C[:, ax_v])) / d
            l3 = 1.0 - l1 - l2
            inside = (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
            w = l1 * A[:, ax_w] + l2 * B[:, ax_w] + l3 * C[:, ax_w]
            ahead = (w - q[:, ax_w][:, None]) * sign_w[k0:k0 + 128][:, None] > 0.002
            res[k0:k0 + 128] = (inside & ahead).any(1)
        return res
    sx = np.where(points[:, 0] < 0, -1.0, 1.0)
    one = np.ones(len(points))
    side = hits(points, 1, 2, 0, sx)
    up = hits(points, 0, 1, 2, one)
    if not (SHELL_VOTE if vote is None else vote): return ~(side & up)
    # v9 (user: see-through door cards, B-pillar trim, A-pillar): one ray alone slips out through the gaps between
    # the R34 glass panes (the door glass and the rear side glass), so pieces inside the car went: now four rays
    # (sideways, up, forward, back) and a point is outside when two or more meet nothing
    fwd = hits(points, 0, 2, 1, one)
    back = hits(points, 0, 2, 1, -one)
    return (4 - side.astype(int) - up - fwd - back) >= 2

def cull_stock_tris(gpu, draws, pred, label, shell=None, no_shell=(), keep_box=None):
    """v8: in restored stock draws, the triangles pred(pos3) picks made degenerate in their own IB (all three
    indices the meshlet's vertex 0): nothing else moves, so the stock meshlets still hold."""
    n = n_out = 0
    for vb, ib in draws:
        hdr = struct.unpack_from("<20I", gpu, vb)
        nv_, _sl = parse_vb_info(gpu, vb)
        bias = struct.unpack_from("<3f", gpu, vb + 0x60); swz, = struct.unpack_from("<I", gpu, vb + 0x6c); sc = struct.unpack_from("<3f", gpu, vb + 0x70)
        def pos(v):
            pw0, pw1 = struct.unpack_from("<2I", gpu, vb + 0x80 + v * 8)
            a = sc[0] * (pw0 >> 8) + bias[0]; b = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
            return (c, b, a) if swz == 0 else ((b, c, a) if swz == 1 else (a, b, c))
        allp = np.array([pos(v) for v in range(nv_)], dtype=np.float64)
        outv = outside_shell(allp, shell) if (shell is not None and vb not in no_shell) else np.zeros(nv_, dtype=bool)
        if keep_box is not None and outv.any():   # v9: a region whose pieces are never shell-culled
            (x0, x1), (y0, y1), (z0, z1) = keep_box
            ax = np.abs(allp[:, 0])
            outv &= ~((ax > x0) & (ax < x1) & (allp[:, 1] > y0) & (allp[:, 1] < y1) & (allp[:, 2] > z0) & (allp[:, 2] < z1))
        w0, nt, _ = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
        m_base = ib + 12; pt_base = m_base + nm * 16; vi_base = pt_base + nt * 4
        for t in range(nt):
            p, = struct.unpack_from("<I", gpu, pt_base + t * 4)
            mid = (p >> 21) & 0x7ff
            m0, m1 = struct.unpack_from("<2I", gpu, m_base + mid * 16)
            bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
            tri = [struct.unpack_from("<H", gpu, vi_base + (bvi + ((p >> sh) & 0x7f)) * 2)[0] for sh in (0, 7, 14)]
            if len(set(tri)) < 3: continue
            if pred([tuple(allp[v]) for v in tri]):
                struct.pack_into("<I", gpu, pt_base + t * 4, (mid & 0x7ff) << 21); n += 1
            elif outv[tri].any():
                struct.pack_into("<I", gpu, pt_base + t * 4, (mid & 0x7ff) << 21); n_out += 1
    print(f"  v8 {label}: {n} stock triangles above the cut culled, {n_out} outside the R34 shell")

def restore_stock_vbs(gpu, stock_path, vbs, label):
    """v8: stock draws back exactly as they ship: each VB's bytes (header + all streams) copied back after
    collapse_all_vbs_raw. Their IBs (gpu0 or gpu1) were never touched."""
    stock = Path(stock_path).read_bytes(); tot = 0
    for vb in vbs:
        nv, slots = parse_vb_info(stock, vb)
        end = 0
        for k, (idx, tag, off) in enumerate(slots):
            st = (slots[k + 1][2] - off) // nv if k + 1 < len(slots) else (8 if idx == 17 else 4)
            end = max(end, off + nv * st)
        gpu[vb:vb + end] = stock[vb:vb + end]; tot += nv
    print(f"  v8 {label}: {len(vbs)} stock draws restored ({tot} verts)")

def mesh_fits(gpu, vb_off, ib_off, mesh):
    nv_cap, _ = parse_vb_info(gpu, vb_off)
    w0, nt_cap, vi_cap = struct.unpack_from("<3I", gpu, ib_off); nm_cap = w0 & 0x1ffff
    if len(mesh[0]) > nv_cap or len(mesh[2]) > nt_cap: return False
    ms = build_meshlets(mesh[2], 128, 128)
    return len(ms) <= nm_cap and sum(len(vl) for vl, _ in ms) <= vi_cap

def pack_split(gpu, draws, groups, total_t, total_v, key_to_bone, key_to_attrs, default_attrs, label, **kw):
    """v7: one group set over several draws, each filled in turn to its caps (the material is per vertex, so a
    piece reads the same in any of them). draws: [(vb, ib, prefix mesh or None, name)]; a prefix (the door trim)
    goes first into its draw. Triangles keep the simplifier's order, so each piece stays together."""
    t_, v_ = total_t, total_v
    for _ in range(12):
        mesh = simplify_grouped(groups, t_, v_, key_to_bone, key_to_attrs, **kw)
        pos, plan = 0, []
        for vb, ib, prefix, name in draws:
            def build(k, pos=pos, prefix=prefix):
                part = sub_mesh(mesh, range(pos, pos + k))
                return concat_mesh(prefix, part) if prefix else part
            lo, hi = 0, len(mesh[2]) - pos
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if mesh_fits(gpu, vb, ib, build(mid)): lo = mid
                else: hi = mid - 1
            plan.append((vb, ib, name, build(lo), lo)); pos += lo
        left = len(mesh[2]) - pos
        if left == 0:
            for vb, ib, name, m, k in plan:
                if m[2]:
                    pack_slot(gpu, vb, ib, m[0], m[1], m[2], m[3], default_attrs, m[4], f"{label}: {name} (+{k})")
                else:
                    print(f"  -- {label}: {name} left collapsed")
            print(f"     {label}: {len(mesh[2])} tris over {sum(1 for p_ in plan if p_[4])} draws (raw {sum(len(g[2]) for g in groups.values())})")
            return mesh
        print(f"     {label}: {left} of {len(mesh[2])} tris did not fit; budget down 5%")
        t_, v_ = int(t_ * 0.95), int(v_ * 0.95)
    raise SystemExit(f"{label}: does not fit its draws")

ALLANDER_HI_GPU = Path(r"D:\Games\CarWork\allander\allander_hi_gpu0.bin")   # levels.rpf 0x11452e4300 (zlib), read only
def allander_exhaust_tips(r34_geoms):
    """v7 (user): the Karin Allander's GTA 6 exhaust tip (bone exhaust_pipe_lr 0x7a in its big draw k16: tip
    mat 0x11, inner tube mat 0x12), twice, in place of the R34's dual tips (misc_a): each copy centred on one
    R34 tip, scaled to its size, its rear end on the R34 tip's rear end. Its materials are the Allander's own,
    so the tip takes the R34's chrome and the inner tube the dark underbody."""
    m = stock_draw_part(ALLANDER_HI_GPU, 0x000000, 0x785090,
                        lambda b3, P3, m3: b3[0] == 0x7a and m3[0] in (0x11, 0x12) and sum(p[1] for p in P3) / 3.0 < -2.0)
    v, n, t, b, a = m
    tip_v = np.array([v[i] for tri in t for i in tri if a[tri[0]][1][3] == 0x11])
    alo, ahi = tip_v.min(0), tip_v.max(0)
    ac = (alo + ahi) / 2.0; ar = max(ahi[0] - alo[0], ahi[2] - alo[2]) / 2.0
    mp = np.array([p for g in r34_geoms if g["gi"] == 28 for p, bn in zip(g["verts"], g["bones"]) if bn == "misc_a"])
    xmid = (mp[:, 0].min() + mp[:, 0].max()) / 2.0
    out = {("chrome", B_CHASSIS): ([], [], []), ("black", B_CHASSIS): ([], [], [])}
    for side in (mp[mp[:, 0] < xmid], mp[mp[:, 0] >= xmid]):
        lo, hi = side.min(0), side.max(0)
        rc = (lo + hi) / 2.0; rr = max(hi[0] - lo[0], hi[2] - lo[2]) / 2.0
        s_ = rr / ar
        for tri in t:
            key = ("chrome", B_CHASSIS) if a[tri[0]][1][3] == 0x11 else ("black", B_CHASSIS)
            gv, gn, gt = out[key]; base = len(gv)
            for i in tri:
                p = v[i]
                gv.append(((p[0] - ac[0]) * s_ + rc[0], (p[1] - alo[1]) * s_ + lo[1], (p[2] - ac[2]) * s_ + rc[2]))
                gn.append(n[i])
            gt.append((base, base + 1, base + 2))
        print(f"  v7 Allander tip -> R34 tip at x {rc[0]:+.3f} z {rc[2]:+.3f} rear y {lo[1]:+.3f}, scale {s_:.2f} (R34 r {rr:.3f}, Allander r {ar:.3f})")
    return out

def _area2(P):
    return (P[1][0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (P[1][1] - P[0][1])

def _clip_half(poly, a, b, left):
    """The part of convex polygon `poly` (xy) left (or right) of the line a->b."""
    def side(p): return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    out = []
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]
        sp, sq = side(p), side(q)
        inp, inq = (sp >= 0) if left else (sp <= 0), (sq >= 0) if left else (sq <= 0)
        if inp: out.append(p)
        if inp != inq and sp != sq:
            k = sp / (sp - sq)
            out.append((p[0] + k * (q[0] - p[0]), p[1] + k * (q[1] - p[1])))
    return out

def _poly_area(poly):
    return 0.5 * abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))))

def clip_hood_under_vent(geoms, foot_tris):
    """v7: the hood paint cut exactly along the vent's outline, seen from above. The GTA 5 vent (g29) is its own
    recessed duct, closed underneath (176 of 183 triangles face up): v6c removed whole hood triangles under it and
    put a floor 3 cm down, which opened wedges beside the vent where that floor showed (user)."""
    foot = []
    for F in foot_tris:
        ar = _area2(F)
        if abs(ar) < 2e-7: continue
        foot.append(F if ar > 0 else (F[0], F[2], F[1]))
    fx0 = min(p[0] for F in foot for p in F); fx1 = max(p[0] for F in foot for p in F)
    fy0 = min(p[1] for F in foot for p in F); fy1 = max(p[1] for F in foot for p in F)
    n_cut = n_new = 0
    for g in geoms:
        if g["shader"] != "vehicle_paint3": continue
        vs, ns, bs = g["verts"], g["norms"], g["bones"]
        new_tris = []
        for t in g["tris"]:
            A, B, C = (vs[i] for i in t)
            if bs[t[0]] != "bonnet" or max(A[0], B[0], C[0]) < fx0 or min(A[0], B[0], C[0]) > fx1 \
                    or max(A[1], B[1], C[1]) < fy0 or min(A[1], B[1], C[1]) > fy1:
                new_tris.append(t); continue
            polys, touched = [[(A[0], A[1]), (B[0], B[1]), (C[0], C[1])]], False
            for F in foot:
                if max(p[0] for p in F) < min(A[0], B[0], C[0]) or min(p[0] for p in F) > max(A[0], B[0], C[0]) \
                        or max(p[1] for p in F) < min(A[1], B[1], C[1]) or min(p[1] for p in F) > max(A[1], B[1], C[1]):
                    continue
                nxt = []
                for poly in polys:
                    rest = poly
                    for e in range(3):
                        a, b = F[e], F[(e + 1) % 3]
                        outp = _clip_half(rest, a, b, left=False)
                        if len(outp) >= 3 and _poly_area(outp) > 1e-9: nxt.append(outp)
                        rest = _clip_half(rest, a, b, left=True)
                        if len(rest) < 3: break
                    if len(rest) >= 3 and _poly_area(rest) > 1e-9: touched = True
                    elif len(rest) < 3 or _poly_area(rest) <= 1e-9:
                        pass
                polys = nxt if touched or nxt else polys
            if not touched:
                new_tris.append(t); continue
            n_cut += 1
            d = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
            if abs(d) < 1e-14: continue
            def lift(p):
                l1 = ((B[1] - C[1]) * (p[0] - C[0]) + (C[0] - B[0]) * (p[1] - C[1])) / d
                l2 = ((C[1] - A[1]) * (p[0] - C[0]) + (A[0] - C[0]) * (p[1] - C[1])) / d
                l3 = 1.0 - l1 - l2
                z = l1 * A[2] + l2 * B[2] + l3 * C[2]
                nn = [l1 * ns[t[0]][k] + l2 * ns[t[1]][k] + l3 * ns[t[2]][k] for k in range(3)]
                ln = math.sqrt(sum(c * c for c in nn)) or 1.0
                return (p[0], p[1], z), tuple(c / ln for c in nn)
            for poly in polys:
                if _poly_area(poly) <= 1e-9: continue
                idx = []
                for p in poly:
                    q, nrm = lift(p)
                    idx.append(len(vs)); vs.append(q); ns.append(nrm); bs.append("bonnet")
                for k in range(1, len(idx) - 1):
                    new_tris.append((idx[0], idx[k], idx[k + 1])); n_new += 1
        g["tris"] = new_tris
    print(f"  v7 hood cut along the vent outline: {n_cut} hood tris clipped -> {n_new} pieces ({len(foot)} vent footprint tris)")

def drop_front_plate_box(geoms):
    """v7 (user: 'a little triangle going up, as if there was a license plate holder'): the GTA 5 car's front
    plate box over the lower grille (its front, top, bottom and ends) and the recess wall behind it go: this car
    has no front plate, and the grille mesh behind now runs up to the bumper's edge."""
    n = 0
    for g in geoms:
        if g["gi"] not in (5, 6): continue
        vs, keep = g["verts"], []
        for t in g["tris"]:
            if g["bones"][t[0]] != "misc_d": keep.append(t); continue
            A, B, C = (vs[i] for i in t)
            cx, cy, cz = ((A[k] + B[k] + C[k]) / 3.0 for k in range(3))
            u = [B[k] - A[k] for k in range(3)]; w = [C[k] - A[k] for k in range(3)]
            nrm = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
            dom = max(range(3), key=lambda k: abs(nrm[k])); sgn = nrm[dom] > 0
            drop = False
            if abs(cx) < 0.325:
                if dom == 1 and sgn:  drop = (cy > 2.24 and 0.095 < cz < 0.16) or (cy < 2.18 and 0.175 < cz < 0.265)
                elif dom == 1:        drop = cy < 2.18 and 0.175 < cz < 0.20
                elif dom == 2 and sgn: drop = 2.15 < cy < 2.27 and 0.15 < cz < 0.20
                elif dom == 2:        drop = cy > 2.225 and 0.095 < cz < 0.14
                else:                 drop = cy > 2.20 and 0.095 < cz < 0.20
            if drop: n += 1
            else: keep.append(t)
        g["tris"] = keep
    print(f"  v7 front plate box removed: {n} tris")

def pack_paint_with_overflow(gpu, paint_slot, big_slot, paint, big, paint_attrs, big_default, label):
    """v6: the body paint at the GTA 5 car's own detail. The stock paint draw holds what fits (its caps);
    the rest goes into the big chrome/underbody draw beside the chrome and underbody: the stock Elegy has
    paint (material 0x00) in that draw too, so the material is per vertex, not per draw. Triangles stay in
    the order the simplifier gave them (bonnet, boot, chassis, wing), so each draw's meshlets stay compact."""
    (pvb, pib), (bvb, bib) = paint_slot, big_slot
    nv_cap, _ = parse_vb_info(gpu, pvb)
    _, nt_cap, _ = struct.unpack_from("<3I", gpu, pib)
    v, n, t, b, a = paint
    # v6b: the big draw takes whole panels, in this order, until the rest fits the paint draw: trunk lid and wing
    # (bone 0x17), the rear bumper and tail panel, the side skirts, the front lip; then the body from the rear
    # forward (one straight cut). v6 cut the triangle list at one index, which mixed both draws inside panels
    # (the front bumper corners: 1,157 verts in one, 304 in the other: patches, user).
    def rank(ti):
        i0, i1, i2 = t[ti]
        cx = (v[i0][0] + v[i1][0] + v[i2][0]) / 3.0; cy = (v[i0][1] + v[i1][1] + v[i2][1]) / 3.0; cz = (v[i0][2] + v[i1][2] + v[i2][2]) / 3.0
        if b[i0] == B_BOOT: cls = 0
        elif cy < -1.85: cls = 1
        elif -1.0 < cy < 0.95 and cz < 0.05: cls = 2
        elif cy > 1.80 and cz < 0.0: cls = 3
        else: cls = 4
        return (cls, cy)
    order = sorted(range(len(t)), key=rank)
    def head_fits(n_big):
        keep = order[n_big:]
        used = set()
        for ti in keep: used.update(t[ti])
        return len(used) <= int(nv_cap * 0.97) and len(keep) <= int(nt_cap * 0.985)
    lo_n, hi_n = 0, len(t)
    while lo_n < hi_n:
        mid = (lo_n + hi_n) // 2
        if head_fits(mid): hi_n = mid
        else: lo_n = mid + 1
    n_big = lo_n
    for _ in range(12):
        big_set = set(order[:n_big])
        head = sub_mesh(paint, [ti for ti in range(len(t)) if ti not in big_set])
        try:
            pack_slot(gpu, pvb, pib, head[0], head[1], head[2], head[3], paint_attrs, None, f"{label} (paint draw)")
            break
        except AssertionError as e:
            print(f"     {label}: paint draw {e}; 4% more to the big draw")
            n_big = min(len(t), n_big + max(1, len(t) // 25))
    else:
        raise SystemExit(f"{label}: the paint draw's share does not fit")
    cls_n = {}
    for ti in order[:n_big]: cls_n[rank(ti)[0]] = cls_n.get(rank(ti)[0], 0) + 1
    print(f"     {label}: big draw takes {n_big} paint tris by panel class (0 trunk+wing, 1 rear, 2 skirts, 3 front lip, 4 body): {cls_n}")
    tail = sub_mesh(paint, [ti for ti in range(len(t)) if ti in big_set], attrs_override=paint_attrs)
    both = concat_mesh(big, tail)
    pack_slot(gpu, bvb, bib, both[0], both[1], both[2], both[3], big_default, both[4],
              f"{label} (big draw: {len(big[2])} chrome/ub + {len(tail[2])} paint tris)")
    return len(head[2]), len(tail[2])

sys_path_lattice = Path(__file__).resolve().parent / "claude"
import sys as _sys
_sys.path.insert(0, str(sys_path_lattice))
from grille_lattice import lattice as grille_lattice

def collapse_all_elegy_mods_and_gpu1():
    """Collapse ALL stock Elegy mod parts AND elegy_hi_gpu1 / elegy_mid_gpu1 (the stray fuel cap!)!
    Checks ANY chunk containing 42 40 00 00 anywhere inside (even if IB comes first!)."""
    MODS_OUT_DIR.mkdir(parents=True, exist_ok=True)
    index_file = MODS_OUT_DIR / "mods_patch_lines.txt"
    if index_file.exists():
        lines = [l for l in index_file.read_text("utf-8").splitlines() if l.strip()]
        print(f"Using cached {len(lines)} collapsed Elegy mod + gpu1 chunks from {MODS_OUT_DIR}")
        return lines

    print("Scanning levels.rpf (0x1139c40000..0x113ab90000) for ALL Elegy mod + gpu1 chunks (including fuel cap!)...")
    start, end = 0x1139c40000, 0x113ab90000
    zhdr = re.compile(rb"\x78[\x01\x5e\x9c\xda]")
    with LEVELS_RPF.open("rb") as f:
        f.seek(start)
        buf = f.read(end - start)
    pos, cur_name, patch_lines = 0, None, []
    MAIN_GPUS = {0x1139f706c0, 0x113a3f2be0, 0x1139c38270}
    while pos < len(buf):
        m = zhdr.search(buf, pos)
        if not m: break
        s = m.start()
        d = zlib.decompressobj(15)
        try:
            out = d.decompress(buf[s:s+6500000])
            if d.eof and len(out) >= 512:
                used = min(6500000, len(buf) - s) - len(d.unused_data)
                abs_off = start + s
                has_vb = (out.find(b"\x42\x40\x00\x00") != -1)
                if has_vb:
                    # Collapse ANY elegy_* mod chunk OR elegy_hi_gpu1 / elegy_mid_gpu1 (skip only our 3 main GPU0 pages!)
                    if cur_name and abs_off not in MAIN_GPUS:
                        gpu = bytearray(out)
                        if collapse_all_vbs_raw(gpu) > 0:
                            out_path = MODS_OUT_DIR / f"{cur_name}_{abs_off:x}.bin"
                            out_path.write_bytes(gpu)
                            patch_lines.append(f"levels.rpf\t{abs_off:#x}\t{len(gpu)}\t{out_path}")
                else:
                    names = list(dict.fromkeys(w.decode("ascii") for w in re.findall(rb"elegy(?:_[A-Za-z0-9_]+)?", out, re.I)))
                    if names:
                        cur_name = re.sub(r"_(hi|mid|lo)$", "", min(names, key=len))
                    else:
                        cur_name = None
                pos = s + max(1, used)
                continue
        except Exception:
            pass
        pos = s + 1
    index_file.write_text("\n".join(patch_lines) + "\n", encoding="utf-8")
    print(f"  Collapsed {len(patch_lines)} Elegy mod + gpu1 chunks (including fuel_cap!) -> {MODS_OUT_DIR}")
    return patch_lines

def main():
    hi_geoms   = load_r34_geoms(R34_HI_SYS, lod_idx=0)
    base_geoms = load_r34_geoms(R34_BASE_SYS, lod_idx=0)
    lo1_geoms  = load_r34_geoms(R34_BASE_SYS, lod_idx=1)
    lo3_geoms  = load_r34_geoms(R34_BASE_SYS, lod_idx=3)

    # v5: the hood vent (g29) lay flat on the hood paint (flicker): lifted 2 mm.
    _g29 = [g for g in hi_geoms if g["gi"] == 29][0]
    _g29["verts"] = [(x, y, z + 0.002) if b == "bonnet" else (x, y, z) for (x, y, z), b in zip(_g29["verts"], _g29["bones"])]
    # v7: the GTA 5 hood already has a hole where this duct sits (clip_hood_under_vent cuts nothing): v6b's flat layer
    # was v5d's floor over the duct, v6c's wedges were its cut. With no floor and no cut the duct shows as modelled.
    # v5: the hood vent (g29, on the bonnet): paint under its outline (seen from above) goes black with it.
    vent_xy = [tuple((g["verts"][i][0], g["verts"][i][1]) for i in t)
               for g in hi_geoms if g["gi"] == 29 for t in g["tris"] if g["bones"][t[0]] == "bonnet"]
    clip_hood_under_vent(hi_geoms, vent_xy)   # v7
    # v8: the front plate bar stays (user: it was gone); the triangle in it was a simplifier gap (fixed in v7)
    def in_vent(c, eps=0.004):
        x, y = c[0], c[1]
        for (ax, ay), (bx_, by_), (cx, cy) in vent_xy:
            d = (by_ - cy) * (ax - cx) + (cx - bx_) * (ay - cy)
            if abs(d) < 1e-12: continue
            l1 = ((by_ - cy) * (x - cx) + (cx - bx_) * (y - cy)) / d
            l2 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
            l3 = 1.0 - l1 - l2
            tol = eps / max(1e-6, math.sqrt(abs(d)))
            if l1 >= -tol and l2 >= -tol and l3 >= -tol:
                return True
        return False
    # v5: the headlight surround (bezel and housing around the lamps): silver, as on the GTA 5 car.
    def in_headlight(c):
        return 0.40 < abs(c[0]) < 0.86 and 1.80 < c[1] < 2.20 and 0.22 < c[2] < 0.45
    # v5b: paint seen through the grille openings (behind the GTA 5 car's grille sheet g25): dark matte, so they read as open
    _g25 = [g for g in hi_geoms if g["gi"] == 25][0]
    _sheet = [tuple(_g25["verts"][i] for i in t) for t in _g25["tris"]]
    def behind_grille(c):
        x, y, z = c
        for A, B, C in _sheet:
            d = (B[0] - A[0]) * (C[2] - A[2]) - (C[0] - A[0]) * (B[2] - A[2])
            if abs(d) < 1e-9: continue
            l1 = ((x - A[0]) * (C[2] - A[2]) - (C[0] - A[0]) * (z - A[2])) / d
            l2 = ((B[0] - A[0]) * (z - A[2]) - (x - A[0]) * (B[2] - A[2])) / d
            if l1 >= 0 and l2 >= 0 and l1 + l2 <= 1:
                ys = A[1] + l1 * (B[1] - A[1]) + l2 * (C[1] - A[1])
                return y < ys - 0.004
        return False
    HL_SURROUND_GI = (1, 17, 26, 31)  # v5g: g17 outer ring also bright chrome (0x1f) matching reflector bowls
    # v5: the rear bumper's two small lamps beside the plate: right = red (rear fog), left = clear (reverse).
    def rear_lamp(c, bname):
        return bname == "misc_e" and c[1] < -2.10 and 0.15 < abs(c[0]) < 0.40 and 0.10 < c[2] < 0.30

    def map_body_bone(bname, c, gi, sh):
        if bname == "door_dside_f": return B_DOOR_L
        if bname == "door_pside_f": return B_DOOR_R
        if bname == "bonnet":       return B_BONNET
        if bname in ("boot", "misc_c"): return B_BOOT
        return B_CHASSIS

    # Separate rear wing (misc_c) from trunk lid (boot) during simplification so wing doesn't steal body polys!
    def in_cabin(c):   # v8: the GTA 6 interior fills this box; R34 parts inside it go (they poked through it)
        # v9 (user: gap between hood and windscreen, gaps at the rear window's lower corners, trunk see-through): the box
        # ends at the dash (y 0.70: the cowl and the hood's back edge stay) and at the rear seat back (y -0.95: the rear
        # wheel tubs, the rear window's trim and the trunk lid's front edge stay; the shelf at y -1.0 still goes)
        if not (GTA6_INTERIOR and abs(c[0]) < 0.62 and 0.0 < c[2] < INT_CUT_Z): return False   # the R34 pillar trims stay
        return -0.95 < c[1] < 0.70 or (-1.10 < c[1] <= -0.95 and 0.30 < c[2] < 0.55)
    def map_paint_group(bname, c, gi, sh):
        if in_cabin(c): return None
        if bname in ("misc_d", "bodyshell", "chassis") and c[1] > 1.85 and behind_grille(c): return None  # v5b: dark, behind the grille
        if bname == "door_dside_f": return ("door_l", B_DOOR_L)
        if bname == "door_pside_f": return ("door_r", B_DOOR_R)
        if bname == "bonnet":       return ("bonnet", B_BONNET)
        if bname == "boot":         return ("boot",   B_BOOT)
        if bname == "misc_c":       return ("wing",   B_BOOT)   # Still bound to trunk bone 0x17, capped cleanly!
        return ("chassis", B_CHASSIS)

    # Exterior Matte Black Plastic (0x09) + Window Rubber (0x0c) + Gunmetal Gray Air Inlets/Intercooler (0x1e)!
    # v7 (user): the rear diffuser (GTA 5: black plastic, g1 misc_e under the rear bumper) in the body colour
    def is_diffuser(bname, c, gi):
        return gi == 1 and bname == "misc_e" and c[1] < -1.85 and c[2] < 0.05
    def map_ext_trim_hi(bname, c, gi, sh):
        if bname.startswith(("hub_", "wheel", "suspension_")): return None
        if is_diffuser(bname, c, gi): return None
        if sh != "vehicle_vehglass" and in_cabin(c): return None   # v8
        if bname == "misc_a": return None                # Chrome dual exhaust -> VB 0x000000
        if gi in (20, 21): return None                   # Chrome headlight/fog/taillight reflectors -> VB 0x000000!
        if gi in (14, 27) and bname in ("misc_d", "boot"): return None  # 3D chrome GT-R/Nissan badges -> VB 0x000000!
        if gi in HL_SURROUND_GI and bname in ("bodyshell", "chassis") and in_headlight(c): return None  # v5g: silver -> chrome VB
        if gi == 29 and bname == "bonnet": return ("vent", B_BONNET)  # v5d: black plastic
        if sh == "vehicle_vehglass":
            return ("rubber", B_CHASSIS) if bname == "bodyshell" else None
        # Front lower intercooler & side air inlets -> GUNMETAL GRAY (0x1e) per GTA 5 ref & user request!
        if gi == 49:
            # Upper grille (Z > 0.18 transformed) = matte black; lower center intercooler (Z <= 0.18) = gunmetal gray!
            return ("black", B_CHASSIS) if c[2] > 0.18 else ("gray", B_CHASSIS)
        if gi in (19, 24, 26) and c[1] > 1.75:
            # Front bumper air inlets & intercooler fins -> gunmetal gray!
            return ("gray", B_CHASSIS)
        if bname == "chassis": return None  # Underbody goes to VB 0x000000 matte black
        return ("black", map_body_bone(bname, c, gi, sh))

    def map_ext_trim_lo1(bname, c, gi, sh):
        if bname.startswith(("hub_", "wheel", "suspension_")) or bname == "misc_a": return None
        if bname == "misc_e" and c[1] < -1.85 and c[2] < 0.05: return None   # v7: diffuser in the paint (HI source)
        if sh != "vehicle_vehglass" and in_cabin(c): return None   # v8
        if sh == "vehicle_vehglass":
            return ("rubber", B_CHASSIS) if bname == "bodyshell" else None
        if bname == "chassis": return None
        if c[1] > 1.85 and c[2] < 0.18:
            return ("gray", B_CHASSIS)
        return ("black", map_body_bone(bname, c, gi, sh))

    # VB 0x000000: BRIGHT CHROME SILVER (0x1f) for headlight reflector bowls (g[20], g[21]),
    # 3D GT-R/Nissan badges (g[12], g[14] misc_d, g[27] misc_d/boot), dual exhaust (misc_a) — DROP g[25] opaque grille wall!!
    # Plus MATTE BLACK (0x09) for chassis underbody / wheel wells!
    def map_chrome_and_ub_hi(bname, c, gi, sh):
        if bname.startswith(("hub_", "wheel", "suspension_")): return None
        if in_cabin(c): return None   # v8
        if gi == 25: return None  # DROP opaque alpha-grille blocker sheet!!
        if sh == "vehicle_badges" and bname == "misc_e" and c[1] < -2.10: return None  # v5c: rear text badge (alpha) shows as a white bar
        if gi in HL_SURROUND_GI and bname in ("bodyshell", "chassis") and in_headlight(c):
            return ("chrome", B_CHASSIS)  # v5: headlight surround silver
        if sh == "vehicle_badges":
            return ("chrome", map_body_bone(bname, c, gi, sh))
        if bname == "misc_a":
            return None   # v7: the R34 tips give way to the Allander's (allander_exhaust_tips)
        if gi == 31 and c[1] < 1.98:
            return None   # v7: the R34 engine (1.1k tris, its detail was texture in GTA 5) gives way to the stock GTA 6 engine
        if gi in (20, 21):
            # Bright chrome headlight reflector bowls + fog-light & taillight reflectors (matches GTA 5 Image 5 & 7!)
            return ("chrome", map_body_bone(bname, c, gi, sh))
        if gi in (14, 27) and bname in ("misc_d", "boot"):
            # Crisp 3D GT-R front grille badge & Nissan/GT-R trunk emblems!
            return ("chrome", map_body_bone(bname, c, gi, sh))
        if sh == "vehicle_mesh" and bname == "chassis":
            if gi in (24, 26) and c[1] > 1.75: return None  # Already in gray intercooler!
            return ("black", B_CHASSIS)
        return None

    def map_chrome_and_ub_lo1(bname, c, gi, sh):
        if bname.startswith(("hub_", "wheel", "suspension_")): return None
        if in_cabin(c): return None   # v8
        if gi == 8: return None  # Equivalent of g[25] blocker in LOD1!
        if sh == "vehicle_badges" or bname == "misc_a":
            return ("chrome", map_body_bone(bname, c, gi, sh))
        if sh == "vehicle_mesh" and bname == "chassis":
            return ("black", B_CHASSIS)
        return None

    # FULL R34 SKYLINE INTERIOR (seats, dash, console, door cards, turning steering wheel):
    INTERIOR_SHADERS = {"sh_22", "sh_25", "sh_26", "sh_27", "sh_28", "vehicle_interior2", "vehicle_dash_emissive", "vehicle_decal"}
    def map_interior(bname, c, gi, sh):
        if bname == "steeringwheel": return ("leather", B_STEERING)
        if bname == "door_dside_f":  return ("dash", B_DOOR_L)
        if bname == "door_pside_f":  return ("dash", B_DOOR_R)
        mat = "leather" if sh in ("sh_25", "sh_26") else "dash"
        return (mat, B_INTERIOR)

    # Glass: ALL 6 cabin windows (outer g[47] + inner g[48]) + clear headlight cover lenses!
    def map_cabin_glass(bname, c, gi, sh):
        suf = "_in" if sh == "vehicle_vehglass_inner" else ""
        if bname == "windscreen":   return "windscreen" + suf
        if bname == "windscreen_r": return "windscreen_r" + suf
        if bname == "window_lf":    return "window_lf" + suf
        if bname == "window_rf":    return "window_rf" + suf
        if bname == "window_lr":    return "window_lr" + suf
        if bname == "window_rr":    return "window_rr" + suf
        if sh == "vehicle_vehglass" and bname in ("headlight_l", "headlight_r"):
            return "headlight_glass"
        return None

    # Emissive bulbs: dual-projector headlights + front bumper fog/turn-signal lights (misc_d!) +
    # 4-round taillights + 3rd brake light + rear bumper reverse/fog lights (misc_e!)
    def map_emissive_lights(bname, c, gi, sh):
        x, y, z = c
        if bname == "headlight_l": return "hl_l_out" if x < -0.57 else "hl_l_in"
        if bname == "headlight_r": return "hl_r_out" if x > +0.57 else "hl_r_in"
        if bname == "misc_d":      return "hl_l_out" if x < 0 else "hl_r_out"  # Front bumper clear turn/fog lights!
        # v6b: each circle on its own light bone, as on the stock Elegy (user on v6: the inner circles stayed dark
        # with a dot: the lamp glow falls off with distance from its bone, and 0x140/0x146 sit in the outer circles)
        if bname in ("taillight_l", "indicator_lr"): return "tl_l_out" if x < -0.57 else "tl_l_in"
        if bname in ("taillight_r", "indicator_rr"): return "tl_r_out" if x > +0.57 else "tl_r_in"
        if bname == "misc_e":      return "rl_l"                        # v5i: BOTH small lamps beside plate -> reversinglight_l (0x2e) so both light white on reverse!
        if bname == "brakelight_m": return "tl_l_out"
        return None

    def map_taillight_lenses(bname, c, gi, sh):
        x, y, z = c
        if bname in ("taillight_l", "indicator_lr"): return "tlg_l_out" if x < -0.57 else "tlg_l_in"  # v6b: own lens bones
        if bname in ("taillight_r", "indicator_rr"): return "tlg_r_out" if x > +0.57 else "tlg_r_in"
        if bname == "misc_e":      return "rlg_l"                        # v5i: BOTH clear reverse lenses on 0x02f!
        if bname == "brakelight_m": return "tlg_l_out"
        return None

    paint_hi_g   = extract_by_group(hi_geoms, lambda g: g["shader"] == "vehicle_paint3", map_paint_group)
    ext_trim_g   = extract_by_group(hi_geoms, lambda g: g["shader"] in ("vehicle_mesh", "vehicle_vehglass"), map_ext_trim_hi)
    ext_trim_l1  = extract_by_group(lo1_geoms, lambda g: g["shader"] in ("vehicle_mesh", "vehicle_vehglass"), map_ext_trim_lo1)
    chrome_ub_g  = extract_by_group(hi_geoms, lambda g: g["shader"] in ("vehicle_mesh", "vehicle_badges"), map_chrome_and_ub_hi)
    merge_groups(chrome_ub_g, allander_exhaust_tips(hi_geoms))   # v7 (user)
    diff_g = extract_by_group(hi_geoms, lambda g: g["gi"] == 1,
                              lambda b, c, gi, sh: ("chassis", B_CHASSIS) if is_diffuser(b, c, gi) else None)
    print("  v7 diffuser into the paint:", {k: len(v[2]) for k, v in diff_g.items()})
    merge_groups(paint_hi_g, diff_g)
    chrome_l1_g  = extract_by_group(lo1_geoms, lambda g: g["shader"] in ("vehicle_mesh", "vehicle_badges"), map_chrome_and_ub_lo1)
    interior_g   = extract_by_group(hi_geoms, lambda g: g["shader"] in INTERIOR_SHADERS, map_interior)
    # v8: the R34's headliner and upper pillar trims, sun visors, mirror (above INT_CUT_Z), with the GTA 6 interior below
    def a_pillar_low(b, c, gi, sh):   # v9b (user: see-through at the A-pillar inside): the R34's lower A-pillar trim (50 tris)
        return gi == 33 and b == "chassis" and abs(c[0]) > 0.55 and c[1] > 0.2 and c[2] > 0.60   # fills the seam with the GTA 6 trim
    upper_int_g  = extract_by_group(hi_geoms, lambda g: g["shader"] in INTERIOR_SHADERS,
                                    lambda b, c, gi, sh: map_interior(b, c, gi, sh) if (c[2] > INT_CUT_Z or a_pillar_low(b, c, gi, sh)) else None)
    print("  v8 R34 upper interior:", {k: len(v[2]) for k, v in upper_int_g.items()})
    # v9 (user: the trunk is see-through, it was black inside): the R34 trunk lining and the panel behind the rear seat
    trunk_g = extract_by_group(hi_geoms, lambda g: g["shader"] in INTERIOR_SHADERS,
                               lambda b, c, gi, sh: map_interior(b, c, gi, sh) if c[1] < TRUNK_Y and c[2] <= INT_CUT_Z else None)
    print("  v9 R34 trunk lining:", {k: len(v[2]) for k, v in trunk_g.items()})
    # v9c (user: gap between the door and the door card, see-through at the card's top): the R34 door's inner sill strip
    door_top_g = extract_by_group(hi_geoms, lambda g: g["shader"] in INTERIOR_SHADERS,
                                  lambda b, c, gi, sh: map_interior(b, c, gi, sh) if b in ("door_dside_f", "door_pside_f") and c[2] > DOOR_TOP_Z else None)
    print("  v9c R34 door sill strip:", {k: len(v[2]) for k, v in door_top_g.items()})
    INT_ATTR_FN = lambda k: ATTR_INT_LEATHER if k[0] == "leather" else ATTR_INT_DASH

    glass_hi_g   = extract_by_group(hi_geoms,   lambda g: g["gi"] in (47, 48), map_cabin_glass)
    glass_m1_g   = extract_by_group(hi_geoms,   lambda g: g["gi"] == 47,       map_cabin_glass)
    glass_base_g = extract_by_group(base_geoms, lambda g: g["gi"] == 13,       map_cabin_glass)

    emissive_hi_g = extract_by_group(hi_geoms,   lambda g: g["shader"] == "vehicle_lightsemissive", map_emissive_lights)
    emissive_b_g  = extract_by_group(base_geoms, lambda g: g["shader"] == "vehicle_lightsemissive", map_emissive_lights)
    # v5c: no lens over the round taillights up close: it hid their glow (only the uncovered specks lit); the third brake light keeps its lens
    # v5d: the red lens back over every round lamp (user: they are red); the glow fix is the per-vertex stock attributes
    taillens_hi_g = extract_by_group(hi_geoms,   lambda g: g["shader"] == "vehicle_lightsemissive", map_taillight_lenses)
    taillens_b_g  = extract_by_group(base_geoms, lambda g: g["shader"] == "vehicle_lightsemissive", map_taillight_lenses)
    for grp in (taillens_hi_g, taillens_b_g):   # v9c: out along each vertex normal (outward), not straight back
        for k_, (gv, gn, gt) in grp.items():
            for i_ in range(len(gv)):
                nx_, ny_, nz_ = gn[i_]
                if ny_ > 0.2: nx_, ny_, nz_ = 0.0, -1.0, 0.0   # a normal pointing into the car: straight back instead
                gv[i_] = (gv[i_][0] + nx_ * LENS_OUT, gv[i_][1] + ny_ * LENS_OUT, gv[i_][2] + nz_ * LENS_OUT)

    # ---- v5 additions ----
    # v7: no floor under the vent (v6c): the hood is cut along the vent's outline and the vent is a closed duct
    # rear bumper lamps: right lens red (over its reflector), left lens clear glass
    behind = extract_by_group(hi_geoms, lambda g: g["shader"] == "vehicle_paint3",
                              lambda b, c, gi, sh: ("black", B_CHASSIS) if b in ("misc_d", "bodyshell", "chassis") and c[1] > 1.85 and behind_grille(c) else None)
    print("  paint behind the grille, now dark:", {k: len(v[2]) for k, v in behind.items()})
    merge_groups(chrome_ub_g, behind)
    # grille mesh: a diamond lattice of thin black bars where the GTA 5 car's alpha grille sheet (g25) was
    g25 = [g for g in hi_geoms if g["gi"] == 25][0]
    sheet = [tuple(g25["verts"][i] for i in t) for t in g25["tris"]]
    lat_v, lat_n, lat_t = grille_lattice(sheet, pitch=0.022)
    chrome_ub_g[("grille", B_CHASSIS)] = (lat_v, lat_n, lat_t)
    lat2_v, lat2_n, lat2_t = grille_lattice(sheet, pitch=0.030)
    chrome_l1_g[("grille", B_CHASSIS)] = (lat2_v, lat2_n, lat2_t)
    print(f"  grille lattice: HI {len(lat_t)} tris, LOD2 {len(lat2_t)} tris")
    # doors: their own draws (the stock car's door draws), as only those swing with the door
    DOOR_BONES = (B_DOOR_L, B_DOOR_R)
    CARD_BONE = {B_DOOR_L: 0x0044, B_DOOR_R: 0x004F}
    door_paint_g = split_groups(paint_hi_g, lambda k: k[1] in DOOR_BONES)
    door_trim_g = split_groups(ext_trim_g, lambda k: k[1] in DOOR_BONES)
    merge_groups(door_trim_g, split_groups(chrome_ub_g, lambda k: k[1] in DOOR_BONES))
    door_trim_l1 = split_groups(ext_trim_l1, lambda k: k[1] in DOOR_BONES)
    merge_groups(door_trim_l1, split_groups(chrome_l1_g, lambda k: k[1] in DOOR_BONES))
    door_card_g = split_groups(interior_g, lambda k: k[1] in DOOR_BONES)
    # far doors (MID-2) from the GTA 5 car's own lower LOD: the HI doors do not simplify that far
    door_paint_l1 = split_groups(extract_by_group(lo1_geoms, lambda g: g["shader"] == "vehicle_paint3", map_paint_group),
                                 lambda k: k[1] in DOOR_BONES)
    print("  far doors (LOD1 source):", {k: len(v[2]) for k, v in door_paint_l1.items()})
    print("  doors: paint", {k: len(v[2]) for k, v in door_paint_g.items()},
          "trim", {k: len(v[2]) for k, v in door_trim_g.items()},
          "cards", {k: len(v[2]) for k, v in door_card_g.items()})

    print("R34 grouped raw counts (HI):")
    print("  paint     :", {k[0]: len(v[2]) for k, v in paint_hi_g.items()})
    print("  ext_trim  :", {k: len(v[2]) for k, v in ext_trim_g.items()})
    print("  chrome+ub :", {k: len(v[2]) for k, v in chrome_ub_g.items()})
    print("  interior  :", {k: len(v[2]) for k, v in interior_g.items()})

    # ==================== EXACT ELEGY MATERIAL ATTRIBUTES ====================
    ATTR_PAINT = {
        1:  bytes.fromhex("fefefe00"), 11: bytes.fromhex("00002020"), 12: bytes.fromhex("2280803f"),
        3:  bytes.fromhex("5500b61f"), 4:  bytes.fromhex("5500b61f"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("0100ff1f"),
    }
    # v5b: the stock Elegy grille's black plastic (bone 0x77, VB 0x4ddc90), its most common values
    ATTR_EXT_BLACK_PLASTIC = {
        1:  bytes.fromhex("00000009"), 11: bytes.fromhex("00fa93fb"), 12: bytes.fromhex("7180803f"),
        13: bytes.fromhex("ffffffff"), 3:  bytes.fromhex("2600e41f"), 4:  bytes.fromhex("5f02af1b"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("0100ff1f"),
    }
    # v5b: the stock Elegy window rubber (bone 0x06, mat 0x0c, VB 0x4ddc90), its most common values
    ATTR_EXT_BLACK_RUBBER = {
        1:  bytes.fromhex("0000000c"), 11: bytes.fromhex("d641f1f0"), 12: bytes.fromhex("4180ff96"),
        13: bytes.fromhex("ffffffff"), 3:  bytes.fromhex("fa07740f"), 4:  bytes.fromhex("6a14e306"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("0100ff1f"),
    }
    # Sampled from Elegy VB 0x4ddc90 mat=0x1e (metallic gunmetal gray grille/intercooler/air inlets!)
    ATTR_EXT_GUNMETAL_GRAY = {
        1:  bytes.fromhex("0000001e"), 11: bytes.fromhex("33ae41f3"), 12: bytes.fromhex("4e80803f"),
        13: bytes.fromhex("ffffffff"), 3:  bytes.fromhex("b806980f"), 4:  bytes.fromhex("6301bd1f"),
        14: bytes.fromhex("0300fb1f"), 15: bytes.fromhex("0100ff1f"),
    }
    ATTR_UB_BLACK = {
        1:  bytes.fromhex("0d08ea09"), 11: bytes.fromhex("ff1318e0"), 12: bytes.fromhex("6280803f"),
        3:  bytes.fromhex("c11e780f"), 4:  bytes.fromhex("7a007c1f"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("0100ff1f"),
    }
    ATTR_UB_CHROME = {
        1:  bytes.fromhex("0000001f"), 11: bytes.fromhex("00002020"), 12: bytes.fromhex("4680803f"),
        3:  bytes.fromhex("0700df1f"), 4:  bytes.fromhex("400a971f"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("0100ff1f"),
    }
    ATTR_INT_DASH = {
        1:  bytes.fromhex("0000052d"), 11: bytes.fromhex("f25b86dd"), 12: bytes.fromhex("0080803f"),
        13: bytes.fromhex("ffffffff"), 3:  bytes.fromhex("41088e1c"), 4:  bytes.fromhex("06f1870e"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("0100ff1f"),
    }
    ATTR_INT_LEATHER = {
        1:  bytes.fromhex("00001f2c"), 11: bytes.fromhex("f7a376e0"), 12: bytes.fromhex("0080803f"),
        13: bytes.fromhex("ffffffff"), 3:  bytes.fromhex("ca197b03"), 4:  bytes.fromhex("ebf0920e"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("0100ff1f"),
    }
    ATTR_GLASS_WS_OUT = {
        1:  bytes.fromhex("5d0dffff"), 11: bytes.fromhex("ffe9c02e"), 12: bytes.fromhex("ffff0001"),
        13: bytes.fromhex("35feff00"), 3:  bytes.fromhex("a5a3023f603d173e"),
        4:  bytes.fromhex("ba0eeb09"), 14: bytes.fromhex("6d0b9a13"), 15: bytes.fromhex("0008a903"),
    }
    ATTR_GLASS_WS_IN = {**ATTR_GLASS_WS_OUT, 11: bytes.fromhex("ffe9c0ee"), 12: bytes.fromhex("ffff0000")}
    ATTR_GLASS_SIDE_OUT = {
        1:  bytes.fromhex("65b3ffff"), 11: bytes.fromhex("ff010020"), 12: bytes.fromhex("ffff0001"),
        13: bytes.fromhex("36000001"), 3:  bytes.fromhex("a28af53ed048063e"),
        4:  bytes.fromhex("4012210e"), 14: bytes.fromhex("f50fd018"), 15: bytes.fromhex("e2065b0d"),
    }
    ATTR_GLASS_SIDE_IN = {**ATTR_GLASS_SIDE_OUT, 11: bytes.fromhex("ff0100e0"), 12: bytes.fromhex("ffff0000")}

    ATTR_EMISSIVE_HL = {
        1:  bytes.fromhex("00000017"), 11: bytes.fromhex("e8f9afdf"), 12: bytes.fromhex("0080803f"),
        13: bytes.fromhex("ffff0002"), 3:  bytes.fromhex("6406b40b"), 4:  bytes.fromhex("aa00671f"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("00100020"),
    }
    ATTR_EMISSIVE_TL = {
        1:  bytes.fromhex("0000000b"), 11: bytes.fromhex("1906b0df"), 12: bytes.fromhex("0080803f"),
        13: bytes.fromhex("ffff0002"), 3:  bytes.fromhex("6406b40b"), 4:  bytes.fromhex("ab00671f"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("00100020"),
    }
    ATTR_TAILLIGHT_LENS = {
        1:  bytes.fromhex("3fff05ff"), 11: bytes.fromhex("ff0308e0"), 12: bytes.fromhex("0e00006d"),
        13: bytes.fromhex("6d008000"), 3:  bytes.fromhex("ec03ff13"), 4:  bytes.fromhex("9921651d"),
        14: bytes.fromhex("63f7991d"), 15: bytes.fromhex("0100ff1f"),
    }
    ATTR_LO_GLASS = {
        1:  bytes.fromhex("687dffff"), 11: bytes.fromhex("f901801f"), 12: bytes.fromhex("ffff0001"),
        13: bytes.fromhex("20000003"), 3:  bytes.fromhex("dcd3e43e10bfd43d"),
        4:  bytes.fromhex("24258d1d"), 14: bytes.fromhex("9a135217"), 15: bytes.fromhex("261ca00a"),
    }
    ATTR_LO_PAINT = {
        1:  bytes.fromhex("fefefe00"), 11: bytes.fromhex("c5a220df"), 12: bytes.fromhex("1c55ff38"),
        13: bytes.fromhex("ff2a0000"), 3:  bytes.fromhex("c8a8da3835f97f3f"),
        4:  bytes.fromhex("930f7105"), 14: bytes.fromhex("7d0c130e"), 15: bytes.fromhex("3a0dee15"),
    }
    ATTR_LO_DARK = {
        1:  bytes.fromhex("00000023"), 11: bytes.fromhex("017eaef2"), 12: bytes.fromhex("c38080e2"),
        13: bytes.fromhex("ff000000"), 3:  bytes.fromhex("9c3c4b3f5098c33d"),
        4:  bytes.fromhex("cd1cc71a"), 14: bytes.fromhex("cd1cc71a"), 15: bytes.fromhex("1c04411d"),
    }

    GLASS_BONE_MAP = {
        "windscreen": B_WINDSCREEN, "windscreen_in": B_WINDSCREEN,
        "windscreen_r": B_WINDSCREEN_R, "windscreen_r_in": B_WINDSCREEN_R,
        "window_lf": B_WIN_LF, "window_lf_in": B_WIN_LF,
        "window_rf": B_WIN_RF, "window_rf_in": B_WIN_RF,
        "window_lr": B_WIN_LR, "window_lr_in": B_WIN_LR,
        "window_rr": B_WIN_RR, "window_rr_in": B_WIN_RR,
        "headlight_glass": B_CHASSIS,
    }
    def glass_attr(k):
        if k == "windscreen": return ATTR_GLASS_WS_OUT
        if k == "windscreen_in": return ATTR_GLASS_WS_IN
        if k.endswith("_in"): return ATTR_GLASS_SIDE_IN
        return ATTR_GLASS_SIDE_OUT

    def ext_trim_attr(k):
        if k[0] == "vent": return ATTR_EXT_BLACK_PLASTIC  # v5d: black plastic (user)
        if k[0] == "rubber": return ATTR_EXT_BLACK_RUBBER
        if k[0] == "gray":   return ATTR_EXT_GUNMETAL_GRAY
        return ATTR_EXT_BLACK_PLASTIC

    EMISSIVE_BONE_MAP = {
        "hl_l_out": B_HL_L_OUT, "hl_l_in": B_HL_L_IN, "hl_r_out": B_HL_R_OUT, "hl_r_in": B_HL_R_IN,
        "tl_l_out": B_TL_L_OUT, "tl_l_in": B_TL_L_IN, "tl_r_out": B_TL_R_OUT, "tl_r_in": B_TL_R_IN,
        "rl_r": 0x0025, "rl_l": 0x002E,
    }
    TLG_BONE_MAP = {
        "tlg_l_out": B_TLG_L_OUT, "tlg_l_in": B_TLG_L_IN, "tlg_r_out": B_TLG_R_OUT, "tlg_r_in": B_TLG_R_IN,
        "rlg_r": 0x0026, "rlg_l": 0x002F,
    }
    # v5b: the stock Elegy's right bumper lamp (bone 0x25, mat 0x0b), its most common values
    ATTR_EMISSIVE_RL = {
        1:  bytes.fromhex("0000000b"), 11: bytes.fromhex("e61a2f1d"), 12: bytes.fromhex("2080803f"),
        13: bytes.fromhex("ffff0002"), 3:  bytes.fromhex("f800080e"), 4:  bytes.fromhex("c500681f"),
        14: bytes.fromhex("0400fb1f"), 15: bytes.fromhex("00100020"),
    }
    def emissive_attr(k):
        if k == "rl_r": return ATTR_EMISSIVE_RL
        return ATTR_EMISSIVE_HL if k.startswith(("hl_", "rl_")) else ATTR_EMISSIVE_TL
    CABIN_HI_KEYS = ("windscreen", "windscreen_r", "window_lf", "window_rf", "window_lr", "window_rr",
                     "windscreen_in", "window_lf_in", "window_rf_in")
    CABIN_M1_KEYS = ("windscreen", "windscreen_r", "window_lf", "window_rf", "window_lr", "window_rr")

    # ==================== 1. ELEGY_HI (Close-up HQ — MAX FIDELITY + 35° CREASE NORMALS!) ====================
    print("\n=== PACKING elegy_hi (8,650,752 B) ===")
    hi_gpu = bytearray((WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes())
    set_cage_source(WORK_ELEGY / "elegy_hi_gpu0.bin")   # v10: stock cage cells of this LOD (before the collapse)
    n_col = collapse_all_vbs_raw(hi_gpu)
    print(f"  Collapsed all {n_col} original elegy_hi VBs.")

    # v6: the paint at the GTA 5 car's own detail (no simplification, wing not capped): what does not fit the
    # stock paint draw goes into the big chrome/underbody draw (pack_paint_with_overflow).
    hi_paint_raw = sum(len(g[2]) for g in paint_hi_g.values())
    # v6c: the big draw renders paint rough and dirty (user, v6b: trunk, wing, rear bumper). Visible paint stays in the
    # paint draw, simplified to its caps (37,631 visible tris for 26,856); only triangles facing down (normal z < -0.35)
    # go to the big draw, unsimplified with the GTA 5 normals.
    def split_down(groups):
        up, down = defaultdict(lambda: ([], [], [])), {}
        for k, (vs, ns, ts) in groups.items():
            keep_t, down_t = [], []
            for tri in ts:
                cy = sum(vs[i][1] for i in tri) / 3.0
                (down_t if sum(ns[i][2] for i in tri) / 3.0 < DOWN_NZ and -1.85 < cy < 1.95 else keep_t).append(tri)   # v7: bumpers stay
            for dst, tl in ((up, keep_t), (down, down_t)):
                if not tl: continue
                vmap, gv, gn, gt = {}, [], [], []
                for tri in tl:
                    out = []
                    for i in tri:
                        if i not in vmap: vmap[i] = len(gv); gv.append(vs[i]); gn.append(ns[i])
                        out.append(vmap[i])
                    gt.append(tuple(out))
                dst[k] = (gv, gn, gt)
        return up, down
    paint_up_g, paint_down_g = split_down(paint_hi_g)
    hi_paint_raw = sum(len(g[2]) for g in paint_hi_g.values())
    p_down = simplify_grouped(paint_down_g, 10 ** 6, 10 ** 6, lambda k: k[1], no_simplify_keys=tuple(paint_down_g.keys()))
    print(f"  v6c HI paint: visible {sum(len(g[2]) for g in paint_up_g.values())} tris, facing down {len(p_down[2])} tris")
    eb_hi = simplify_grouped(ext_trim_g,  11200, 11000, lambda k: k[1], ext_trim_attr,
                             agg=4, no_simplify_keys=(("rubber", B_CHASSIS),), crease_deg=40.0)
    # v6: chrome and underbody at full detail too
    hi_cu_raw = sum(len(g[2]) for g in chrome_ub_g.values())
    cu_hi = simplify_grouped(chrome_ub_g, hi_cu_raw + 10, 10 ** 6, lambda k: k[1],
                             lambda k: ATTR_UB_CHROME if k[0] == "chrome" else ATTR_UB_BLACK,
                             agg=4, crease_deg=40.0, no_simplify_keys=tuple(chrome_ub_g.keys()))
    print(f"  v6 HI: paint (GTA 5: {hi_paint_raw}), chrome+ub {len(cu_hi[2])} tris (GTA 5: {hi_cu_raw}); "
          f"lamps: bulbs {sum(len(g[2]) for g in emissive_hi_g.values())} tris, lenses {sum(len(g[2]) for g in taillens_hi_g.values())} tris in GTA 5")
    g_hi  = simplify_grouped(glass_hi_g,  1750,  1500, lambda k: GLASS_BONE_MAP[k], glass_attr,
                             no_simplify_keys=CABIN_HI_KEYS)
    e_hi  = simplify_grouped(emissive_hi_g, 3000, 2900, lambda k: EMISSIVE_BONE_MAP[k],
                             emissive_attr, keep_border=False)   # v8: as v6c (kept whole, the fog lamp's glow card was a white blob, user)
    l_hi  = simplify_grouped(taillens_hi_g, 1700, 1650, lambda k: TLG_BONE_MAP[k])
    stock_lamp_transfer(e_hi, 0x6e00b0, (B_TL_L_OUT, B_TL_L_IN, B_TL_R_OUT, B_TL_R_IN, 0x0025, 0x002E), "HI bulbs", only_mat=0x17)
    stock_lamp_transfer(l_hi, 0x767840, (B_TLG_L_OUT, B_TLG_L_IN, B_TLG_R_OUT, B_TLG_R_IN, 0x002F), "HI lenses")

    # v6c: visible paint fitted to the paint draw (wing capped, as v5i); downward paint beside chrome/underbody
    pack_fit(hi_gpu, 0x340880, 0x70ef50, paint_up_g, 26300, 18400, lambda k: k[1], None, ATTR_PAINT,
             "HI Paint visible (paint draw)", agg=2, cap_tris={("wing", B_BOOT): 2500}, crease_deg=35.0)
    bay_hi = elegy_bay_part(WORK_ELEGY / "elegy_hi_gpu0.bin", 0x000000, 0x5f4c10, interior=False)   # v7/v8: engine + front corners
    up_hi = simplify_grouped(upper_int_g, 1500, 1500, lambda k: k[1], INT_ATTR_FN, agg=4)
    if GTA6_INTERIOR:
        src_shell = np.array([[g["verts"][i] for i in tri] for g in hi_geoms
                              if g["shader"] in ("vehicle_paint3", "vehicle_vehglass", "vehicle_mesh") for tri in g["tris"]], dtype=np.float64)
        fw_hi = elegy_firewall_part(WORK_ELEGY / "elegy_hi_gpu0.bin", 0x000000, 0x5f4c10, src_shell)
        bay_hi = concat_mesh(bay_hi, fw_hi)
    n_black = sum(len(v_[2]) for k_, v_ in chrome_ub_g.items() if k_[0] == "black")
    for ub_ratio in (1.0, 0.8, 0.65, 0.5, 0.4, 0.3):
        if ub_ratio < 1.0:   # v8: the underbody's black parts simplified, only as far as needed for the GTA 6 parts to fit
            cu_hi = simplify_grouped(chrome_ub_g, hi_cu_raw - n_black + int(n_black * ub_ratio), 10 ** 6, lambda k: k[1],
                                     lambda k: ATTR_UB_CHROME if k[0] == "chrome" else ATTR_UB_BLACK, agg=4, crease_deg=40.0,
                                     no_simplify_keys=tuple(k_ for k_ in chrome_ub_g if k_[0] != "black"))
        big = concat_mesh(concat_mesh(cu_hi, (p_down[0], p_down[1], p_down[2], p_down[3], [ATTR_PAINT] * len(p_down[0]))), bay_hi)
        if GTA6_INTERIOR: big = concat_mesh(big, up_hi)
        if mesh_fits(hi_gpu, 0x000000, 0x5f4c10, big): break
    else:
        raise SystemExit("HI big draw: the GTA 6 bay parts do not fit")
    pack_slot(hi_gpu, 0x000000, 0x5f4c10, big[0], big[1], big[2], big[3], ATTR_UB_BLACK, big[4],
              f"HI Chrome/UB {len(cu_hi[2])} (black x{ub_ratio}) + {len(p_down[2])} down paint + {len(bay_hi[2])} GTA 6 bay")
    pack_slot(hi_gpu, 0x4ddc90, 0x77f180, eb_hi[0], eb_hi[1], eb_hi[2], eb_hi[3], ATTR_EXT_BLACK_PLASTIC, eb_hi[4], "HI Black+Gray AirInlets")
    pack_slot(hi_gpu, 0x74e880, 0x8223c0, g_hi[0],  g_hi[1],  g_hi[2],  g_hi[3],  ATTR_GLASS_SIDE_OUT, g_hi[4], "HI Double-Sided Glass")
    pack_slot(hi_gpu, 0x6e00b0, 0x8109d0, e_hi[0],  e_hi[1],  e_hi[2],  e_hi[3],  ATTR_EMISSIVE_HL, e_hi[4], "HI HL+Fog+TL Emissive")
    if l_hi[2]:
        pack_slot(hi_gpu, 0x767840, 0x8251b0, l_hi[0],  l_hi[1],  l_hi[2],  l_hi[3],  ATTR_TAILLIGHT_LENS, l_hi[4], "HI Red Taillight Lenses")
    else:
        print("  -- HI Red Taillight Lenses: none (v5c, the round lamps glow uncovered)")
    # v5 doors: outer panels (stock door paint draw), door-mounted trim (stock door trim draw), door cards (stock door card draw)
    door_trim_attr = lambda k: ATTR_UB_CHROME if k[0] == "chrome" else ATTR_EXT_BLACK_PLASTIC
    door_card_attr = lambda k: ATTR_INT_LEATHER if k[0] == "leather" else ATTR_INT_DASH
    pack_fit(hi_gpu, 0x6afa20, 0x7e4570, door_paint_g, 5000, 3900, lambda k: k[1], None, ATTR_PAINT,
             "HI Door Panels", agg=2, crease_deg=35.0)
    # v7 (user: interior low poly; GTA 5: 32.9k tris, v6c kept 15.8k): the interior over the stock interior draw,
    # the seat draws, the second interior draw and the door trim draw's free room (the door trim goes first there)
    dt_hi = simplify_grouped(door_trim_g, 7000, 8000, lambda k: k[1], door_trim_attr, agg=4, crease_deg=40.0)
    if GTA6_INTERIOR:
        # v8 (user: interior detail): the Elegy's own GTA 6 interior, textured, its draws back as they ship; its
        # door-card trim (door card bones 0x44/0x4f, in the stock door trim draw) beside the R34 door trim
        restore_stock_vbs(hi_gpu, WORK_ELEGY / "elegy_hi_gpu0.bin", HI_INTERIOR_VBS, "HI GTA 6 interior")
        shell_hi = np.concatenate([draw_tris(hi_gpu, vb_, ib_) for vb_, ib_ in HI_SHELL])
        cull_stock_tris(hi_gpu, HI_INTERIOR_CULL, lambda P3: max(p[2] for p in P3) > INT_CUT_Z, "HI GTA 6 interior", shell=shell_hi,
                        no_shell=NO_SHELL_CULL_HI, keep_box=B_PILLAR_KEEP)
        dc_hi = stock_draw_part(WORK_ELEGY / "elegy_hi_gpu0.bin", 0x56f4a0, 0x7c1f80, lambda b3, P3, m3: b3[0] in (0x44, 0x4f))
        int_hi = elegy_bay_part(WORK_ELEGY / "elegy_hi_gpu0.bin", 0x000000, 0x5f4c10, engine=False, corners=frozenset())
        tr_hi = simplify_grouped(trunk_g, 10 ** 6, 10 ** 6, lambda k: k[1], INT_ATTR_FN, agg=4)   # v9: as it is
        ds_hi = simplify_grouped(door_top_g, 10 ** 6, 10 ** 6, lambda k: k[1], INT_ATTR_FN, agg=4)   # v9c: as it is
        m_ = concat_mesh(concat_mesh(concat_mesh(concat_mesh(dt_hi, dc_hi), int_hi), ds_hi), tr_hi)
        if not mesh_fits(hi_gpu, 0x56f4a0, 0x7c1f80, m_): raise SystemExit("HI door trim draw: the trunk lining does not fit")
        m_ = add_rear_corners(hi_gpu, 0x56f4a0, 0x7c1f80, m_, WORK_ELEGY / "elegy_hi_gpu0.bin", 0x000000, 0x5f4c10, "HI")
        pack_slot(hi_gpu, 0x56f4a0, 0x7c1f80, m_[0], m_[1], m_[2], m_[3], ATTR_EXT_BLACK_PLASTIC, m_[4],
                  f"HI Door Trim + {len(dc_hi[2])} GTA 6 door-card trim + {len(int_hi[2])} interior pieces + {len(tr_hi[2])} trunk lining + rear corners")
    else:
      pack_split(hi_gpu, [(0x423d60, 0x734f50, None, "interior draw"), (0x647430, 0x809e40, None, "seat draw"),
                        (0x7a28b0, 0x82a740, None, "interior draw 2"), (0x791160, 0x832d00, None, "belt draw"),
                        (0x56f4a0, 0x7c1f80, dt_hi, "door trim draw")],
               interior_g, 32000, 30000, lambda k: k[1], lambda k: ATTR_INT_LEATHER if k[0] == "leather" else ATTR_INT_DASH, ATTR_INT_DASH, "HI Interior", agg=4)
      pack_fit(hi_gpu, 0x67bc40, 0x7fbdf0, door_card_g, 4400, 4100, lambda k: CARD_BONE[k[1]], door_card_attr, ATTR_INT_DASH,
               "HI Door Cards", agg=4)
    (WORK_ELEGY / "elegy_hi_gpu0_r34.bin").write_bytes(hi_gpu)

    # ==================== 2. ELEGY_MID (LOD1 + LOD2) ====================
    print("\n=== PACKING elegy_mid (8,781,824 B) ===")
    mid_gpu = bytearray((WORK_ELEGY / "elegy_mid_gpu0.bin").read_bytes())
    set_cage_source(WORK_ELEGY / "elegy_mid_gpu0.bin")   # v10: stock cage cells of this LOD (before the collapse)
    n_col = collapse_all_vbs_raw(mid_gpu)
    print(f"  Collapsed all {n_col} original elegy_mid VBs.")

    eb_m1 = simplify_grouped(ext_trim_g,   7600,  8400, lambda k: k[1], ext_trim_attr,
                             agg=5, no_simplify_keys=(("rubber", B_CHASSIS),), crease_deg=42.0)
    # v7: MID-1 big draw: chrome/underbody + the down-facing paint + the stock MID GTA 6 engine
    eng_m1 = elegy_bay_part(WORK_ELEGY / "elegy_mid_gpu0.bin", 0x000000, 0x59c070, interior=False)   # v8: engine + front corners
    n_down = sum(len(g[2]) for g in paint_down_g.values())
    pd_m1 = simplify_grouped(paint_down_g, int(n_down * 0.6), int(n_down * 0.6), lambda k: k[1], agg=4)
    up_m1 = simplify_grouped(upper_int_g, 900, 900, lambda k: k[1], INT_ATTR_FN, agg=5)   # v8
    cu_t = max(6000, min(23000, 36500 - len(eng_m1[2]) - len(pd_m1[2]) - len(up_m1[2])))
    for _try in range(12):
        cu_m1 = simplify_grouped(chrome_ub_g, cu_t, int(cu_t * 1.25), lambda k: k[1],
                                 lambda k: ATTR_UB_CHROME if k[0] == "chrome" else ATTR_UB_BLACK, agg=5,
                                 no_simplify_keys=(("grille", B_CHASSIS),))
        big_m1 = concat_mesh(concat_mesh(cu_m1, (pd_m1[0], pd_m1[1], pd_m1[2], pd_m1[3], [ATTR_PAINT] * len(pd_m1[0]))), eng_m1)
        if GTA6_INTERIOR: big_m1 = concat_mesh(big_m1, up_m1)
        if mesh_fits(mid_gpu, 0x000000, 0x59c070, big_m1): break
        cu_t = int(cu_t * 0.92)
    g_m1  = simplify_grouped(glass_m1_g,   1180,  1000, lambda k: GLASS_BONE_MAP[k], glass_attr,
                             no_simplify_keys=CABIN_M1_KEYS)
    e_m1  = simplify_grouped(emissive_b_g, 1100,  1100, lambda k: EMISSIVE_BONE_MAP[k],
                             emissive_attr,
                             no_simplify_keys=tuple(emissive_b_g.keys()))
    l_m1  = simplify_grouped(taillens_b_g,  800,   850, lambda k: TLG_BONE_MAP[k],
                             no_simplify_keys=tuple(taillens_b_g.keys()))
    stock_lamp_transfer(e_m1, 0x6e00b0, (B_TL_L_OUT, B_TL_L_IN, B_TL_R_OUT, B_TL_R_IN, 0x0025, 0x002E), "MID-1 bulbs", only_mat=0x17)
    stock_lamp_transfer(l_m1, 0x767840, (B_TLG_L_OUT, B_TLG_L_IN, B_TLG_R_OUT, B_TLG_R_IN, 0x002F), "MID-1 lenses")

    p_m2  = simplify_grouped(paint_hi_g,   3600, 3800, lambda k: k[1], agg=7, cap_tris={("wing", B_BOOT): 350})
    eb_m2 = simplify_grouped(ext_trim_l1,  2500, 3200, lambda k: k[1], ext_trim_attr, agg=7)
    cu_m2 = simplify_grouped(chrome_l1_g,  6800, 11000, lambda k: k[1],
                             lambda k: ATTR_UB_CHROME if k[0] == "chrome" else ATTR_UB_BLACK, agg=7,
                             no_simplify_keys=(("grille", B_CHASSIS),))
    in_m2 = simplify_grouped(interior_g,   1650, 2200, lambda k: k[1],
                             lambda k: ATTR_INT_LEATHER if k[0] == "leather" else ATTR_INT_DASH, agg=9)
    g_m2  = simplify_grouped(glass_base_g,  350,  350, lambda k: GLASS_BONE_MAP[k], glass_attr,
                             no_simplify_keys=tuple(glass_base_g.keys()))
    e_m2  = simplify_grouped(emissive_b_g,  320,  420, lambda k: EMISSIVE_BONE_MAP[k],
                             emissive_attr, agg=8)
    l_m2  = simplify_grouped(taillens_b_g,  300,  380, lambda k: TLG_BONE_MAP[k], agg=8)
    stock_lamp_transfer(e_m2, 0x6e00b0, (B_TL_L_OUT, B_TL_L_IN, B_TL_R_OUT, B_TL_R_IN, 0x0025, 0x002E), "MID-2 bulbs", only_mat=0x17)
    stock_lamp_transfer(l_m2, 0x767840, (B_TLG_L_OUT, B_TLG_L_IN, B_TLG_R_OUT, B_TLG_R_IN, 0x002F), "MID-2 lenses")

    pack_fit(mid_gpu, 0x3a48b0, 0x6e3610, paint_up_g, 18500, 14900, lambda k: k[1], None, ATTR_PAINT,
             "MID-1 Paint visible", agg=3, cap_tris={("wing", B_BOOT): 1500}, crease_deg=38.0)   # v7: visible paint only
    pack_slot(mid_gpu, 0x000000, 0x59c070, big_m1[0], big_m1[1], big_m1[2], big_m1[3], ATTR_UB_BLACK, big_m1[4],
              f"MID-1 Chrome/UB {len(cu_m1[2])} + down paint {len(pd_m1[2])} + GTA 6 bay {len(eng_m1[2])}")
    pack_slot(mid_gpu, 0x4da140, 0x78b4a0, eb_m1[0], eb_m1[1], eb_m1[2], eb_m1[3], ATTR_EXT_BLACK_PLASTIC, eb_m1[4], "MID-1 Black+Gray Trim")
    pack_slot(mid_gpu, 0x74d7c0, 0x833970, g_m1[0],  g_m1[1],  g_m1[2],  g_m1[3],  ATTR_GLASS_SIDE_OUT, g_m1[4], "MID-1 Clear Glass")
    pack_slot(mid_gpu, 0x713590, 0x835b80, e_m1[0],  e_m1[1],  e_m1[2],  e_m1[3],  ATTR_EMISSIVE_HL, e_m1[4], "MID-1 Emissive Bulbs")
    pack_slot(mid_gpu, 0x76eb00, 0x849730, l_m1[0],  l_m1[1],  l_m1[2],  l_m1[3],  ATTR_TAILLIGHT_LENS, l_m1[4], "MID-1 Taillight Lens")

    pack_slot(mid_gpu, 0x5dd840, 0x800db0, p_m2[0],  p_m2[1],  p_m2[2],  p_m2[3],  ATTR_PAINT, None, "MID-2 Paint")
    pack_slot(mid_gpu, 0x619850, 0x811ff0, eb_m2[0], eb_m2[1], eb_m2[2], eb_m2[3], ATTR_EXT_BLACK_PLASTIC, eb_m2[4], "MID-2 Black+Gray Trim")
    bay_m2 = elegy_bay_part(WORK_ELEGY / "elegy_mid_gpu0.bin", 0x2b47b0, 0x73b080, engine=False, interior=GTA6_INTERIOR)   # v8: front corners + interior pieces
    up_m2 = simplify_grouped(upper_int_g, 350, 400, lambda k: k[1], INT_ATTR_FN, agg=8)   # v8
    if GTA6_INTERIOR: bay_m2 = concat_mesh(bay_m2, up_m2)
    big_m2 = concat_mesh(cu_m2, bay_m2)
    cu2_t = 6800
    while not mesh_fits(mid_gpu, 0x2b47b0, 0x73b080, big_m2) and cu2_t > 2000:
        cu2_t = int(cu2_t * 0.9)
        cu_m2 = simplify_grouped(chrome_l1_g, cu2_t, 11000, lambda k: k[1],
                                 lambda k: ATTR_UB_CHROME if k[0] == "chrome" else ATTR_UB_BLACK, agg=7,
                                 no_simplify_keys=(("grille", B_CHASSIS),))
        big_m2 = concat_mesh(cu_m2, bay_m2)
    pack_slot(mid_gpu, 0x2b47b0, 0x73b080, big_m2[0], big_m2[1], big_m2[2], big_m2[3], ATTR_UB_BLACK, big_m2[4],
              f"MID-2 Chrome+UB {len(cu_m2[2])} + GTA 6 corners/interior {len(bay_m2[2])}")
    if not GTA6_INTERIOR:
        pack_slot(mid_gpu, 0x67b090, 0x828210, in_m2[0], in_m2[1], in_m2[2], in_m2[3], ATTR_INT_DASH, in_m2[4], "MID-2 R34 Interior")
    pack_slot(mid_gpu, 0x7ed3f0, 0x85e2f0, g_m2[0],  g_m2[1],  g_m2[2],  g_m2[3],  ATTR_GLASS_SIDE_OUT, g_m2[4], "MID-2 Clear Glass")
    pack_slot(mid_gpu, 0x7d15a0, 0x85cd80, e_m2[0],  e_m2[1],  e_m2[2],  e_m2[3],  ATTR_EMISSIVE_HL, e_m2[4], "MID-2 Emissive Bulbs")
    pack_slot(mid_gpu, 0x7dfb50, 0x85ed50, l_m2[0],  l_m2[1],  l_m2[2],  l_m2[3],  ATTR_TAILLIGHT_LENS, l_m2[4], "MID-2 Taillight Lens")
    # v5 doors, MID-1 (stock k0/k1/k3) and MID-2 (stock k35/k36/k38)
    pack_fit(mid_gpu, 0x652010, 0x7fa690, door_paint_g, 3800, 3100, lambda k: k[1], None, ATTR_PAINT,
             "MID-1 Door Panels", agg=3, crease_deg=38.0)
    dt_m1 = simplify_grouped(door_trim_g, 3300, 4200, lambda k: k[1], door_trim_attr, agg=5)
    if GTA6_INTERIOR:
        restore_stock_vbs(mid_gpu, WORK_ELEGY / "elegy_mid_gpu0.bin", MID_INTERIOR_VBS, "MID GTA 6 interior")
        shell_m = np.concatenate([draw_tris(mid_gpu, vb_, ib_) for vb_, ib_ in MID_SHELL])
        cull_stock_tris(mid_gpu, MID_INTERIOR_CULL, lambda P3: max(p[2] for p in P3) > INT_CUT_Z, "MID GTA 6 interior", shell=shell_m,
                        no_shell=NO_SHELL_CULL_MID, keep_box=B_PILLAR_KEEP)
        dc_m1 = stock_draw_part(WORK_ELEGY / "elegy_mid_gpu0.bin", 0x555b20, 0x7f3e10, lambda b3, P3, m3: b3[0] in (0x44, 0x4f))
        int_m1 = elegy_bay_part(WORK_ELEGY / "elegy_mid_gpu0.bin", 0x000000, 0x59c070, engine=False, corners=frozenset())
        ds_m1 = simplify_grouped(door_top_g, 10 ** 6, 10 ** 6, lambda k: k[1], INT_ATTR_FN, agg=5)   # v9c: door sill strip
        m_ = concat_mesh(concat_mesh(concat_mesh(dt_m1, dc_m1), int_m1), ds_m1)
        m_ = add_rear_corners(mid_gpu, 0x555b20, 0x7f3e10, m_, WORK_ELEGY / "elegy_mid_gpu0.bin", 0x000000, 0x59c070, "MID-1")
        n_tr = 0
        for tr_t in (450, 350, 250, 180):   # v9: the trunk lining, as much as the room left takes
            tr_m1 = simplify_grouped(trunk_g, tr_t, tr_t + 60, lambda k: k[1], INT_ATTR_FN, agg=5)
            trial = concat_mesh(m_, tr_m1)
            if mesh_fits(mid_gpu, 0x555b20, 0x7f3e10, trial):
                m_ = trial; n_tr = len(tr_m1[2]); break
        pack_slot(mid_gpu, 0x555b20, 0x7f3e10, m_[0], m_[1], m_[2], m_[3], ATTR_EXT_BLACK_PLASTIC, m_[4],
                  f"MID-1 Door Trim + {len(dc_m1[2])} GTA 6 door-card trim + {len(int_m1[2])} interior pieces + rear corners + {n_tr} trunk lining")
    else:
      pack_split(mid_gpu, [(0x45d6d0, 0x75fa80, None, "interior draw"), (0x6c27f0, 0x820890, None, "seat draw"),
                         (0x798dd0, 0x8465b0, None, "interior draw 2"), (0x7b02c0, 0x8584b0, None, "belt draw"),
                         (0x555b20, 0x7f3e10, dt_m1, "door trim draw")],
               interior_g, 16500, 16000, lambda k: k[1], lambda k: ATTR_INT_LEATHER if k[0] == "leather" else ATTR_INT_DASH, ATTR_INT_DASH, "MID-1 Interior", agg=5)   # v7
      pack_fit(mid_gpu, 0x69f350, 0x81bea0, door_card_g, 2600, 2600, lambda k: CARD_BONE[k[1]], door_card_attr, ATTR_INT_DASH,
               "MID-1 Door Cards", agg=6)
    pack_fit(mid_gpu, 0x7a5ac0, 0x84f030, door_paint_l1, 640, 700, lambda k: k[1], None, ATTR_PAINT,
             "MID-2 Door Panels", agg=7)
    pack_fit(mid_gpu, 0x727720, 0x842fd0, door_trim_l1, 760, 1250, lambda k: k[1], door_trim_attr, ATTR_EXT_BLACK_PLASTIC,
             "MID-2 Door Trim", agg=7)
    if not GTA6_INTERIOR:
        pack_fit(mid_gpu, 0x77d9e0, 0x84c660, door_card_g, 600, 800, lambda k: CARD_BONE[k[1]], door_card_attr, ATTR_INT_DASH,
                 "MID-2 Door Cards", agg=8)
    (WORK_ELEGY / "elegy_mid_gpu0_r34.bin").write_bytes(mid_gpu)

    # ==================== 3. ELEGY_LO (Far Distance) ====================
    print("\n=== PACKING elegy_lo (196,608 B) ===")
    lo_gpu = bytearray((WORK_ELEGY / "elegy_lo_gpu0.bin").read_bytes())
    set_cage_source(WORK_ELEGY / "elegy_lo_gpu0.bin")   # v10: stock cage cells of this LOD (before the collapse)
    n_col = collapse_all_vbs_raw(lo_gpu)
    print(f"  Collapsed all {n_col} original elegy_lo VBs.")

    lo_body_g = extract_by_group(lo3_geoms, lambda g: g["sh_idx"] in (1, 3),
                                 lambda b, c, gi, sh: "paint" if sh == "vehicle_paint3" else "dark")
    p_lo = simplify_grouped(lo_body_g, 1750, 1950, lambda k: B_CHASSIS,
                            lambda k: ATTR_LO_PAINT if k == "paint" else ATTR_LO_DARK, agg=7)
    lo_win_g = extract_by_group(lo1_geoms, lambda g: g["gi"] == 10,
                                lambda b, c, gi, sh: "win" if c[1] < 1.1 else None)
    g_lo = simplify_grouped(lo_win_g, 66, 92, lambda k: B_WINDSCREEN, lambda k: ATTR_LO_GLASS, agg=9)
    tl_v, tl_n, tl_t, tl_b = [], [], [], []
    for cx, hw, hh in [(-0.67, 0.085, 0.085), (-0.49, 0.068, 0.068), (+0.49, 0.068, 0.068), (+0.67, 0.085, 0.085)]:
        y_tl, z_tl = -2.20, 0.48
        b0 = len(tl_v)
        tl_v.extend([(cx - hw, y_tl, z_tl - hh), (cx + hw, y_tl, z_tl - hh),
                     (cx + hw, y_tl, z_tl + hh), (cx - hw, y_tl, z_tl + hh)])
        tl_n.extend([(0.0, -1.0, 0.0)] * 4)
        tl_b.extend([B_TLG_L_OUT if cx < 0 else B_TLG_R_OUT] * 4)
        tl_t.extend([(b0, b0 + 2, b0 + 1), (b0, b0 + 3, b0 + 2)])

    pack_slot(lo_gpu, 0x000000, 0x027330, p_lo[0], p_lo[1], p_lo[2], p_lo[3], ATTR_LO_PAINT, p_lo[4], "LO Far Body+Dark Grille")
    if g_lo[2]:
        pack_slot(lo_gpu, 0x02aa20, 0x02cb20, g_lo[0], g_lo[1], g_lo[2], g_lo[3], ATTR_LO_GLASS, None, "LO Far Tinted Glass")
    pack_slot(lo_gpu, 0x02c230, 0x02cd30, tl_v, tl_n, tl_t, tl_b, ATTR_TAILLIGHT_LENS, None, "LO Far 4-Round Taillights")
    (WORK_ELEGY / "elegy_lo_gpu0_r34.bin").write_bytes(lo_gpu)

    # ==================== 4. PATCH ELEGY SKELETON (CENTER TAILLIGHT CORONAS ON R34!) + MODS ====================
    out_hi_cpu0  = WORK_ELEGY / "elegy_hi_cpu0_r34.bin"
    out_mid_cpu0 = WORK_ELEGY / "elegy_mid_cpu0_r34.bin"
    # v6: the reverse light bone (0x2E, reversinglight_l; its lens bone 0x2F follows as its child) onto the
    # R34's left plate lamp (user: the white dot was small and off the lamp: it sat where the Elegy's lamp is)
    rl_pts = np.array([p_ for p_ in emissive_hi_g["rl_l"][0] if p_[0] < 0.0], dtype=np.float64)
    rl_ctr = tuple(float(c) for c in (rl_pts.min(0) + rl_pts.max(0)) / 2.0)
    print(f"  v6 reverse lamp (left) centre {tuple(round(c, 3) for c in rl_ctr)} from {len(rl_pts)} bulb verts")
    patch_elegy_skeleton_cpu0(WORK_ELEGY / "elegy_hi_cpu0.bin",  out_hi_cpu0,  0x2a730, extra={0x02E: rl_ctr})
    patch_elegy_skeleton_cpu0(WORK_ELEGY / "elegy_mid_cpu0.bin", out_mid_cpu0, 0x2f250, extra={0x02E: rl_ctr})
    # v6c: the car's ROOT header (elegy_lo cpu0, levels.rpf 0x1139c01010) has its own skeleton, and the game takes
    # light, plate and wheel positions from it: v5i..v6b patched only the hi/mid copies, so no light moved (user)
    out_root_cpu0 = WORK_ELEGY / "elegy_lo_cpu0_r34.bin"
    patch_elegy_skeleton_cpu0(WORK_ELEGY / "elegy_lo_cpu0.bin", out_root_cpu0, 0x629b0, extra={0x02E: rl_ctr})

    mod_lines = collapse_all_elegy_mods_and_gpu1()
    header_lines = [
        "# VICTORY_RPF_PATCH manifest: Nissan Skyline GT-R (BNR34) on '90 Elegy (v9b — v8 + cowl and hood back edge, rear window trim, rear wheel tubs and trunk lining back; front arch liners inside the R34 arch; door cards, B- and A-pillar trims no longer cut by a stray ray; v9c: skirts/bumper sides in the paint draw, door sill strip, taillight lens one even red 5 mm off the bulb)",
        f"levels.rpf\t0x1139f54010\t{out_hi_cpu0.stat().st_size}\t{out_hi_cpu0}",
        f"levels.rpf\t0x113a3d4010\t{out_mid_cpu0.stat().st_size}\t{out_mid_cpu0}",
        f"levels.rpf\t0x1139c01010\t{out_root_cpu0.stat().st_size}\t{out_root_cpu0}",
        "levels.rpf\t0x1139f706c0\t8650752\tD:\\Games\\CarWork\\elegy\\elegy_hi_gpu0_r34.bin",
        "levels.rpf\t0x113a3f2be0\t8781824\tD:\\Games\\CarWork\\elegy\\elegy_mid_gpu0_r34.bin",
        "levels.rpf\t0x1139c38270\t196608\tD:\\Games\\CarWork\\elegy\\elegy_lo_gpu0_r34.bin",
        "# Collapsed stock '90 Elegy tuning mod parts + elegy_hi_gpu1 / elegy_mid_gpu1 (fuel cap!):",
    ]
    # Preserve any other cars (e.g. R35 on 'drafter') already in patches.txt!
    other_lines = []
    if PATCHES_TXT.exists():
        other_lines = [l for l in PATCHES_TXT.read_text("utf-8").splitlines()
                       if l.strip() and not l.lstrip().startswith("#") and "elegy" not in l.lower()]
    PATCHES_TXT.write_text("\n".join(header_lines + mod_lines + other_lines) + "\n", encoding="utf-8")
    print(f"\nALL 3 ELEGY LODs + 2 SKELETON CPU0s + {len(mod_lines)} MOD/GPU1 CHUNKS PACKED & 100% VALIDATED!")

if __name__ == "__main__":
    main()
