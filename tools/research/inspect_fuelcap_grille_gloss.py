import struct
from collections import Counter, defaultdict
from pathlib import Path

WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")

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

def inspect_r34_front_and_fuelcap():
    buf = R34_HI_SYS.read_bytes()
    def p5(off):
        if off is None or off + 8 > len(buf): return None
        v, = struct.unpack_from("<Q", buf, off)
        return (v & 0x0fffffff) if (v >> 28) == 5 else None
    drw = p5(0x30)
    skel = p5(drw + 0x18)
    bones_ptr = p5(skel + 0x20)
    bone_cnt = struct.unpack_from("<H", buf, skel + 0x5E)[0]
    bnames = {bi: (buf[p5(bones_ptr+bi*0x50+0x38):buf.find(b"\x00", p5(bones_ptr+bi*0x50+0x38))].decode("ascii","replace") if p5(bones_ptr+bi*0x50+0x38) else str(bi)) for bi in range(bone_cnt)}

    sg = p5(drw + 0x10)
    sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
    sh_off = sh_ptr & 0x0fffffff
    sh_map = {}
    for si in range(sh_cnt):
        so = p5(sh_off + si * 8)
        u = struct.unpack_from("<8I", buf, so)
        found = [KNOWN_SH[x] for x in u if x in KNOWN_SH]
        # Also search shader param data for embedded texture names!
        sh_map[si] = found[0] if found else f"sh_{si}"

    lod0 = p5(drw + 0x50)
    ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
    m_off = p5(ml_ptr & 0x0fffffff)
    g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff
    sm_off = p5(m_off + 0x20)

    print("=== 1. SKYLINE_HI GEOMS IN FRONT GRILLE / AIR INLETS / INTERCOOLER (|X|<0.8, Y>1.75, Z in [-0.2, +0.35]) ===")
    for gi in range(g_cnt):
        go = p5(g_off + gi * 8)
        vb_off = p5(go + 0x18); ib_off = p5(go + 0x38)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5(vb_off + 0x10); ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]
        bi_ptr = p5(go + 0x68); bi_cnt = struct.unpack_from("<H", buf, go + 0x72)[0]
        sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
        sname = sh_map[sh_idx]
        hits = []
        bc = Counter()
        for vi in range(vc):
            off = vd + vi * stride
            x, y, z = struct.unpack_from("<3f", buf, off)
            if abs(x) < 0.80 and y > 1.75 and -0.20 <= z <= 0.35:
                hits.append((x, y, z))
                w = buf[off+12:off+16]
                lane = max(range(4), key=lambda k: w[k])
                b_loc = buf[off + 16 + lane]
                rb = struct.unpack_from("<H", buf, bi_ptr + b_loc * 2)[0] if (bi_ptr and b_loc < bi_cnt) else b_loc
                bc[bnames.get(rb, str(rb))] += 1
        if len(hits) >= 10:
            xs=[p[0] for p in hits]; ys=[p[1] for p in hits]; zs=[p[2] for p in hits]
            print(f"  g[{gi:2d}] sh={sh_idx:2d}({sname:22s}) hits={len(hits):4d}/{vc:4d} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] bones={bc.most_common(3)}")

    print("\n=== 2. SKYLINE_HI GEOMS NEAR RIGHT-REAR FUEL DOOR (X>+0.70, Y in [-2.0,-1.0], Z in [+0.20,+0.65]) ===")
    for gi in range(g_cnt):
        go = p5(g_off + gi * 8)
        vb_off = p5(go + 0x18)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5(vb_off + 0x10)
        bi_ptr = p5(go + 0x68); bi_cnt = struct.unpack_from("<H", buf, go + 0x72)[0]
        sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
        sname = sh_map[sh_idx]
        hits = []
        bc = Counter()
        for vi in range(vc):
            off = vd + vi * stride
            x, y, z = struct.unpack_from("<3f", buf, off)
            if x > 0.70 and -2.0 <= y <= -1.0 and 0.20 <= z <= 0.65:
                hits.append((x, y, z))
                w = buf[off+12:off+16]
                lane = max(range(4), key=lambda k: w[k])
                b_loc = buf[off + 16 + lane]
                rb = struct.unpack_from("<H", buf, bi_ptr + b_loc * 2)[0] if (bi_ptr and b_loc < bi_cnt) else b_loc
                bc[bnames.get(rb, str(rb))] += 1
        if len(hits) >= 10:
            xs=[p[0] for p in hits]; ys=[p[1] for p in hits]; zs=[p[2] for p in hits]
            print(f"  g[{gi:2d}] sh={sh_idx:2d}({sname:22s}) hits={len(hits):4d}/{vc:4d} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] bones={bc.most_common(3)}")

