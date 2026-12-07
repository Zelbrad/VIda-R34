import re, struct, zlib
from collections import Counter, defaultdict
from pathlib import Path

LEVELS_RPF = Path(r"D:\Games\XXX\levels.rpf")
WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")

def scan_elegy_mods():
    print("=== 1. ALL ELEGY_* CHUNKS IN LEVELS.RPF (0x1139000000..0x113b500000) ===")
    start, end = 0x1139000000, 0x113b500000
    zhdr = re.compile(rb"\x78[\x01\x5e\x9c\xda]")
    with LEVELS_RPF.open("rb") as f:
        f.seek(start)
        buf = f.read(end - start)
    pos = 0
    hits = []
    while pos < len(buf):
        m = zhdr.search(buf, pos)
        if not m: break
        s = m.start()
        d = zlib.decompressobj(15)
        try:
            out = d.decompress(buf[s:s+6500000])
            if d.eof and len(out) >= 1024:
                used = min(6500000, len(buf) - s) - len(d.unused_data)
                abs_off = start + s
                is_vb = (out[:4] == b"\x42\x40\x00\x00")
                names = list(dict.fromkeys(w.decode("ascii") for w in re.findall(rb"elegy[A-Za-z0-9_]*", out, re.I)))
                if names or is_vb:
                    hits.append((abs_off, used, len(out), is_vb, names[:3]))
                pos = s + max(1, used)
                continue
        except Exception:
            pass
        pos = s + 1
    # Print elegy mod pairs (CPU with name followed closely by GPU VB)
    for i, (off, src, dst, is_vb, names) in enumerate(hits):
        if names or (i > 0 and hits[i-1][4]) or (i > 1 and hits[i-2][4]):
            tag = "GPU_VB" if is_vb else "CPU   "
            print(f"  {tag} off={off:#012x} src={src:7d} dst={dst:7d} names={names}")

def check_r34_vertex_layout_and_bones():
    print("\n=== 2. SKYLINE_HI.YFT VERTEX LAYOUT & BONE WEIGHTS/INDICES ===")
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
        if nptr:
            bnames[bi] = buf[nptr:buf.find(b"\x00", nptr)].decode("ascii", "replace")

    lod0 = p5(drw + 0x50)
    ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
    m_off = p5(ml_ptr & 0x0fffffff)
    g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff

    # Check g[3] (paint3, stride=52), g[2] (glass, stride=60), g[1] (mesh, stride=68)
    for gi in (3, 4, 5, 7, 8, 2, 47, 1, 22):
        go = p5(g_off + gi * 8)
        vb_off = p5(go + 0x18)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5(vb_off + 0x10)
        # In GTA5 grmGeometryQB: bone_ids ptr is at go+0x60 or +0x68? Let's dump go[0x00..0x90] pointers/u16s!
        if gi in (3, 2, 1):
            print(f"  g[{gi}] go={go:#x} vb={vb_off:#x} stride={stride} vc={vc}:")
            for o in range(0, 0x90, 8):
                q, = struct.unpack_from("<Q", buf, go + o)
                if (q >> 28) == 5 or (q and o >= 0x50):
                    print(f"    go+{o:#04x} = {q:#018x}")
            for o in range(0, 0x48, 8):
                q, = struct.unpack_from("<Q", buf, vb_off + o)
                print(f"    vb+{o:#04x} = {q:#018x}")
            # Print first 3 vertices raw hex
            for vi in range(3):
                raw = buf[vd + vi * stride : vd + (vi + 1) * stride]
                x, y, z = struct.unpack_from("<3f", raw, 0)
                print(f"    v[{vi}] pos=({x:+.3f},{y:+.3f},{z:+.3f}) +12..20={raw[12:20].hex()} +20..32(n)={struct.unpack_from('<3f', raw, 20)} rest={raw[32:].hex()}")

    # Check if bytes +12..16 = blendweights, +16..20 = blendindices across ALL paint3 geoms (g[3..10])!
    print("\n  Checking raw +16 (byte) across paint3 geoms g[3..10] + bone_ids table:")
    for gi in range(3, 11):
        go = p5(g_off + gi * 8)
        vb_off = p5(go + 0x18)
        stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        vd = p5(vb_off + 0x10)
        bi_ptr = p5(go + 0x70) # wait check which offset is bone_ids!
        c16 = Counter(buf[vd + vi * stride + 16] for vi in range(vc))
        c12 = Counter(buf[vd + vi * stride + 12 : vd + vi * stride + 16].hex() for vi in range(vc))
        print(f"    g[{gi}] st={stride} vc={vc} +12(top2)={c12.most_common(2)} +16(top6)={c16.most_common(6)}")

def find_elegy_vb_ib_pairs(name):
    cpu = (WORK_ELEGY / f"{name}_cpu0.bin").read_bytes() + (WORK_ELEGY / f"{name}_cpu1.bin").read_bytes()
    gpu = (WORK_ELEGY / f"{name}_gpu0.bin").read_bytes()
    # Find VB -> IB pairs by looking at cpu structs where a 0x6xxxxxxx VB ptr is near a 0x6xxxxxxx IB ptr
    pairs = {}
    for coff in range(0, len(cpu) - 64, 8):
        v, = struct.unpack_from("<Q", cpu, coff)
        if (v >> 28) == 6:
            goff = v & 0x0fffffff
            if goff < len(gpu) and gpu[goff:goff+4] == b"\x42\x40\x00\x00":
                # Look +-0x40 bytes for another 0x6xxxxxxx that is NOT a VB (it's the meshlet IB!)
                for d in (-32, -24, -16, -8, 8, 16, 24, 32, 40, 48):
                    if 0 <= coff + d <= len(cpu) - 8:
                        v2, = struct.unpack_from("<Q", cpu, coff + d)
                        if (v2 >> 28) == 6:
                            ioff = v2 & 0x0fffffff
                            if ioff != goff and ioff + 16 < len(gpu) and gpu[ioff:ioff+4] != b"\x42\x40\x00\x00":
                                w0, nt, vi = struct.unpack_from("<3I", gpu, ioff)
                                nm = w0 & 0x1ffff
                                if 1 <= nm <= 2000 and 1 <= nt <= 100000 and 3 <= vi <= 100000:
                                    pairs[goff] = (ioff, nm, nt, vi)
                                    break
    print(f"\n=== 3. {name.upper()} HEADLIGHT / LIGHT / GLASS VB->IB PAIRS ===")
    for vb in sorted(pairs):
        ioff, nm, nt, vi = pairs[vb]
        hdr = struct.unpack_from("<20I", gpu, vb)
        slots = sorted([(idx, x & 0xff, (x >> 8) * 2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
        nv = (slots[1][2] - 0x80) // 8
        if vb in (0x7cf260, 0x815db0, 0x6e00b0, 0x767840, 0x74e880, 0x340880, 0x000000,
                  0x80cac0, 0x83d990, 0x82ed90, 0x85d880, 0x76eb00, 0x7dfb50, 0x74d7c0, 0x7ed3f0, 0x3a48b0, 0x5dd840, 0x2b47b0):
            print(f"  VB {vb:#08x} (nv={nv:5d}) -> IB {ioff:#08x} (m={nm:3d}, t={nt:5d}, vi={vi:5d})")

def main():
    scan_elegy_mods()
    check_r34_vertex_layout_and_bones()
    find_elegy_vb_ib_pairs("elegy_hi")
    find_elegy_vb_ib_pairs("elegy_mid")

if __name__ == "__main__":
    main()
