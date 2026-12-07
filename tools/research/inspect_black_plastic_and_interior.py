import struct
from collections import Counter, defaultdict
from pathlib import Path

WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")
R34_BASE_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline.yft.sys.bin")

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
    "vehicle_generic_smallspecmap","vehicle_generic_detail2","vehicle_generic_alloy_silver_spec",
    "vehicle_generic_tyrewallblack","vehicle_generic_burnt_out","vehicle_cloth","vehicle_cloth2",
    "vehicle_leather","vehicle_plastic","vehicle_rubber","vehicle_carbon","vehicle_emissive_opaque",
    "vehicle_emissive_alpha","vehicle_lightson","vehicle_paint1_enveff","vehicle_paint2_enveff",
    "vehicle_mesh_enveff","vehicle_interior2_enveff","vehicle_generic_doorshut",
]}

def inspect_all_r34_geoms():
    print("=== 1. ALL 51 GEOMS IN SKYLINE_HI.YFT (finding EVERY missing interior/trim geom!) ===")
    buf = R34_HI_SYS.read_bytes()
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
        # Also try to find ASCII shader/texture strings referenced by this shader's param block
        sh_map[si] = found[0] if found else f"sh_{si}({u[1]:#010x})"

    lod0 = p5(drw + 0x50)
    ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
    m_off = p5(ml_ptr & 0x0fffffff)
    g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff
    sm_off = p5(m_off + 0x20)

    by_sh = defaultdict(lambda: [0, 0, 1e9,-1e9, 1e9,-1e9, 1e9,-1e9, Counter()])
    for gi in range(g_cnt):
        go = p5(g_off + gi * 8)
        vb_off = p5(go + 0x18); ib_off = p5(go + 0x38)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5(vb_off + 0x10); ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]
        bi_ptr = p5(go + 0x68); bi_cnt = struct.unpack_from("<H", buf, go + 0x72)[0]
        sname = sh_map[struct.unpack_from("<H", buf, sm_off + gi * 2)[0]]
        st = by_sh[sname]
        st[0] += vc; st[1] += ic // 3
        for vi in range(vc):
            off = vd + vi * stride
            x, y, z = struct.unpack_from("<3f", buf, off)
            st[2]=min(st[2],x); st[3]=max(st[3],x)
            st[4]=min(st[4],y); st[5]=max(st[5],y)
            st[6]=min(st[6],z); st[7]=max(st[7],z)
            w = buf[off+12:off+16]
            lane = max(range(4), key=lambda k: w[k])
            b_loc = buf[off + 16 + lane]
            rb = struct.unpack_from("<H", buf, bi_ptr + b_loc * 2)[0] if (bi_ptr and b_loc < bi_cnt) else b_loc
            st[8][bnames.get(rb, str(rb))] += 1
    for sname, st in sorted(by_sh.items(), key=lambda kv: -kv[1][1]):
        top_b = ", ".join(f"{b}:{c}" for b, c in st[8].most_common(4))
        print(f"  {sname:28s}: vc={st[0]:6d} tc={st[1]:6d} X=[{st[2]:+.2f},{st[3]:+.2f}] Y=[{st[4]:+.2f},{st[5]:+.2f}] Z=[{st[6]:+.2f},{st[7]:+.2f}] | {top_b}")

