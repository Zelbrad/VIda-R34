import struct, zlib
from collections import Counter
from pathlib import Path

LEVELS_RPF = Path(r"D:\Games\XXX\levels.rpf")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")
WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")

def inspect_second_gpu_chunks():
    print("=== 1. INSPECTING UNPATCHED ELEGY SECOND GPU CHUNKS IN LEVELS.RPF ===")
    with LEVELS_RPF.open("rb") as f:
        for name, off in [("elegy_hi_gpu1", 0x113a372b90), ("elegy_mid_gpu1", 0x113a7e1690),
                          ("elegy_bonnet_02_hi_gpu1", 0x1139d4a9a0), ("elegy_diffuser_14_gpu1", 0x1139ee75f0),
                          ("elegy_roof_sml_09_gpu1", 0x113a9029f0)]:
            f.seek(off)
            d = zlib.decompressobj(15)
            out = d.decompress(f.read(200000))
            vbs = []
            pos = 0
            while True:
                idx = out.find(b"\x42\x40\x00\x00", pos)
                if idx == -1: break
                if (idx & 0xf) == 0 and idx + 0x80 < len(out):
                    hdr = struct.unpack_from("<20I", out, idx)
                    slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
                    if len(slots) >= 2 and slots[0][2] == 0x80:
                        nv = (slots[1][2]-0x80)//8
                        bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", out, idx+0x60)
                        if 1 <= nv <= 200000 and sw in (0,1,2):
                            xs,ys,zs = [],[],[]
                            for i in range(nv):
                                w0,w1 = struct.unpack_from("<2I", out, idx+0x80+i*8)
                                a=bx+((w0>>8)&0xffffff)*sx; b=by+(((w1&0xffff)<<8)|(w0&0xff))*sy; c=bz+((w1>>16)&0xffff)*sz
                                x,y,z = (c,b,a) if sw==0 else ((b,c,a) if sw==1 else (a,b,c))
                                xs.append(x); ys.append(y); zs.append(z)
                            vbs.append((hex(idx), nv, f"X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}]"))
                pos = idx + 4
            print(f"  {name:26s} off={off:#012x} len={len(out):6d}: {len(vbs)} VBs -> {vbs}")

def inspect_front_geoms():
    print("\n=== 2. SKYLINE_HI DETAILED FRONT-END & BADGE GEOMS ===")
    buf = R34_HI_SYS.read_bytes()
    def p5(off):
        if off is None or off + 8 > len(buf): return None
        v, = struct.unpack_from("<Q", buf, off)
        return (v & 0x0fffffff) if (v >> 28) == 5 else None
    drw = p5(0x30)
    skel = p5(drw + 0x18); bp = p5(skel + 0x20); bc = struct.unpack_from("<H", buf, skel + 0x5E)[0]
    bnames = {bi: (buf[p5(bp+bi*0x50+0x38):buf.find(b"\x00", p5(bp+bi*0x50+0x38))].decode("ascii","replace") if p5(bp+bi*0x50+0x38) else str(bi)) for bi in range(bc)}
    lod0 = p5(drw + 0x50); ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
    m_off = p5(ml_ptr & 0x0fffffff); g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff; sm_off = p5(m_off + 0x20)

    for gi in (1, 12, 14, 17, 19, 20, 21, 24, 25, 26, 27, 29, 31, 49):
        go = p5(g_off + gi * 8)
        vb_off = p5(go + 0x18); ib_off = p5(go + 0x38)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5(vb_off + 0x10); ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]
        bi_ptr = p5(go + 0x68); bi_cnt = struct.unpack_from("<H", buf, go + 0x72)[0]
        sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
        by_b = {}
        for vi in range(vc):
            off = vd + vi * stride
            x, y, z = struct.unpack_from("<3f", buf, off)
            w = buf[off+12:off+16]; lane = max(range(4), key=lambda k: w[k])
            bl = buf[off + 16 + lane]
            rb = struct.unpack_from("<H", buf, bi_ptr + bl * 2)[0] if (bi_ptr and bl < bi_cnt) else bl
            bn = bnames.get(rb, str(rb))
            if bn not in by_b: by_b[bn] = [0, 1e9,-1e9, 1e9,-1e9, 1e9,-1e9]
            s = by_b[bn]; s[0]+=1; s[1]=min(s[1],x); s[2]=max(s[2],x); s[3]=min(s[3],y); s[4]=max(s[4],y); s[5]=min(s[5],z); s[6]=max(s[6],z)
        print(f"  g[{gi:2d}] sh={sh_idx:2d} vc={vc:4d} tc={ic//3:4d}:")
        for bn, s in sorted(by_b.items(), key=lambda kv: -kv[1][0])[:4]:
            print(f"    bone={bn:14s} n={s[0]:4d} X=[{s[1]:+.2f},{s[2]:+.2f}] Y=[{s[3]:+.2f},{s[4]:+.2f}] Z=[{s[5]:+.2f},{s[6]:+.2f}]")

