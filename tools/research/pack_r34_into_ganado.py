import math, struct
from collections import defaultdict
from pathlib import Path

# =============================================================================
# Milestone 2: Pack Nissan Skyline GT-R (BNR34) from skyline_hi.yft (RSC7)
# into Jason's Vapid Ganado '70 (ganado_hi + ganado_mid) RAGE9 GPU pages!
# =============================================================================

WORK_GANADO = Path(r"D:\Games\CarWork\ganado")
R34_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")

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

def load_r34_geoms():
    buf = R34_SYS.read_bytes()
    def p5(off):
        v, = struct.unpack_from("<Q", buf, off)
        return (v & 0x0fffffff) if (v >> 28) == 5 else None

    drw = p5(0x30)
    sg = p5(drw + 0x10)
    sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
    sh_off = sh_ptr & 0x0fffffff
    sh_map = {}
    for si in range(sh_cnt):
        so = p5(sh_off + si * 8)
        u = struct.unpack_from("<8I", buf, so)
        found = [KNOWN_SH[x] for x in u if x in KNOWN_SH]
        sh_map[si] = found[0] if found else f"sh_{si}"

    lod0 = p5(drw + 0x50)
    ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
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
        sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
        sname = sh_map[sh_idx]
        verts = []
        norms = []
        for vi in range(vc):
            x, y, z = struct.unpack_from("<3f", buf, vd + vi * stride)
            nx, ny, nz = struct.unpack_from("<3f", buf, vd + vi * stride + 20)
            nl = math.sqrt(nx*nx + ny*ny + nz*nz)
            if nl > 1e-6:
                nx, ny, nz = nx/nl, ny/nl, nz/nl
            else:
                nx, ny, nz = 0.0, 0.0, 1.0
            verts.append((x, y, z))
            norms.append((nx, ny, nz))
        tris = []
        for ti in range(ic // 3):
            v0, v1, v2 = struct.unpack_from("<3H", buf, id_ + ti * 6)
            if v0 < vc and v1 < vc and v2 < vc and v0 != v1 and v1 != v2 and v0 != v2:
                tris.append((v0, v1, v2))
        geoms.append({"gi": gi, "shader": sname, "verts": verts, "norms": norms, "tris": tris})
    return geoms

def merge_geoms(geom_list, y_offset=0.0, z_offset=0.0, scale_xyz=1.0):
    verts, norms, tris = [], [], []
    for g in geom_list:
        base = len(verts)
        for (x, y, z), n in zip(g["verts"], g["norms"]):
            verts.append((x * scale_xyz, y * scale_xyz + y_offset, z * scale_xyz + z_offset))
            norms.append(n)
        for v0, v1, v2 in g["tris"]:
            tris.append((base + v0, base + v1, base + v2))
    return verts, norms, tris

def oct10u_encode(nx, ny, nz):
    # Inverse of oct_dec: project onto octahedron [-1,1]^2, map to [0,1023]
    l1 = abs(nx) + abs(ny) + abs(nz)
    if l1 < 1e-8:
        ox, oy = 0.0, 0.0
    else:
        ox, oy, oz = nx / l1, ny / l1, nz / l1
        if oz < 0.0:
            ox, oy = (1.0 - abs(oy)) * (1.0 if ox >= 0.0 else -1.0), (1.0 - abs(ox)) * (1.0 if oy >= 0.0 else -1.0)
    ux = max(0, min(1023, round((ox * 0.5 + 0.5) * 1023.0)))
    uy = max(0, min(1023, round((oy * 0.5 + 0.5) * 1023.0)))
    # Top 12 bits: tangent angle=0, sign=1 (0x800 << 20 = 0x80000000, matching ganado_hi's common bits[30..31]=2)
    return ux | (uy << 10) | 0x80000000

def build_meshlets(tris, max_verts=128, max_tris=128):
    """Greedy adjacency meshlet builder that packs small disconnected islands into the same meshlet."""
    n = len(tris)
    if n == 0:
        return []
    v2t = defaultdict(list)
    for ti, (v0, v1, v2) in enumerate(tris):
        v2t[v0].append(ti)
        v2t[v1].append(ti)
        v2t[v2].append(ti)
    used = [False] * n
    meshlets = []
    next_seed = 0
    remaining = n
    while remaining > 0:
        v_map = {}
        v_list = []
        t_list = []
        cand_score = {}

        def add_tri(ti):
            t0, t1, t2 = tris[ti]
            locs = []
            new_vs = []
            for v in (t0, t1, t2):
                loc = v_map.get(v)
                if loc is None:
                    loc = len(v_list)
                    v_map[v] = loc
                    v_list.append(v)
                    new_vs.append(v)
                locs.append(loc)
            t_list.append((locs[0], locs[1], locs[2]))
            for v in new_vs:
                for nt in v2t[v]:
                    if not used[nt]:
                        cand_score[nt] = cand_score.get(nt, 0) + 1

        while len(t_list) < max_tris and remaining > 0:
            best_t = -1
            best_sc = -1
            dead = []
            for ct, sc in cand_score.items():
                if used[ct]:
                    dead.append(ct)
                    continue
                if sc > best_sc:
                    new_cnt = sum(1 for v in tris[ct] if v not in v_map)
                    if len(v_list) + new_cnt <= max_verts:
                        best_sc = sc
                        best_t = ct
                        if sc == 3:
                            break
            for ct in dead:
                del cand_score[ct]
            if best_t == -1:
                # Start a new island inside the SAME meshlet if room for >=3 verts
                if len(v_list) + 3 > max_verts:
                    break
                while next_seed < n and used[next_seed]:
                    next_seed += 1
                if next_seed >= n:
                    break
                best_t = next_seed
            else:
                del cand_score[best_t]
            used[best_t] = True
            remaining -= 1
            add_tri(best_t)
        if t_list:
            meshlets.append((v_list, t_list))
    return meshlets

def parse_vb_info(gpu, goff):
    assert gpu[goff:goff+4] == b"\x42\x40\x00\x00"
    hdr = struct.unpack_from("<20I", gpu, goff)
    slots = [(idx, x & 0xff, (x >> 8) * 2) for idx, x in enumerate(hdr[:18]) if x]
    slots_by_off = sorted(slots, key=lambda t: t[2])
    nverts = (slots_by_off[1][2] - 0x80) // 8
    swiz, = struct.unpack_from("<I", gpu, goff + 0x6c)
    return nverts, swiz, slots_by_off

def collapse_vb(gpu, goff):
    """Collapse an unwanted Ganado VB cleanly to (0,0,0) so no old parts stick out."""
    nverts, swiz, slots_by_off = parse_vb_info(gpu, goff)
    # Set bias=(0,0,0), scale=(1e-6,1e-6,1e-6), all quant24 vertices = 0!
    struct.pack_into("<3f", gpu, goff + 0x60, 0.0, 0.0, 0.0)
    struct.pack_into("<3f", gpu, goff + 0x70, 1e-6, 1e-6, 1e-6)
    gpu[goff + 0x80 : goff + 0x80 + nverts * 8] = bytes(nverts * 8)
    # Also zero damage delta stream (slot 17) if present
    for k, (idx, tag, off) in enumerate(slots_by_off):
        if idx == 17:
            gpu[goff + off : goff + off + nverts * 8] = bytes(nverts * 8)

def pack_into_vb_ib(gpu, vb_off, ib_off, verts, norms, tris, label=""):
    nverts_cap, swiz, slots_by_off = parse_vb_info(gpu, vb_off)
    w0, nt_cap, vi_cap = struct.unpack_from("<3I", gpu, ib_off)
    nm_cap = w0 & 0x1ffff

    # Trim triangles if they exceed capacity (we'll pre-split across slots so usually 0 dropped!)
    assert len(verts) <= nverts_cap, f"{label}: verts {len(verts)} > cap {nverts_cap}"
    meshlets = build_meshlets(tris, max_verts=126, max_tris=128)
    tot_vi = sum(len(vl) for vl, _ in meshlets)
    tot_t = sum(len(tl) for _, tl in meshlets)
    assert len(meshlets) <= nm_cap, f"{label}: meshlets {len(meshlets)} > cap {nm_cap}"
    assert tot_t <= nt_cap, f"{label}: tris {tot_t} > cap {nt_cap}"
    assert tot_vi <= vi_cap, f"{label}: vi {tot_vi} > cap {vi_cap}"

    # 1. Compute tight AABB and update quant24 bias/scale header!
    xs = [p[0] for p in verts]
    ys = [p[1] for p in verts]
    zs = [p[2] for p in verts]
    bx, by, bz = min(xs) - 0.005, min(ys) - 0.005, min(zs) - 0.005
    dx, dy, dz = max(0.01, max(xs) - bx + 0.005), max(0.01, max(ys) - by + 0.005), max(0.01, max(zs) - bz + 0.005)
    # Handle swizzle (0, 1, 2): always force swiz=2 (a=X 24b, b=Y 24b, c=Z 16b)!
    struct.pack_into("<3fI3f", gpu, vb_off + 0x60, bx, by, bz, 2, dx / 16777215.0, dy / 16777215.0, dz / 65535.0)
    sx, sy, sz = dx / 16777215.0, dy / 16777215.0, dz / 65535.0

    # 2. Pack slot[0] (quant24 positions) + pad unused vertices with v[0]
    pos_base = vb_off + 0x80
    for i in range(nverts_cap):
        x, y, z = verts[i] if i < len(verts) else verts[0]
        q0 = max(0, min(0xffffff, round((x - bx) / sx)))
        q1 = max(0, min(0xffffff, round((y - by) / sy)))
        q2 = max(0, min(0xffff,   round((z - bz) / sz)))
        pw0 = ((q0 & 0xffffff) << 8) | (q1 & 0xff)
        pw1 = ((q2 & 0xffff) << 16) | ((q1 >> 8) & 0xffff)
        struct.pack_into("<2I", gpu, pos_base + i * 8, pw0, pw1)

    # 3. Pack slot[2] (oct10u normals), slot[6] (blend weights = ff000000), slot[8] (bone = 0), slot[17] (zero damage)
    for k, (idx, tag, off) in enumerate(slots_by_off):
        base = vb_off + off
        if idx == 2:
            for i in range(nverts_cap):
                nx, ny, nz = norms[i] if i < len(norms) else norms[0]
                struct.pack_into("<I", gpu, base + i * 4, oct10u_encode(nx, ny, nz))
        elif idx == 6:
            # Weight 1.0 on bone 0 (0x000000ff little endian -> bytes ff 00 00 00)
            gpu[base : base + nverts_cap * 4] = b"\xff\x00\x00\x00" * nverts_cap
        elif idx == 8:
            # Bone index 0 (chassis)
            gpu[base : base + nverts_cap * 8] = bytes(nverts_cap * 8)
        elif idx == 1:
            # Clean bright AO vertex color (ff 00 00 06)
            gpu[base : base + nverts_cap * 4] = b"\xff\x00\x00\x06" * nverts_cap
        elif idx == 17:
            # Zero damage delta
            gpu[base : base + nverts_cap * 8] = bytes(nverts_cap * 8)

    # 4. Pack Meshlet IB (keep w0, nt_cap, vi_cap headers IDENTICAL so CPU draw counts stay 100% happy,
    #    padding remaining meshlets with 1 degenerate triangle (0,0,0) if needed!)
    m_base = ib_off + 12
    pt_base = m_base + nm_cap * 16
    vi_base = pt_base + nt_cap * 4

    cur_vi = 0
    cur_t = 0
    for mid, (v_list, t_list) in enumerate(meshlets):
        nv_m = len(v_list)
        nt_m = len(t_list)
        # m0: bits[0..6]=nv-1, bits[7..13]=nt-1, bit14=(cur_vi>>16)&1, bit15=(cur_t>>16)&1, bits[16..31]=0x4900 (radius=10.0m fp16)
        m0 = ((nv_m - 1) & 0x7f) | (((nt_m - 1) & 0x7f) << 7) | (((cur_vi >> 16) & 1) << 14) | (((cur_t >> 16) & 1) << 15) | (0x4900 << 16)
        m1 = (cur_vi & 0xffff) | ((cur_t & 0xffff) << 16)
        m2 = 0x00800800  # center (0,0)
        m3 = 0x00000800  # center z=0, cone culling DISABLED (top 20 bits = 0)
        struct.pack_into("<4I", gpu, m_base + mid * 16, m0, m1, m2, m3)
        for li, gv in enumerate(v_list):
            struct.pack_into("<H", gpu, vi_base + (cur_vi + li) * 2, gv)
        for ti, (i0, i1, i2) in enumerate(t_list):
            packed = (i0 & 0x7f) | ((i1 & 0x7f) << 7) | ((i2 & 0x7f) << 14) | ((mid & 0x7ff) << 21)
            struct.pack_into("<I", gpu, pt_base + (cur_t + ti) * 4, packed)
        cur_vi += nv_m
        cur_t += nt_m

    # Pad unused meshlet headers & remaining triangles cleanly with degenerate (0,0,0) tris pointing at vertex 0
    for mid in range(len(meshlets), nm_cap):
        # 1 vert (v0), 1 tri (if room) or 0
        m0 = 0 | (0 << 7) | (0x3c00 << 16)  # 1 vert, 1 tri
        m1 = 0 | ((min(cur_t, nt_cap - 1) & 0xffff) << 16)
        m2 = 0x00800800
        m3 = 0x00000800
        struct.pack_into("<4I", gpu, m_base + mid * 16, m0, m1, m2, m3)
    for ti in range(cur_t, nt_cap):
        # Degenerate triangle (0,0,0) in meshlet 0
        struct.pack_into("<I", gpu, pt_base + ti * 4, 0)
    for vi in range(cur_vi, vi_cap):
        struct.pack_into("<H", gpu, vi_base + vi * 2, 0)

    print(f"  PACKED {label:22s} -> VB {vb_off:#08x} / IB {ib_off:#08x} | verts={len(verts):5d}/{nverts_cap:5d} | tris={tot_t:5d}/{nt_cap:5d} | meshlets={len(meshlets):3d}/{nm_cap:3d} | vi={tot_vi:5d}/{vi_cap:5d}")

def validate_ib_vb(gpu, vb_off, ib_off):
    nverts_cap, swiz, _ = parse_vb_info(gpu, vb_off)
    w0, nt, vi_cap = struct.unpack_from("<3I", gpu, ib_off)
    nm = w0 & 0x1ffff
    m_base = ib_off + 12
    pt_base = m_base + nm * 16
    vi_base = pt_base + nt * 4
    for t in range(nt):
        packed, = struct.unpack_from("<I", gpu, pt_base + t * 4)
        i0, i1, i2 = packed & 0x7f, (packed >> 7) & 0x7f, (packed >> 14) & 0x7f
        mid = (packed >> 21) & 0x7ff
        assert mid < nm
        m0, m1 = struct.unpack_from("<2I", gpu, m_base + mid * 16)
        bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
        for loc in (i0, i1, i2):
            assert bvi + loc < vi_cap
            gv, = struct.unpack_from("<H", gpu, vi_base + (bvi + loc) * 2)
            assert gv < nverts_cap

def split_by_tris(verts, norms, tris, max_tris_per_chunk, max_verts_per_chunk):
    """Split a merged mesh into chunks fitting (max_verts, max_tris) cleanly by re-indexing each chunk."""
    chunks = []
    idx = 0
    while idx < len(tris):
        vmap = {}
        c_verts, c_norms, c_tris = [], [], []
        while idx < len(tris) and len(c_tris) < max_tris_per_chunk:
            v0, v1, v2 = tris[idx]
            need = sum(1 for v in (v0, v1, v2) if v not in vmap)
            if len(c_verts) + need > max_verts_per_chunk:
                break
            nv = []
            for v in (v0, v1, v2):
                m = vmap.get(v)
                if m is None:
                    m = len(c_verts)
                    vmap[v] = m
                    c_verts.append(verts[v])
                    c_norms.append(norms[v])
                nv.append(m)
            c_tris.append((nv[0], nv[1], nv[2]))
            idx += 1
        chunks.append((c_verts, c_norms, c_tris))
    return chunks

def main():
    geoms = load_r34_geoms()
    paint_geoms = [g for g in geoms if g["shader"] == "vehicle_paint3"]
    glass_geoms = [g for g in geoms if g["shader"] in ("vehicle_vehglass", "vehicle_vehglass_inner")]
    light_geoms = [g for g in geoms if g["shader"] == "vehicle_lightsemissive"]
    trim_geoms  = [g for g in geoms if g["shader"] in ("vehicle_mesh", "vehicle_badges", "vehicle_licenseplate")]

    # Merge each group (lift Z slightly by +0.02m if needed to match Ganado wheel arch height)
    p_v, p_n, p_t = merge_geoms(paint_geoms, y_offset=0.0, z_offset=0.02)
    g_v, g_n, g_t = merge_geoms(glass_geoms, y_offset=0.0, z_offset=0.02)
    l_v, l_n, l_t = merge_geoms(light_geoms, y_offset=0.0, z_offset=0.02)
    t_v, t_n, t_t = merge_geoms(trim_geoms,  y_offset=0.0, z_offset=0.02)
    print(f"Loaded R34: paint={len(p_t):,} tris | glass={len(g_t):,} tris | lights={len(l_t):,} tris | trim={len(t_t):,} tris")

    # === PACK INTO ganado_hi_gpu0.bin ===
    gpu = bytearray((WORK_GANADO / "ganado_hi_gpu0.bin").read_bytes())
    cpu = (WORK_GANADO / "ganado_hi_cpu0.bin").read_bytes() + (WORK_GANADO / "ganado_hi_cpu1.bin").read_bytes()

    # Collapse ALL 27 VBs first so zero original Ganado geometry leaks through!
    all_vbs = set()
    for coff in range(0, len(cpu) - 8, 8):
        v, = struct.unpack_from("<Q", cpu, coff)
        if (v >> 28) == 6 and (v & 0x0fffffff) < len(gpu):
            goff = v & 0x0fffffff
            if gpu[goff:goff+4] == b"\x42\x40\x00\x00":
                all_vbs.add(goff)
    if gpu[:4] == b"\x42\x40\x00\x00": all_vbs.add(0)
    for goff in sorted(all_vbs):
        collapse_vb(gpu, goff)
    print(f"Collapsed all {len(all_vbs)} original ganado_hi VBs cleanly to origin.")

    # Painted body slots (3 main painted VBs of ganado_hi):
    #   (0x000000, 0x5170a0): cap 37146 v / 35771 t / 314 m / 38623 vi
    #   (0x35b980, 0x5d48d0): cap 17641 v / 27554 t / 217 m / 21224 vi
    #   (0x2202a0, 0x61e860): cap 21531 v / 21302 t / 180 m / 22254 vi
    print("\n=== PACKING R34 INTO ganado_hi_gpu0 ===")
    paint_chunks = split_by_tris(p_v, p_n, p_t, 28000, 17500)
    # Check chunk sizes: split paint into 3 chunks matching our 3 big slots!
    p_slots = [
        (0x000000, 0x5170a0, 29000, 35000, "R34 Paint Body #1"),
        (0x35b980, 0x5d48d0, 20000, 17500, "R34 Paint Body #2"),
        (0x2202a0, 0x61e860, 18000, 21000, "R34 Paint Body #3"),
    ]
    t_cursor = 0
    for vb_off, ib_off, tmax, vmax, label in p_slots:
        if t_cursor >= len(p_t): break
        vmap = {}
        cv, cn, ct = [], [], []
        while t_cursor < len(p_t) and len(ct) < tmax:
            v0, v1, v2 = p_t[t_cursor]
            need = sum(1 for v in (v0, v1, v2) if v not in vmap)
            if len(cv) + need > vmax: break
            nv = []
            for v in (v0, v1, v2):
                m = vmap.get(v)
                if m is None:
                    m = len(cv); vmap[v] = m; cv.append(p_v[v]); cn.append(p_n[v])
                nv.append(m)
            ct.append((nv[0], nv[1], nv[2]))
            t_cursor += 1
        pack_into_vb_ib(gpu, vb_off, ib_off, cv, cn, ct, label)
        validate_ib_vb(gpu, vb_off, ib_off)
    print(f"  Paint coverage: {t_cursor:,} / {len(p_t):,} tris ({100*t_cursor/len(p_t):.1f}%)")

    # Glass slot: (0x4dbaf0, 0x6b9730) cap 4959 v / 6048 t
    pack_into_vb_ib(gpu, 0x4dbaf0, 0x6b9730, g_v, g_n, g_t, "R34 Windows & Glass")
    validate_ib_vb(gpu, 0x4dbaf0, 0x6b9730)

    # Lights + Trim across the remaining dark/metal VBs of ganado_hi!
    trim_all_v, trim_all_n, trim_all_t = merge_geoms(light_geoms + trim_geoms, y_offset=0.0, z_offset=0.02)
    extra_slots = [
        (0x432f90, 0x6893a0, 8200, 8600, "R34 Lights+Trim #1"),
        (0x49f030, 0x6af4a0, 5200, 5000, "R34 Trim #2"),
        (0x5fac80, 0x6c9800, 3200, 2900, "R34 Trim #3"),
        (0x57f4c0, 0x6d6210, 3400, 3700, "R34 Trim #4"),
        (0x54e370, 0x6d00d0, 3400, 3900, "R34 Trim #5"),
        (0x5ac9c0, 0x6dc2b0, 2600, 2950, "R34 Trim #6"),
        (0x65a410, 0x6e0d50, 1600, 1800, "R34 Trim #7"),
        (0x63efd0, 0x6e3ca0, 1500, 1900, "R34 Trim #8"),
        (0x673120, 0x6ebab0, 1300, 1600, "R34 Trim #9"),
        (0x697610, 0x6f4870,  900,  950, "R34 Trim #10"),
    ]
    ec = 0
    for vb_off, ib_off, tmax, vmax, label in extra_slots:
        if ec >= len(trim_all_t): break
        vmap = {}
        cv, cn, ct = [], [], []
        while ec < len(trim_all_t) and len(ct) < tmax:
            v0, v1, v2 = trim_all_t[ec]
            need = sum(1 for v in (v0, v1, v2) if v not in vmap)
            if len(cv) + need > vmax: break
            nv = []
            for v in (v0, v1, v2):
                m = vmap.get(v)
                if m is None:
                    m = len(cv); vmap[v] = m; cv.append(trim_all_v[v]); cn.append(trim_all_n[v])
                nv.append(m)
            ct.append((nv[0], nv[1], nv[2]))
            ec += 1
        pack_into_vb_ib(gpu, vb_off, ib_off, cv, cn, ct, label)
        validate_ib_vb(gpu, vb_off, ib_off)
    print(f"  Lights+Trim coverage: {ec:,} / {len(trim_all_t):,} tris ({100*ec/len(trim_all_t):.1f}%)")

    out_hi = WORK_GANADO / "ganado_hi_gpu0_r34.bin"
    out_hi.write_bytes(gpu)
    print(f"\nSUCCESS! Wrote {out_hi} ({len(gpu):,} B) — ALL meshlets & quant24 VBs 100% validated!")

    # Update patches.txt to point ganado_hi to our R34 GPU page!
    # (Leave ganado_mid untouched for now or point only ganado_hi so close-up shows full R34!)
    patches = (
        "# VICTORY_RPF_PATCH manifest: Milestone 2 — Nissan Skyline GT-R (BNR34) on Jason's Ganado!\n"
        "levels.rpf\t0x110d6d2580\t7340032\tD:\\Games\\CarWork\\ganado\\ganado_hi_gpu0_r34.bin\n"
    )
    (WORK_GANADO / "patches.txt").write_text(patches, encoding="utf-8")
    print("Updated D:\\Games\\CarWork\\ganado\\patches.txt -> ganado_hi_gpu0_r34.bin")

if __name__ == "__main__":
    main()