def inspect_elegy_materials():
    gpu = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    def dump_vb_mats(goff, label):
        hdr = struct.unpack_from("<20I", gpu, goff)
        slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
        nv = (slots[1][2]-0x80)//8
        bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", gpu, goff+0x60)
        off1 = next(o for i,t,o in slots if i==1)
        off8 = next((o for i,t,o in slots if i==8), None)
        st8 = next(((slots[k+1][2]-o)//nv for k,(i,t,o) in enumerate(slots) if i==8), 0)
        off12 = next((o for i,t,o in slots if i==12), None)
        off3 = next((o for i,t,o in slots if i==3), None)
        st3 = next(((slots[k+1][2]-o)//nv for k,(i,t,o) in enumerate(slots) if i==3), 0)
        by_mat = defaultdict(list)
        for i in range(nv):
            w0,w1 = struct.unpack_from("<2I", gpu, goff+0x80+i*8)
            x = bx+((w0>>8)&0xffffff)*sx; y = by+(((w1&0xffff)<<8)|(w0&0xff))*sy; z = bz+((w1>>16)&0xffff)*sz
            s1 = gpu[goff+off1+i*4:goff+off1+(i+1)*4]
            mat_id = s1[3]
            b = (gpu[goff+off8+i] if st8==1 else struct.unpack_from("<H", gpu, goff+off8+i*st8)[0]) if off8 is not None else -1
            s12 = gpu[goff+off12+i*4:goff+off12+(i+1)*4].hex() if off12 is not None else ""
            s3 = gpu[goff+off3+i*st3:goff+off3+(i+1)*st3].hex() if off3 is not None else ""
            by_mat[mat_id].append((i, x, y, z, b, s1.hex(), s12, s3))
        print(f"\n=== 2. ELEGY_HI {label} (VB {goff:#08x}, nv={nv}) MATERIAL PALETTE IDs (s1 byte 3) ===")
        for mid, rows in sorted(by_mat.items(), key=lambda kv: -len(kv[1]))[:15]:
            xs=[r[1] for r in rows]; ys=[r[2] for r in rows]; zs=[r[3] for r in rows]
            tb = Counter(r[4] for r in rows).most_common(3)
            r0 = rows[len(rows)//2]
            print(f"  mat={mid:#04x} n={len(rows):5d} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] bones={[hex(b) for b,_ in tb]} ex: s1={r0[5]} s12={r0[6]} s3={r0[7]}")

    dump_vb_mats(0x000000, "TRIM/UNDERBODY")
    dump_vb_mats(0x4ddc90, "EXTERIOR BLACK PLASTIC/TRIM")
    dump_vb_mats(0x423d60, "INTERIOR DASH+CABIN")
    dump_vb_mats(0x56f4a0, "WIPERS/MIRRORS/DOORS")

def inspect_elegy_lo_and_mid_interior():
    print("\n=== 3. ELEGY_LO ALL 3 VBs ===")
    lo_gpu = (WORK_ELEGY / "elegy_lo_gpu0.bin").read_bytes()
    for goff in (0x000000, 0x02aa20, 0x02c230):
        hdr = struct.unpack_from("<20I", lo_gpu, goff)
        slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
        nv = (slots[1][2]-0x80)//8
        bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", lo_gpu, goff+0x60)
        xs,ys,zs = [],[],[]
        for i in range(nv):
            w0,w1 = struct.unpack_from("<2I", lo_gpu, goff+0x80+i*8)
            xs.append(bx+((w0>>8)&0xffffff)*sx); ys.append(by+(((w1&0xffff)<<8)|(w0&0xff))*sy); zs.append(bz+((w1>>16)&0xffff)*sz)
        off1 = next((o for i,t,o in slots if i==1), None)
        s1_c = Counter(lo_gpu[goff+off1+i*4:goff+off1+(i+1)*4].hex() for i in range(nv)).most_common(3) if off1 else []
        print(f"  LO VB {goff:#08x}: nv={nv:4d} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] slots={[(i,(slots[k+1][2]-o)//nv if k+1<len(slots) else 4) for k,(i,t,o) in enumerate(slots)]} s1={s1_c}")

    # Also find IB for elegy_mid 0x45d6d0 & 0x67b090 (interior) and 0x4da140 & 0x619850 (exterior black trim!)
    print("\n=== 4. ELEGY_HI & ELEGY_MID EXTERIOR-TRIM & INTERIOR VB->IB PAIRS ===")
    for name, targets in [("elegy_hi", {0x4ddc90, 0x423d60, 0x647430, 0x56f4a0}),
                          ("elegy_mid", {0x4da140, 0x619850, 0x45d6d0, 0x67b090, 0x6c27f0, 0x6febe0})]:
        cpu = (WORK_ELEGY/f"{name}_cpu0.bin").read_bytes() + (WORK_ELEGY/f"{name}_cpu1.bin").read_bytes()
        gpu = (WORK_ELEGY/f"{name}_gpu0.bin").read_bytes()
        vbs, ibs = {}, []
        for coff in range(0, len(cpu)-8, 8):
            v, = struct.unpack_from("<Q", cpu, coff)
            if (v>>28)==6 and (v&0x0fffffff)<len(gpu):
                g = v&0x0fffffff
                if gpu[g:g+4]==b"\x42\x40\x00\x00":
                    hdr = struct.unpack_from("<20I", gpu, g)
                    offs = sorted((x>>8)*2 for x in hdr[1:18] if x)
                    vbs[g] = (offs[0]-0x80)//8
                else:
                    w0,w1,w2 = struct.unpack_from("<3I", gpu, g)
                    nm = w0&0x1ffff
                    if 1<=nm<=4096 and 1<=w1<=500000 and 1<=w2<=200000 and g+12+nm*16+w1*4+w2*2<=len(gpu):
                        mx = max(struct.unpack_from(f"<{w2}H", gpu, g+12+nm*16+w1*4))
                        ibs.append((g, nm, w1, w2, mx))
        for ib, nm, nt, vi, mx in ibs:
            m = [vb for vb, nv in vbs.items() if nv == mx + 1]
            if not m: m = [vb for vb, nv in vbs.items() if mx < nv <= mx + 64]
            if m and m[0] in targets:
                print(f"  {name:9s} VB {m[0]:#08x} ({vbs[m[0]]:5d}v) <-> IB {ib:#08x} ({nt:5d}t, {nm:3d}m, {vi:5d}vi)")

if __name__ == "__main__":
    inspect_all_r34_geoms()
    inspect_elegy_materials()
    inspect_elegy_lo_and_mid_interior()
