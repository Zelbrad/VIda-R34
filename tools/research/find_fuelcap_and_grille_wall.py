import re, struct, zlib
from collections import Counter
from pathlib import Path

WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")
LEVELS_RPF = Path(r"D:\Games\XXX\levels.rpf")

def p5(buf, off):
    if off is None or off + 8 > len(buf): return None
    v, = struct.unpack_from("<Q", buf, off)
    return (v & 0x0fffffff) if (v >> 28) == 5 else None

def check_center_grille_tris():
    print("=== 1. RAYCAST AT DEAD-CENTER OF UPPER GRILLE (X=0, Z=0.23) & LOWER INTAKE (X=0, Z=0.04) ===")
    buf = R34_HI_SYS.read_bytes()
    drw = p5(buf, 0x30)
    lod0 = p5(buf, drw + 0x50)
    ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
    m_off = p5(buf, ml_ptr & 0x0fffffff)
    g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff
    sm_off = p5(buf, m_off + 0x20)

    def tri_hits_xz(p0, p1, p2, tx, tz):
        # 2D point-in-triangle in (X, Z) plane
        def sign(ax, az, bx, bz, cx, cz):
            return (ax - cx)*(bz - cz) - (bx - cx)*(az - cz)
        d1 = sign(tx, tz, p0[0], p0[2], p1[0], p1[2])
        d2 = sign(tx, tz, p1[0], p1[2], p2[0], p2[2])
        d3 = sign(tx, tz, p2[0], p2[2], p0[0], p0[2])
        has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
        has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
        return not (has_neg and has_pos)

    for probe_name, tx, tz in [("UPPER_GRILLE(0.10, 0.23)", 0.10, 0.23), ("LOWER_INTERCOOLER(0.0, 0.04)", 0.0, 0.04),
                               ("LEFT_SIDE_INLET(-0.58, 0.02)", -0.58, 0.02), ("FOG_LIGHT(-0.58, 0.12)", -0.58, 0.12)]:
        print(f"  RAW SKYLINE_HI hits at {probe_name}:")
        for gi in range(g_cnt):
            go = p5(buf, g_off + gi * 8)
            vb_off = p5(buf, go + 0x18); ib_off = p5(buf, go + 0x38)
            stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
            vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
            vd = p5(buf, vb_off + 0x10); ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]; id_ = p5(buf, ib_off + 0x10)
            sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
            vs = [struct.unpack_from("<3f", buf, vd + vi * stride) for vi in range(vc)]
            ys = []
            for ti in range(ic // 3):
                i0, i1, i2 = struct.unpack_from("<3H", buf, id_ + ti * 6)
                p0, p1, p2 = vs[i0], vs[i1], vs[i2]
                if max(p0[1], p1[1], p2[1]) > 1.70 and tri_hits_xz(p0, p1, p2, tx, tz):
                    ys.append((p0[1] + p1[1] + p2[1]) / 3.0)
            if ys:
                print(f"    g[{gi:2d}] sh={sh_idx:2d}: {len(ys)} tris at Y=[{min(ys):+.3f}..{max(ys):+.3f}]")

    # Now raycast our PACKED elegy_hi_gpu0_r34.bin PAINT VB 0x340880 at the SAME points (transformed)!
    gpu = (WORK_ELEGY / "elegy_hi_gpu0_r34.bin").read_bytes()
    hdr = struct.unpack_from("<20I", gpu, 0x340880)
    slots = sorted([(i, x&0xff, (x>>8)*2) for i,x in enumerate(hdr[:18]) if x], key=lambda t:t[2])
    nv = (slots[1][2]-0x80)//8
    bx,by,bz,sw,sx,sy,sz = struct.unpack_from("<3fI3f", gpu, 0x340880+0x60)
    ppts = [(bx+((struct.unpack_from("<2I",gpu,0x340880+0x80+i*8)[0]>>8)&0xffffff)*sx,
             by+(((struct.unpack_from("<2I",gpu,0x340880+0x80+i*8)[1]&0xffff)<<8)|(struct.unpack_from("<2I",gpu,0x340880+0x80+i*8)[0]&0xff))*sy,
             bz+((struct.unpack_from("<2I",gpu,0x340880+0x80+i*8)[1]>>16)&0xffff)*sz) for i in range(nv)]
    w0, nt, vi = struct.unpack_from("<3I", gpu, 0x70ef50)
    nm = w0 & 0x1ffff
    m_base = 0x70ef50 + 12; pt_base = m_base + nm*16; vi_base = pt_base + nt*4
    tris = []
    for t in range(nt):
        pk, = struct.unpack_from("<I", gpu, pt_base + t*4)
        if pk == 0: continue
        i0,i1,i2 = pk&0x7f, (pk>>7)&0x7f, (pk>>14)&0x7f
        mid = (pk>>21)&0x7ff
        m0,m1 = struct.unpack_from("<2I", gpu, m_base + mid*16)
        bvi = ((m0<<2)&0x10000)|(m1&0xffff)
        v0,v1,v2 = [struct.unpack_from("<H", gpu, vi_base+(bvi+loc)*2)[0] for loc in (i0,i1,i2)]
        tris.append((ppts[v0], ppts[v1], ppts[v2]))
    for probe_name, tx, tz in [("PACKED PAINT UPPER_GRILLE", 0.10*1.015, 0.23*0.985+0.025),
                               ("PACKED PAINT LOWER_INTERCOOLER", 0.0, 0.04*0.985+0.025),
                               ("PACKED PAINT LEFT_SIDE_INLET", -0.58*1.015, 0.02*0.985+0.025)]:
        ys = [(p0[1]+p1[1]+p2[1])/3.0 for p0,p1,p2 in tris if max(p0[1],p1[1],p2[1]) > 1.80 and tri_hits_xz(p0,p1,p2,tx,tz)]
        print(f"  {probe_name:32s}: {len(ys)} tris at Y={[round(y,3) for y in ys[:6]]}")

def check_fuelcap_origin():
    print("\n=== 2. CHECKING FUEL CAP IN LEVELS.RPF (any elegy chunks NOT starting with 42 40 00 00, or outside mod list!) ===")
    start, end = 0x1139c00000, 0x113ac00000
    zhdr = re.compile(rb"\x78[\x01\x5e\x9c\xda]")
    with LEVELS_RPF.open("rb") as f:
        f.seek(start); buf = f.read(end - start)
    pos = 0
    cur_name = None
    unpatched = []
    patched_offs = set()
    for l in Path(r"D:\Games\CarWork\ganado\patches.txt").read_text("utf-8").splitlines():
        if l.strip() and not l.startswith("#"):
            patched_offs.add(int(l.split("\t")[1], 16))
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
                if has_vb and abs_off not in patched_offs:
                    unpatched.append((abs_off, len(out), out[:4].hex(), cur_name))
                elif not has_vb:
                    names = list(dict.fromkeys(w.decode("ascii") for w in re.findall(rb"elegy[A-Za-z0-9_]*", out, re.I)))
                    if names: cur_name = names[0]
                pos = s + max(1, used)
                continue
        except Exception:
            pass
        pos = s + 1
    print(f"  Unpatched chunks containing 42 40 00 00 in 0x1139c0..0x113ac0: {len(unpatched)}")
    for u in unpatched[:20]:
        print("   ", hex(u[0]), u[1], u[2], u[3])

    # ALSO check SKYLINE_HI raw g[3] + g[4] right around the fuel door (X > 0.80, Y in [-1.75, -1.15], Z in [0.30, 0.65])!
    # Wait: check BOTH X > 0 (right side) AND X < 0 (left side)!!
    print("\n=== 3. CHECKING ELEGY_HI ORIGINAL VB 0x4ddc90 / 0x000000 / 0x340880 FOR FUEL_CAP BONE ===")
    # Check victory.log for any VICTORY_RPF_PATCH lines!
    for logp in sorted(Path(r"D:\Games\VIdaL9").glob("*.log")):
        txt = logp.read_text("utf-8", "ignore")
        hits = [l for l in txt.splitlines() if "RPF_PATCH" in l]
        if hits:
            print(f"  {logp.name}: {len(hits)} RPF_PATCH lines (last 5):")
            for l in hits[-5:]: print("   ", l[:140])

    # Check if there is a separate 'fuel_cap' / 'elegy_fuel' chunk ANYWHERE near elegy OR if elegy_hi has a VB that was NOT collapsed!
    orig_hi_gpu = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    orig_hi_cpu = (WORK_ELEGY / "elegy_hi_cpu0.bin").read_bytes() + (WORK_ELEGY / "elegy_hi_cpu1.bin").read_bytes()
    # Find 'fuel_cap' offset in orig_hi_cpu and print surrounding bone index!
    fc_idx = orig_hi_cpu.find(b"fuel_cap\x00")
    print(f"  'fuel_cap' in elegy_hi_cpu @ {fc_idx:#x}")
    # Also check ALL unique 4-byte headers of 0x6xxxxxxx pointers in elegy_hi_cpu!
    hdrs = Counter()
    for coff in range(0, len(orig_hi_cpu) - 8, 8):
        v, = struct.unpack_from("<Q", orig_hi_cpu, coff)
        if (v >> 28) == 6 and (v & 0x0fffffff) + 16 < len(orig_hi_gpu):
            g = v & 0x0fffffff
            hdrs[orig_hi_gpu[g:g+4].hex()] += 1
    print(f"  All 0x6xxxxxxx GPU target 4-byte headers in elegy_hi: {hdrs.most_common(10)}")

if __name__ == "__main__":
    check_center_grille_tris()
    check_fuelcap_origin()