def inspect_elegy_gray_and_gloss():
    print("\n=== 3. ELEGY_HI GRAY MATERIALS IN VB 0x4ddc90 & PAINT GLOSS s12 IN VB 0x340880 ===")
    gpu = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    # Check VB 0x340880 slot[12] byte 0 distribution
    hdr = struct.unpack_from("<20I", gpu, 0x340880)
    slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
    nv = (slots[1][2]-0x80)//8
    off12 = next(o for i,t,o in slots if i==12)
    off1  = next(o for i,t,o in slots if i==1)
    b0 = Counter(gpu[0x340880+off12+i*4] for i in range(nv) if gpu[0x340880+off1+i*4+3]==0)
    print(f"  VB 0x340880 paint s12[0] min={min(b0):#x} max={max(b0):#x} top8={[(hex(k),v) for k,v in b0.most_common(8)]}")
    # Check VB 0x4ddc90 mat=0x1e, 0x12, 0x07, 0x05, 0x0a, 0x90 (find medium gray metallic/plastic for air inlets/intercooler!)
    hdr = struct.unpack_from("<20I", gpu, 0x4ddc90)
    slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
    nv = (slots[1][2]-0x80)//8
    bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", gpu, 0x4ddc90+0x60)
    off1 = next(o for i,t,o in slots if i==1)
    off8 = next(o for i,t,o in slots if i==8)
    for m in (0x05, 0x07, 0x0a, 0x12, 0x1e, 0x69, 0x8b, 0x90):
        xs,ys,zs = [],[],[]
        bs = Counter()
        ex = None
        for i in range(nv):
            if gpu[0x4ddc90+off1+i*4+3] == m:
                w0,w1 = struct.unpack_from("<2I", gpu, 0x4ddc90+0x80+i*8)
                xs.append(bx+((w0>>8)&0xffffff)*sx); ys.append(by+(((w1&0xffff)<<8)|(w0&0xff))*sy); zs.append(bz+((w1>>16)&0xffff)*sz)
                bs[struct.unpack_from("<H", gpu, 0x4ddc90+off8+i*2)[0]] += 1
                if ex is None:
                    ex = {idx: gpu[0x4ddc90+soff+i*((slots[k+1][2]-soff)//nv if k+1<len(slots) else 4):0x4ddc90+soff+(i+1)*((slots[k+1][2]-soff)//nv if k+1<len(slots) else 4)].hex() for k,(idx,tag,soff) in enumerate(slots) if idx not in (0,2,17)}
        if xs:
            print(f"  0x4ddc90 mat={m:#04x} n={len(xs):4d} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] bones={[hex(b) for b,_ in bs.most_common(3)]} ex={ex}")

if __name__ == "__main__":
    inspect_second_gpu_chunks()
    inspect_front_geoms()
    inspect_elegy_gray_and_gloss()
