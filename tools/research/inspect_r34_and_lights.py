import struct, os
from collections import Counter, defaultdict
from pathlib import Path

WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")
R34_BASE_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline.yft.sys.bin")
LEVELS_RPF = Path(r"D:\Games\XXX\levels.rpf")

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

def inspect_r34_skeleton_and_geoms(sys_path, label):
    buf = sys_path.read_bytes()
    def p5(off):
        if off is None or off + 8 > len(buf): return None
        v, = struct.unpack_from("<Q", buf, off)
        return (v & 0x0fffffff) if (v >> 28) == 5 else None

    drw = p5(0x30)
    skel = p5(drw + 0x18)
    print(f"\n=== {label} SKELETON & GEOMS ===")
    bone_names = {}
    if skel:
        bones_ptr = p5(skel + 0x20)
        bone_cnt = struct.unpack_from("<H", buf, skel + 0x5E)[0]
        print(f"  skel @ {skel:#x}, bones_ptr={bones_ptr:#x}, bone_cnt={bone_cnt}")
        if bones_ptr and bone_cnt < 300:
            for bi in range(bone_cnt):
                bo = bones_ptr + bi * 0x50
                nptr = p5(bo + 0x38)
                parent_idx, = struct.unpack_from("<h", buf, bo + 0x42)
                btag, = struct.unpack_from("<H", buf, bo + 0x46)
                name = ""
                if nptr:
                    end = buf.find(b"\x00", nptr)
                    name = buf[nptr:end].decode("ascii", "replace")
                bone_names[bi] = (name, parent_idx, btag)
            for bi in range(bone_cnt):
                nm, par, tag = bone_names[bi]
                if any(k in nm.lower() for k in ("door","bonnet","boot","wind","glass","wing","spoiler","headlight","taillight","chassis","bumper","fender","mirror","wheel","misc")):
                    print(f"    bone[{bi:2d}] parent={par:2d} tag={tag:#06x} name={nm}")

    # Shaders
    sg = p5(drw + 0x10)
    sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
    sh_off = sh_ptr & 0x0fffffff
    sh_map = {}
    for si in range(sh_cnt):
        so = p5(sh_off + si * 8)
        u = struct.unpack_from("<8I", buf, so)
        found = [KNOWN_SH[x] for x in u if x in KNOWN_SH]
        sh_map[si] = found[0] if found else f"sh_{si}"

    # Inspect LOD0 geoms + their bone_ids table + vertex blend indices!
    lod0 = p5(drw + 0x50)
    ml_ptr, ml_cnt, _ = struct.unpack_from("<QHH", buf, lod0)
    print(f"  LOD0 models={ml_cnt}")
    for mi in range(ml_cnt):
        m_off = p5((ml_ptr & 0x0fffffff) + mi * 8)
        g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
        g_off = g_ptr & 0x0fffffff
        sm_off = p5(m_off + 0x20)
        b_idx, = struct.unpack_from("<H", buf, m_off + 0x34)
        m_mask, = struct.unpack_from("<B", buf, m_off + 0x36)
        print(f"  Model[{mi}] bone_idx={b_idx} ({bone_names.get(b_idx, ('?',))[0]}) geoms={g_cnt}:")
        for gi in range(g_cnt):
            go = p5(g_off + gi * 8)
            vb_off = p5(go + 0x18)
            ib_off = p5(go + 0x38)
            stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
            vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
            vd = p5(vb_off + 0x10)
            ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]
            sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
            sname = sh_map[sh_idx]
            # Check bone_ids array on grmGeometryQB (offset +0x68 ptr, +0x70 count u16)
            bi_ptr = p5(go + 0x68)
            bi_cnt, = struct.unpack_from("<H", buf, go + 0x70)
            # Also check vertex decl at vb_off + 0x20
            vdecl = p5(vb_off + 0x20)
            vflags, vstride_d = struct.unpack_from("<IB", buf, vdecl) if vdecl else (0, 0)
            # Sample vertex blend indices (if flag bit 2 = blendweights(4B) at +12, bit 3 = blendindices(4B) at +16)
            bones_used = Counter()
            xs, ys, zs = [], [], []
            for vi in range(vc):
                x, y, z = struct.unpack_from("<3f", buf, vd + vi * stride)
                xs.append(x); ys.append(y); zs.append(z)
                if (vflags & 0x0C) == 0x0C:
                    bi0 = buf[vd + vi * stride + 16]
                    if bi_ptr and bi0 < bi_cnt:
                        real_b = struct.unpack_from("<H", buf, bi_ptr + bi0 * 2)[0]
                    else:
                        real_b = bi0
                    bones_used[real_b] += 1
            b_summary = ", ".join(f"{b}({bone_names.get(b,('?',))[0]}):{c}" for b, c in bones_used.most_common(5))
            if sname in ("vehicle_paint3","vehicle_vehglass","vehicle_vehglass_inner","vehicle_lightsemissive","vehicle_lights","vehicle_mesh","vehicle_badges") or label == "SKYLINE_BASE":
                print(f"    g[{gi:2d}] {sname:22s} vc={vc:5d} tc={ic//3:5d} st={stride} vf={vflags:#x} bi_cnt={bi_cnt:2d} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] | {b_summary}")