def inspect_elegy_fuelcap_and_gloss():
    print("\n=== 3. CHECKING ELEGY_HI ORIGINAL VB 0x340880 (PAINT GLOSS / FUEL CAP?) ===")
    gpu = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    # Check ALL VBs in elegy_hi_gpu0_r34.bin (our PACKED file!) for ANY vertex near fuel cap X > 0.70, Y in [-2.0,-1.0], Z in [0.2, 0.7]!
    r34_gpu = (WORK_ELEGY / "elegy_hi_gpu0_r34.bin").read_bytes()
    pos = 0
    while True:
        idx = r34_gpu.find(b"\x42\x40\x00\x00", pos)
        if idx == -1: break
        if (idx & 0xf) == 0 and idx + 0x80 < len(r34_gpu):
            hdr = struct.unpack_from("<20I", r34_gpu, idx)
            slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
            if len(slots) >= 2 and slots[0][2] == 0x80:
                nv = (slots[1][2]-0x80)//8
                bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", r34_gpu, idx+0x60)
                if sx > 1e-5:
                    print(f"  ACTIVE PACKED VB {idx:#08x}: nv={nv:5d} bbox X=[{bx:+.2f},{bx+16777215*sx:+.2f}] Y=[{by:+.2f},{by+16777215*sy:+.2f}] Z=[{bz:+.2f},{bz+65535*sz:+.2f}]")
        pos = idx + 4

    # Check elegy_hi_gpu0.bin VB 0x340880 slot[12] & slot[1] on clean roof/hood vertices (Z > 0.88)
    goff = 0x340880
    hdr = struct.unpack_from("<20I", gpu, goff)
    slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
    nv = (slots[1][2]-0x80)//8
    bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", gpu, goff+0x60)
    off1 = next(o for i,t,o in slots if i==1)
    off12 = next(o for i,t,o in slots if i==12)
    off3 = next(o for i,t,o in slots if i==3)
    s1_c = Counter(); s12_c = Counter()
    for i in range(nv):
        w0,w1 = struct.unpack_from("<2I", gpu, goff+0x80+i*8)
        z = bz + (w1>>16)*sz
        if z > 0.88:
            s1_c[gpu[goff+off1+i*4:goff+off1+(i+1)*4].hex()] += 1
            s12_c[gpu[goff+off12+i*4:goff+off12+(i+1)*4].hex()] += 1
    print(f"  Elegy roof (Z>0.88) paint s1 top5 : {s1_c.most_common(5)}")
    print(f"  Elegy roof (Z>0.88) paint s12 top5: {s12_c.most_common(5)}")

    # Check elegy_hi_gpu0.bin ORIGINAL for ANY fuel cap bone/VB!
    print("\n=== 4. CHECKING ELEGY_HI ORIGINAL FOR FUEL CAP (X>+0.70, Y in [-2.0,-1.0], Z in [+0.2,+0.7]) ===")
    pos = 0
    while True:
        idx = gpu.find(b"\x42\x40\x00\x00", pos)
        if idx == -1: break
        if (idx & 0xf) == 0 and idx + 0x80 < len(gpu):
            hdr = struct.unpack_from("<20I", gpu, idx)
            slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
            if len(slots) >= 2 and slots[0][2] == 0x80:
                nv = (slots[1][2]-0x80)//8
                bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", gpu, idx+0x60)
                if 1 <= nv <= 200000 and sw in (0,1,2):
                    # Check if small VB specifically around fuel cap!
                    if nv < 500:
                        xs,ys,zs = [],[],[]
                        for i in range(nv):
                            w0,w1 = struct.unpack_from("<2I", gpu, idx+0x80+i*8)
                            a=bx+((w0>>8)&0xffffff)*sx; b=by+(((w1&0xffff)<<8)|(w0&0xff))*sy; c=bz+((w1>>16)&0xffff)*sz
                            x,y,z = (c,b,a) if sw==0 else ((b,c,a) if sw==1 else (a,b,c))
                            xs.append(x); ys.append(y); zs.append(z)
                        if max(xs) > 0.65 and min(ys) < -1.0 and max(zs) > 0.35:
                            print(f"  SMALL VB {idx:#08x} nv={nv} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}]")
        pos = idx + 4

if __name__ == "__main__":
    inspect_r34_front_and_fuelcap()
    inspect_elegy_fuelcap_and_gloss()
