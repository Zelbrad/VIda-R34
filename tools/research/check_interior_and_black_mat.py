import struct
from collections import Counter, defaultdict
from pathlib import Path

WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")
R34_BASE_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline.yft.sys.bin")

def dump_vb_samples(fname, goff, target_mats, label):
    gpu = (WORK_ELEGY / fname).read_bytes()
    hdr = struct.unpack_from("<20I", gpu, goff)
    slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
    nv = (slots[1][2]-0x80)//8
    sinfo = [(i, (slots[k+1][2]-o)//nv if k+1<len(slots) else (8 if i==17 else 4)) for k,(i,t,o) in enumerate(slots)]
    print(f"=== {fname} {label} VB {goff:#08x} nv={nv} slots={sinfo} ===")
    off1 = next(o for i,t,o in slots if i==1)
    by_m = Counter(gpu[goff+off1+i*4+3] for i in range(nv))
    print("  top mats:", [(hex(m), c) for m, c in by_m.most_common(10)])
    for m in target_mats:
        # Find a vertex with mat == m
        for i in range(nv):
            if gpu[goff+off1+i*4+3] == m:
                row = {}
                for k,(idx,tag,soff) in enumerate(slots):
                    if idx in (0, 2, 17): continue
                    st = (slots[k+1][2]-soff)//nv if k+1<len(slots) else 4
                    row[idx] = gpu[goff+soff+i*st:goff+soff+(i+1)*st].hex()
                print(f"  mat={m:#04x} (cnt={by_m[m]:5d}) ex v={i}: {row}")
                break

def check_elegy_lo_ibs():
    lo_gpu = (WORK_ELEGY / "elegy_lo_gpu0.bin").read_bytes()
    print("\n=== ELEGY_LO IB CAPACITIES ===")
    for vb, ib in [(0x000000, 0x027330), (0x02aa20, 0x02cb20), (0x02c230, 0x02cd30)]:
        hdr = struct.unpack_from("<20I", lo_gpu, vb)
        slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
        nv = (slots[1][2]-0x80)//8
        w0, nt, vi = struct.unpack_from("<3I", lo_gpu, ib)
        nm = w0 & 0x1ffff
        print(f"  LO VB {vb:#08x} ({nv:4d}v) <-> IB {ib:#08x} ({nt:4d}t, {nm:2d}m, {vi:4d}vi)")
        # Print sample v=0 attrs
        row = {}
        for k,(idx,tag,soff) in enumerate(slots):
            if idx in (0,2,17): continue
            st = (slots[k+1][2]-soff)//nv if k+1<len(slots) else 4
            row[idx] = lo_gpu[vb+soff:vb+soff+st].hex()
        print(f"    v=0: {row}")

def check_r34_lo_and_rear_rects():
    print("\n=== SKYLINE_BASE LOD0 / LOD1 / LOD3 GEOMS ===")
    buf = R34_BASE_SYS.read_bytes()
    def p5(off):
        if off is None or off + 8 > len(buf): return None
        v, = struct.unpack_from("<Q", buf, off)
        return (v & 0x0fffffff) if (v >> 28) == 5 else None
    drw = p5(0x30)
    sg = p5(drw + 0x10)
    sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
    sh_off = sh_ptr & 0x0fffffff
    for lod_idx in (0, 1, 3):
        lod = p5(drw + 0x50 + lod_idx * 8)
        ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod)
        m_off = p5(ml_ptr & 0x0fffffff)
        g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
        g_off = g_ptr & 0x0fffffff
        sm_off = p5(m_off + 0x20)
        print(f"  LOD{lod_idx}: {g_cnt} geoms:")
        for gi in range(g_cnt):
            go = p5(g_off + gi * 8)
            vb_off = p5(go + 0x18); ib_off = p5(go + 0x38)
            stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
            vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
            vd = p5(vb_off + 0x10); ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]
            sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
            xs,ys,zs = [],[],[]
            for vi in range(vc):
                x,y,z = struct.unpack_from("<3f", buf, vd + vi*stride)
                xs.append(x); ys.append(y); zs.append(z)
            print(f"    g[{gi:2d}] sh={sh_idx:2d} vc={vc:4d} tc={ic//3:4d} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}]")

    # Also check what is at the rear bumper silver rectangles in SKYLINE_HI (Y < -2.25, Z in [0.05, 0.35])!
    print("\n=== SKYLINE_HI GEOMS WITH REAR BUMPER/EXHAUST/BADGE/MESH PARTS (Y < -2.2, Z < 0.4) ===")
    buf = R34_HI_SYS.read_bytes()
    def p5h(off):
        v, = struct.unpack_from("<Q", buf, off)
        return (v & 0x0fffffff) if (v >> 28) == 5 else None
    drw = p5h(0x30)
    lod0 = p5h(drw + 0x50)
    ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
    m_off = p5h(ml_ptr & 0x0fffffff)
    g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff
    sm_off = p5h(m_off + 0x20)
    for gi in range(g_cnt):
        go = p5h(g_off + gi * 8)
        vb_off = p5h(go + 0x18); ib_off = p5h(go + 0x38)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5h(vb_off + 0x10)
        sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
        # Count verts with Y < -2.2 and 0.05 < Z < 0.35
        hit = 0
        for vi in range(vc):
            x,y,z = struct.unpack_from("<3f", buf, vd + vi*stride)
            if y < -2.25 and 0.05 < z < 0.35: hit += 1
        if hit > 20 and stride != 52:
            print(f"    g[{gi:2d}] sh={sh_idx:2d} st={stride} vc={vc:4d} rear_low_verts={hit:4d}")

if __name__ == "__main__":
    dump_vb_samples("elegy_hi_gpu0.bin",  0x4ddc90, [0x09, 0x0c, 0x1e, 0x06, 0x08], "HI EXT_BLACK")
    dump_vb_samples("elegy_hi_gpu0.bin",  0x423d60, [0x2d, 0x2c, 0x28, 0xaf, 0xb8], "HI INTERIOR")
    dump_vb_samples("elegy_hi_gpu0.bin",  0x000000, [0x09, 0x0c, 0x06, 0x07, 0x08, 0x12, 0x1f], "HI UNDERBODY")
    dump_vb_samples("elegy_mid_gpu0.bin", 0x4da140, [0x09, 0x0c, 0x1e], "MID-1 EXT_BLACK")
    dump_vb_samples("elegy_mid_gpu0.bin", 0x619850, [0x09, 0x0c, 0x00], "MID-2 EXT_BLACK")
    dump_vb_samples("elegy_mid_gpu0.bin", 0x45d6d0, [0x2d, 0x2c], "MID-1 INTERIOR")
    dump_vb_samples("elegy_mid_gpu0.bin", 0x67b090, [0x2d, 0x2c], "MID-2 INTERIOR")
    check_elegy_lo_ibs()
    check_r34_lo_and_rear_rects()
