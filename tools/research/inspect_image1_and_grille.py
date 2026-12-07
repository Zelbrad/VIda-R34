import struct
from collections import Counter, defaultdict
from pathlib import Path

WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")

def decode_vb_pts(gpu, goff):
    hdr = struct.unpack_from("<20I", gpu, goff)
    slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
    nv = (slots[1][2]-0x80)//8
    bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", gpu, goff+0x60)
    off1 = next((o for i,t,o in slots if i==1), None)
    pts = []
    for i in range(nv):
        w0,w1 = struct.unpack_from("<2I", gpu, goff+0x80+i*8)
        x = bx+((w0>>8)&0xffffff)*sx; y = by+(((w1&0xffff)<<8)|(w0&0xff))*sy; z = bz+((w1>>16)&0xffff)*sz
        mat = gpu[goff+off1+i*4+3] if off1 is not None else -1
        pts.append((x, y, z, mat))
    return pts

def check_packed_grille_and_fuel():
    gpu = (WORK_ELEGY / "elegy_hi_gpu0_r34.bin").read_bytes()
    print("=== 1. PACKED ELEGY_HI_R34 VERTICES IN UPPER GRILLE (|X|<0.35, Y>2.05, Z in [0.18,0.34]) & LOWER INTAKE (|X|<0.38, Y>1.95, Z in [-0.10,0.16]) ===")
    for name, goff in [("PAINT 0x340880", 0x340880), ("BLACK 0x4ddc90", 0x4ddc90), ("CHROME/UB 0x000000", 0x000000), ("EMISS 0x6e00b0", 0x6e00b0)]:
        pts = decode_vb_pts(gpu, goff)
        ug = [p for p in pts if abs(p[0]) < 0.35 and p[1] > 2.05 and 0.18 <= p[2] <= 0.34]
        li = [p for p in pts if abs(p[0]) < 0.38 and p[1] > 1.95 and -0.10 <= p[2] <= 0.16]
        print(f"  {name:18s}: upper_grille={len(ug):4d} (mats={Counter(p[3] for p in ug).most_common(3)}) | lower_intake={len(li):4d} (mats={Counter(p[3] for p in li).most_common(3)})")
        if ug:
            print(f"    ug Y=[{min(p[1] for p in ug):+.3f},{max(p[1] for p in ug):+.3f}] Z=[{min(p[2] for p in ug):+.3f},{max(p[2] for p in ug):+.3f}]")
        if li:
            print(f"    li Y=[{min(p[1] for p in li):+.3f},{max(p[1] for p in li):+.3f}] Z=[{min(p[2] for p in li):+.3f},{max(p[2] for p in li):+.3f}]")

    print("\n=== 2. CHECKING RIGHT-REAR FUEL DOOR REGION IN SKYLINE_HI (raw X>0.82, Y in [-1.8,-1.3], Z in [0.35,0.65]) ===")
    # Also check ORIGINAL elegy_hi_gpu0.bin for ANY fuel door geometry on RIGHT side (X>0.75, Y in [-1.8,-1.1], Z in [0.30,0.65])!
    orig_hi = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    orig_cpu = (WORK_ELEGY / "elegy_hi_cpu0.bin").read_bytes() + (WORK_ELEGY / "elegy_hi_cpu1.bin").read_bytes()
    # Search CPU strings for fuel / cap / petrol / gas / filler
    import re
    fstrs = sorted(set(m.group(0).decode("ascii","ignore") for m in re.finditer(rb"[A-Za-z0-9_]*(?:fuel|petrol|cap|filler|gas|tank)[A-Za-z0-9_]*", orig_cpu, re.I)))
    print("  elegy_hi CPU fuel/cap strings:", fstrs)

    # Check ALL VBs in elegy_hi_gpu0_r34.bin to confirm ZERO original Elegy VBs survived uncollapsed!
    pos = 0
    nonzero = []
    while True:
        idx = gpu.find(b"\x42\x40\x00\x00", pos)
        if idx == -1: break
        if (idx & 0xf) == 0 and idx + 0x80 < len(gpu):
            bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", gpu, idx+0x60)
            if abs(bx) > 1e-4 or abs(by) > 1e-4 or abs(bz) > 1e-4:
                nonzero.append((hex(idx), round(bx,2), round(by,2), round(bz,2)))
        pos = idx + 4
    print("  Non-zero VBs in elegy_hi_gpu0_r34.bin:", nonzero)

    # Check SKYLINE_HI vehicle_paint3 g[3..10] vs vehicle_mesh near fuel door AND near front bumper grille!
    buf = R34_HI_SYS.read_bytes()
    def p5(off):
        if off is None or off + 8 > len(buf): return None
        v, = struct.unpack_from("<Q", buf, off)
        return (v & 0x0fffffff) if (v >> 28) == 5 else None
    drw = p5(0x30)
    lod0 = p5(drw + 0x50)
    ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
    m_off = p5(ml_ptr & 0x0fffffff)
    g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff
    sm_off = p5(m_off + 0x20)

    print("\n=== 3. SKYLINE_HI: CHECKING EVERY SHADER'S TEXTURE NAMES (to ID chrome reflectors vs gray inlets vs black grille!) ===")
    sg = p5(drw + 0x10)
    sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
    sh_off = sh_ptr & 0x0fffffff
    for si in range(sh_cnt):
        so = p5(sh_off + si * 8)
        # Shader parameter block ptr is at so + 0x00!
        pblk = p5(so + 0x00)
        pcnt = buf[so + 0x1E]
        tcnt = buf[so + 0x1F]
        texs = []
        if pblk and pcnt < 40:
            for pi in range(min(pcnt, 16)):
                tp = p5(pblk + pi * 8)
                if tp and tp + 0x30 < len(buf):
                    # Texture reference name string ptr is often at tp + 0x28
                    np_ = p5(tp + 0x28)
                    if np_ and np_ < len(buf) - 4:
                        end = buf.find(b"\x00", np_, np_ + 64)
                        if end > np_:
                            s = buf[np_:end].decode("ascii", "ignore")
                            if s and all(32 <= ord(c) < 127 for c in s):
                                texs.append(s)
        # Find geoms using this shader
        gis = [gi for gi in range(g_cnt) if struct.unpack_from("<H", buf, sm_off + gi*2)[0] == si]
        if gis:
            print(f"  sh[{si:2d}] geoms={gis} texs={texs[:5]}")

if __name__ == "__main__":
    check_packed_grille_and_fuel()
