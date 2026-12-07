import struct, re
from collections import Counter, defaultdict
from pathlib import Path

WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")
R34_YTD    = Path(r"D:\Games\CarWork\r34\unpacked\skyline.ytd.sys.bin")

def p5(buf, off):
    if off is None or off + 8 > len(buf): return None
    v, = struct.unpack_from("<Q", buf, off)
    return (v & 0x0fffffff) if (v >> 28) == 5 else None

def main():
    buf = R34_HI_SYS.read_bytes()
    drw = p5(buf, 0x30)
    lod0 = p5(buf, drw + 0x50)
    ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
    m_off = p5(buf, ml_ptr & 0x0fffffff)
    g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff
    sm_off = p5(buf, m_off + 0x20)

    # 1. Check ALL ASCII strings in skyline_hi.yft shader group + ytd (to see texture names!)
    ytd = R34_YTD.read_bytes()
    ytd_names = sorted(set(m.group(0).decode("ascii") for m in re.finditer(rb"[A-Za-z0-9_]{4,40}(?=\x00)", ytd)))
    print("=== 1. SKYLINE.YTD TEXTURE NAMES ===")
    print(" ", [s for s in ytd_names if any(k in s.lower() for k in ("grill","inter","mesh","light","glass","badge","chrome","metal","black","gray","grey","carbon","plastic","bumper","vent","body","paint","fuel","trim"))][:40])

    # 2. Check RAW skyline_hi.yft vehicle_paint3 (g[3..10]) triangles in upper grille & lower bumper opening!
    # Transform same as packer: x*1.015, y*0.991 + 0.120, z*0.985 + 0.025
    print("\n=== 2. RAW SKYLINE_HI vehicle_paint3 TRIS CROSSING UPPER GRILLE & LOWER INTAKE ===")
    for gi in (3, 4, 5, 6, 7, 8, 9, 10, 19, 20, 21, 26, 49):
        go = p5(buf, g_off + gi * 8)
        vb_off = p5(buf, go + 0x18); ib_off = p5(buf, go + 0x38)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5(buf, vb_off + 0x10); ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]; id_ = p5(buf, ib_off + 0x10)
        sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
        vs = [struct.unpack_from("<3f", buf, vd + vi * stride) for vi in range(vc)]
        ug_t = li_t = side_inlet_t = 0
        for ti in range(ic // 3):
            i0, i1, i2 = struct.unpack_from("<3H", buf, id_ + ti * 6)
            cx = (vs[i0][0]+vs[i1][0]+vs[i2][0])/3.0
            cy = (vs[i0][1]+vs[i1][1]+vs[i2][1])/3.0
            cz = (vs[i0][2]+vs[i1][2]+vs[i2][2])/3.0
            if abs(cx) < 0.30 and cy > 1.95 and 0.17 <= cz <= 0.28: ug_t += 1
            if abs(cx) < 0.32 and cy > 1.85 and -0.10 <= cz <= 0.14: li_t += 1
            if 0.40 < abs(cx) < 0.78 and cy > 1.85 and -0.10 <= cz <= 0.12: side_inlet_t += 1
        if ug_t or li_t or side_inlet_t:
            print(f"  RAW g[{gi:2d}] sh={sh_idx:2d}: upper_grille_tris={ug_t:4d} lower_center_tris={li_t:4d} side_inlet_tris={side_inlet_t:4d}")

    # 3. Check PACKED VB 0x340880 (PAINT) triangles crossing upper grille & lower center intake!
    gpu = (WORK_ELEGY / "elegy_hi_gpu0_r34.bin").read_bytes()
    hdr = struct.unpack_from("<20I", gpu, 0x340880)
    slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
    nv = (slots[1][2]-0x80)//8
    bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", gpu, 0x340880+0x60)
    ppts = []
    for i in range(nv):
        w0,w1 = struct.unpack_from("<2I", gpu, 0x340880+0x80+i*8)
        ppts.append((bx+((w0>>8)&0xffffff)*sx, by+(((w1&0xffff)<<8)|(w0&0xff))*sy, bz+((w1>>16)&0xffff)*sz))
    # Read packed meshlet IB 0x70ef50
    w0, nt, vi = struct.unpack_from("<3I", gpu, 0x70ef50)
    nm = w0 & 0x1ffff
    m_base = 0x70ef50 + 12; pt_base = m_base + nm*16; vi_base = pt_base + nt*4
    p_ug = p_li = p_big = 0
    for t in range(nt):
        pk, = struct.unpack_from("<I", gpu, pt_base + t*4)
        if pk == 0: continue
        i0,i1,i2 = pk&0x7f, (pk>>7)&0x7f, (pk>>14)&0x7f
        mid = (pk>>21)&0x7ff
        m0,m1 = struct.unpack_from("<2I", gpu, m_base + mid*16)
        bvi = ((m0<<2)&0x10000)|(m1&0xffff)
        v0,v1,v2 = [struct.unpack_from("<H", gpu, vi_base+(bvi+loc)*2)[0] for loc in (i0,i1,i2)]
        cx = (ppts[v0][0]+ppts[v1][0]+ppts[v2][0])/3.0
        cy = (ppts[v0][1]+ppts[v1][1]+ppts[v2][1])/3.0
        cz = (ppts[v0][2]+ppts[v1][2]+ppts[v2][2])/3.0
        # Back to raw coords roughly: y_raw = cy - 0.120, z_raw = cz - 0.025
        if abs(cx) < 0.30 and cy > 2.07 and 0.19 <= cz <= 0.30: p_ug += 1
        if abs(cx) < 0.32 and cy > 1.97 and -0.08 <= cz <= 0.16: p_li += 1
    print(f"  PACKED PAINT 0x340880: upper_grille_tris={p_ug} lower_center_tris={p_li}")

    # 4. CHECK FUEL CAP IN ELEGY_HI ORIGINAL! Find which VB/bone holds 'fuel_cap' in elegy_hi!
    print("\n=== 4. CHECKING ELEGY_HI ORIGINAL FOR FUEL_CAP BONE & ALL UNCOLLAPSED CHUNKS ===")
    orig_cpu0 = (WORK_ELEGY / "elegy_hi_cpu0.bin").read_bytes()
    orig_gpu  = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    # Find ALL 0x6xxxxxxx pointers in elegy_hi_cpu0 + cpu1 and verify EVERY VB!
    orig_cpu = orig_cpu0 + (WORK_ELEGY / "elegy_hi_cpu1.bin").read_bytes()
    # Check if there are ANY VBs in elegy_hi_gpu0_r34.bin near right-rear fuel door (X > 0.70, Y in [-1.7, -1.0], Z in [0.25, 0.65])
    # AND check if original elegy_hi had a fuel_cap vertex cluster on the RIGHT side!
    for goff in (0x340880, 0x4ddc90, 0x000000, 0x7d9f20, 0x803220, 0x82cda0, 0x839990):
        hdr = struct.unpack_from("<20I", orig_gpu, goff)
        slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
        nv = (slots[1][2]-0x80)//8
        bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", orig_gpu, goff+0x60)
        off8 = next((o for i,t,o in slots if i==8), None)
        st8 = next(((slots[k+1][2]-o)//nv for k,(i,t,o) in enumerate(slots) if i==8), 0)
        fc = Counter()
        for i in range(nv):
            w0,w1 = struct.unpack_from("<2I", orig_gpu, goff+0x80+i*8)
            a=bx+((w0>>8)&0xffffff)*sx; b=by+(((w1&0xffff)<<8)|(w0&0xff))*sy; c=bz+((w1>>16)&0xffff)*sz
            x,y,z = (c,b,a) if sw==0 else ((b,c,a) if sw==1 else (a,b,c))
            if x > 0.75 and -1.8 <= y <= -1.1 and 0.30 <= z <= 0.65:
                bid = (orig_gpu[goff+off8+i] if st8==1 else struct.unpack_from("<H", orig_gpu, goff+off8+i*st8)[0]) if off8 is not None else -1
                fc[bid] += 1
        if fc:
            print(f"  ORIG ELEGY VB {goff:#08x} right-rear quarter bones: {fc.most_common(5)}")

    # Check SKYLINE_HI bone/vert positions around fuel door X > 0.75, Y in [-1.8,-1.1], Z in [0.25, 0.65]
    # Check if there are TWO overlapping shells in skyline_hi (e.g. g[3] + g[4] or g[1]!)
    print("\n=== 5. CHECKING PACKED ELEGY_HI_R34 FUEL CAP REGION (X > 0.78, Y in [-1.65,-1.05], Z in [0.25, 0.65]) ===")
    for name, goff in [("PAINT 0x340880", 0x340880), ("BLACK 0x4ddc90", 0x4ddc90), ("CHROME/UB 0x000000", 0x000000), ("INTERIOR 0x423d60", 0x423d60)]:
        hdr = struct.unpack_from("<20I", gpu, goff)
        slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
        nv = (slots[1][2]-0x80)//8
        bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", gpu, goff+0x60)
        hits = []
        for i in range(nv):
            w0,w1 = struct.unpack_from("<2I", gpu, goff+0x80+i*8)
            x=bx+((w0>>8)&0xffffff)*sx; y=by+(((w1&0xffff)<<8)|(w0&0xff))*sy; z=bz+((w1>>16)&0xffff)*sz
            if x > 0.78 and -1.65 <= y <= -1.05 and 0.25 <= z <= 0.65:
                hits.append((x, y, z))
        if hits:
            print(f"  {name:18s}: {len(hits):4d} verts X=[{min(p[0] for p in hits):+.3f},{max(p[0] for p in hits):+.3f}] Y=[{min(p[1] for p in hits):+.3f},{max(p[1] for p in hits):+.3f}] Z=[{min(p[2] for p in hits):+.3f},{max(p[2] for p in hits):+.3f}]")

if __name__ == "__main__":
    main()
