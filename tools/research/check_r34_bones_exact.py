import struct
from collections import Counter, defaultdict
from pathlib import Path

R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")
R34_BASE_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline.yft.sys.bin")
WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")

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

def check_r34_bones(sys_path, label):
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
        if nptr:
            bnames[bi] = buf[nptr:buf.find(b"\x00", nptr)].decode("ascii", "replace")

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

    print(f"=== {label}: PER-SHADER REAL BONE BREAKDOWN (byte +18 -> go+0x68 table) ===")
    by_shader_bone = defaultdict(lambda: defaultdict(lambda: [0, 1e9,-1e9, 1e9,-1e9, 1e9,-1e9]))
    for gi in range(g_cnt):
        go = p5(g_off + gi * 8)
        vb_off = p5(go + 0x18)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5(vb_off + 0x10)
        bi_ptr = p5(go + 0x68)
        bi_cnt = struct.unpack_from("<H", buf, go + 0x72)[0]
        sname = sh_map[struct.unpack_from("<H", buf, sm_off + gi * 2)[0]]
        for vi in range(vc):
            off = vd + vi * stride
            x, y, z = struct.unpack_from("<3f", buf, off)
            # Dominant blend weight among +12..+16
            w = buf[off+12:off+16]
            idx_lane = max(range(4), key=lambda k: w[k])
            b_local = buf[off + 16 + idx_lane]
            if bi_ptr and b_local < bi_cnt:
                real_b = struct.unpack_from("<H", buf, bi_ptr + b_local * 2)[0]
            else:
                real_b = b_local
            st = by_shader_bone[sname][real_b]
            st[0] += 1
            st[1]=min(st[1],x); st[2]=max(st[2],x)
            st[3]=min(st[3],y); st[4]=max(st[4],y)
            st[5]=min(st[5],z); st[6]=max(st[6],z)

    for sname in ("vehicle_paint3", "vehicle_vehglass", "vehicle_vehglass_inner", "vehicle_lightsemissive", "vehicle_mesh", "vehicle_badges", "vehicle_licenseplate"):
        if sname not in by_shader_bone: continue
        print(f"  Shader {sname}:")
        for b, st in sorted(by_shader_bone[sname].items(), key=lambda kv: -kv[1][0]):
            print(f"    bone[{b:2d}] {bnames.get(b,'?'):16s}: verts={st[0]:5d} X=[{st[1]:+.2f},{st[2]:+.2f}] Y=[{st[3]:+.2f},{st[4]:+.2f}] Z=[{st[5]:+.2f},{st[6]:+.2f}]")

def check_glass_geometry():
    print("\n=== CHECKING SKYLINE_HI & SKYLINE_BASE GLASS GEOMS (uvs, normals, double-sided?) ===")
    for label, p in [("HI", R34_HI_SYS), ("BASE", R34_BASE_SYS)]:
        buf = p.read_bytes()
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
        for gi in range(g_cnt):
            sname = sh_map[struct.unpack_from("<H", buf, sm_off + gi * 2)[0]]
            if "glass" not in sname: continue
            go = p5(g_off + gi * 8)
            vb_off = p5(go + 0x18); ib_off = p5(go + 0x38)
            stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
            vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
            vd = p5(vb_off + 0x10); ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]; id_ = p5(ib_off + 0x10)
            # Check face normal vs vertex normal dot product!
            verts = [struct.unpack_from("<3f", buf, vd + vi * stride) for vi in range(vc)]
            norms = [struct.unpack_from("<3f", buf, vd + vi * stride + 20) for vi in range(vc)]
            pos_dot = neg_dot = 0
            for ti in range(ic // 3):
                i0, i1, i2 = struct.unpack_from("<3H", buf, id_ + ti * 6)
                p0, p1, p2 = verts[i0], verts[i1], verts[i2]
                ax, ay, az = p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2]
                bx, by, bz = p2[0]-p0[0], p2[1]-p0[1], p2[2]-p0[2]
                fx, fy, fz = ay*bz-az*by, az*bx-ax*bz, ax*by-ay*bx
                dot = fx*norms[i0][0] + fy*norms[i0][1] + fz*norms[i0][2]
                if dot > 0: pos_dot += 1
                elif dot < 0: neg_dot += 1
            # Count tris in front (Y > 1.0 = headlights!) vs cabin (Y <= 1.0 = windows!)
            n_head = sum(1 for ti in range(ic//3) if verts[struct.unpack_from("<H", buf, id_+ti*6)[0]][1] > 1.0)
            print(f"  {label:4s} g[{gi:2d}] {sname:22s} vc={vc:4d} tc={ic//3:4d} head_tris={n_head:4d} cabin_tris={ic//3-n_head:4d} winding(+/-)={pos_dot}/{neg_dot}")

if __name__ == "__main__":
    check_r34_bones(R34_HI_SYS, "SKYLINE_HI")
    check_r34_bones(R34_BASE_SYS, "SKYLINE_BASE")
    check_glass_geometry()