def inspect_elegy_headlights():
    hi_gpu = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    print("\n=== ELEGY_HI FRONT HEADLIGHT VBs (0x7cf260, 0x815db0, 0x6e00b0) ===")
    for goff in (0x7cf260, 0x815db0, 0x6e00b0):
        hdr = struct.unpack_from("<20I", hi_gpu, goff)
        slots = sorted([(idx, x & 0xff, (x >> 8) * 2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
        nv = (slots[1][2] - 0x80) // 8
        bx, by, bz, sw, sx, sy, sz = struct.unpack_from("<3fI3f", hi_gpu, goff + 0x60)
        print(f"  VB {goff:#08x} nv={nv} slots={[(idx, hex(tag), (slots[k+1][2]-off)//nv if k+1<len(slots) else -1) for k,(idx,tag,off) in enumerate(slots)]}")
        # Sample 5 vertices
        for i in range(0, nv, max(1, nv // 6)):
            w0, w1 = struct.unpack_from("<2I", hi_gpu, goff + 0x80 + i * 8)
            q0 = (w0 >> 8) & 0xffffff; q1 = ((w1 & 0xffff) << 8) | (w0 & 0xff); q2 = (w1 >> 16) & 0xffff
            x, y, z = bx + q0 * sx, by + q1 * sy, bz + q2 * sz
            row = {}
            for k, (idx, tag, soff) in enumerate(slots):
                if idx in (0, 2, 17): continue
                st = (slots[k+1][2] - soff) // nv if k + 1 < len(slots) else 4
                row[idx] = hi_gpu[goff + soff + i * st : goff + soff + (i+1) * st].hex()
            print(f"    v={i:4d} ({x:+.2f},{y:+.2f},{z:+.2f}) {row}")

def find_elegy_mod_chunks_in_rpf():
    # Scan levels.rpf string table / already-dumped index if present
    print("\n=== CHECKING EXISTING DUMPS / LEVELS.RPF FOR ELEGY MOD PARTS ===")
    for p in sorted(Path(r"D:\Games\CarWork").glob("**/*.py")):
        txt = p.read_text("utf-8", "ignore")
        if "elegy_spoiler" in txt or "levels.rpf" in txt:
            pass
    # Quick check of levels.rpf root RPF9/RPF8 or reuse existing dump script
    for p in sorted(Path(r"D:\Games\CarWork").iterdir()):
        print("  CarWork:", p.name)

def main():
    inspect_r34_skeleton_and_geoms(R34_HI_SYS, "SKYLINE_HI")
    inspect_r34_skeleton_and_geoms(R34_BASE_SYS, "SKYLINE_BASE")
    inspect_elegy_headlights()
    find_elegy_mod_chunks_in_rpf()

if __name__ == "__main__":
    main()
