import re, struct, zlib
from collections import Counter, defaultdict
from pathlib import Path

WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
LEVELS_RPF = Path(r"D:\Games\XXX\levels.rpf")

def parse_vb(gpu, off):
    hdr = struct.unpack_from("<20I", gpu, off)
    slots = sorted([(idx, x & 0xff, (x >> 8) * 2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    return nv, slots

def find_all_vb_ib(name):
    cpu0 = (WORK_ELEGY / f"{name}_cpu0.bin").read_bytes()
    cpu1 = (WORK_ELEGY / f"{name}_cpu1.bin").read_bytes()
    gpu = (WORK_ELEGY / f"{name}_gpu0.bin").read_bytes()
    cpu = cpu0 + cpu1
    # Collect all 0x6xxxxxxx pointers in cpu in order
    ptrs = []
    for coff in range(0, len(cpu) - 8, 8):
        v, = struct.unpack_from("<Q", cpu, coff)
        if (v >> 28) == 6:
            goff = v & 0x0fffffff
            if goff < len(gpu):
                is_vb = (gpu[goff:goff+4] == b"\x42\x40\x00\x00")
                ptrs.append((coff, goff, is_vb))
    # Pair each VB with nearest subsequent IB pointer within 0x100 bytes in cpu
    pairs = {}
    for i, (coff, goff, is_vb) in enumerate(ptrs):
        if not is_vb or goff in pairs: continue
        for j in range(max(0, i-4), min(len(ptrs), i+6)):
            c2, g2, is_vb2 = ptrs[j]
            if not is_vb2 and abs(c2 - coff) <= 0x100 and g2 + 16 < len(gpu):
                w0, nt, vi = struct.unpack_from("<3I", gpu, g2)
                nm = w0 & 0x1ffff
                nv, _ = parse_vb(gpu, goff)
                if 1 <= nm <= 2000 and 1 <= nt <= 120000 and 3 <= vi <= 120000 and g2 + 12 + nm*16 + nt*4 + vi*2 <= len(gpu):
                    pairs[goff] = (g2, nm, nt, vi, nv)
                    break
    print(f"=== {name.upper()} ALL VB->IB PAIRS (found {len(pairs)}) ===")
    for vb in sorted(pairs):
        ib, nm, nt, vi, nv = pairs[vb]
        if vb in (0x000000, 0x2b47b0, 0x340880, 0x3a48b0, 0x5dd840, 0x6e00b0, 0x713590, 0x7d15a0,
                  0x74e880, 0x74d7c0, 0x7ed3f0, 0x767840, 0x76eb00, 0x7dfb50,
                  0x7cf260, 0x815db0, 0x80cac0, 0x83d990, 0x82ed90, 0x85d880, 0x6afa20, 0x56f4a0, 0x555b20, 0x652010):
            print(f"  VB {vb:#08x} (nv={nv:5d}) -> IB {ib:#08x} (m={nm:3d}, t={nt:5d}, vi={vi:5d})")

def check_door_paint_vb():
    gpu = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    print("\n=== ELEGY_HI: ALL BONES IN VB 0x340880 (PAINT) & VB 0x56f4a0 & VB 0x6afa20 ===")
    for goff in (0x340880, 0x56f4a0, 0x6afa20):
        nv, slots = parse_vb(gpu, goff)
        st8 = next((slots[k+1][2]-off)//nv for k,(idx,tag,off) in enumerate(slots) if idx==8)
        off8 = next(off for idx,tag,off in slots if idx==8)
        bc = Counter()
        for i in range(nv):
            if st8 == 1: b = gpu[goff + off8 + i]
            elif st8 == 2: b = struct.unpack_from("<H", gpu, goff + off8 + i*2)[0]
            else: b = struct.unpack_from("<H", gpu, goff + off8 + i*8)[0]
            bc[b] += 1
        print(f"  VB {goff:#08x} (nv={nv}, st8={st8}): total_bones={len(bc)} -> " +
              ", ".join(f"{b:#06x}:{c}" for b, c in bc.most_common(25)))

    # Also check ALL bones in VB 0x6e00b0 (light bulbs/reflectors) with their s1, s12, s13, bbox!
    print("\n=== ELEGY_HI VB 0x6e00b0 (EMISSIVE LIGHT BULBS/REFLECTORS) BY BONE ===")
    goff = 0x6e00b0
    nv, slots = parse_vb(gpu, goff)
    bx, by, bz, sw, sx, sy, sz = struct.unpack_from("<3fI3f", gpu, goff + 0x60)
    off8 = next(off for idx,tag,off in slots if idx==8)
    off1 = next(off for idx,tag,off in slots if idx==1)
    off12 = next(off for idx,tag,off in slots if idx==12)
    off13 = next(off for idx,tag,off in slots if idx==13)
    by_b = defaultdict(list)
    for i in range(nv):
        w0, w1 = struct.unpack_from("<2I", gpu, goff + 0x80 + i*8)
        x = bx + ((w0 >> 8) & 0xffffff)*sx
        y = by + (((w1 & 0xffff)<<8)|(w0 & 0xff))*sy
        z = bz + ((w1 >> 16) & 0xffff)*sz
        b = struct.unpack_from("<H", gpu, goff + off8 + i*2)[0]
        s1 = gpu[goff+off1+i*4:goff+off1+(i+1)*4].hex()
        s12 = gpu[goff+off12+i*4:goff+off12+(i+1)*4].hex()
        s13 = gpu[goff+off13+i*4:goff+off13+(i+1)*4].hex()
        by_b[b].append((x, y, z, s1, s12, s13))
    for b, rows in sorted(by_b.items(), key=lambda kv: -len(kv[1])):
        xs=[r[0] for r in rows]; ys=[r[1] for r in rows]; zs=[r[2] for r in rows]
        c1 = Counter(r[3] for r in rows).most_common(1)[0][0]
        c12 = Counter(r[4] for r in rows).most_common(1)[0][0]
        c13 = Counter(r[5] for r in rows).most_common(1)[0][0]
        print(f"  bone {b:#06x}: n={len(rows):3d} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] s1={c1} s12={c12} s13={c13}")

def list_elegy_mod_groups():
    print("\n=== ELEGY MOD PART NAMES IN LEVELS.RPF ===")
    start, end = 0x1139c40000, 0x113ab90000
    zhdr = re.compile(rb"\x78[\x01\x5e\x9c\xda]")
    with LEVELS_RPF.open("rb") as f:
        f.seek(start)
        buf = f.read(end - start)
    pos = 0
    cur_name = None
    mod_gpus = defaultdict(list)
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
                if out[:4] == b"\x42\x40\x00\x00":
                    if cur_name:
                        mod_gpus[cur_name].append((abs_off, len(out)))
                else:
                    names = list(dict.fromkeys(w.decode("ascii") for w in re.findall(rb"elegy_[A-Za-z0-9_]+", out, re.I)))
                    if names:
                        # Pick shortest base name (strip _hi/_mid)
                        base = min(names, key=len)
                        base = re.sub(r"_(hi|mid|lo)$", "", base)
                        cur_name = base
                    else:
                        cur_name = None
                pos = s + max(1, used)
                continue
        except Exception:
            pass
        pos = s + 1
    print(f"  Total distinct elegy_* mod parts: {len(mod_gpus)}, total GPU chunks: {sum(len(v) for v in mod_gpus.values())}")
    for nm in sorted(mod_gpus):
        tot = sum(sz for _, sz in mod_gpus[nm])
        print(f"    {nm:42s}: {len(mod_gpus[nm])} GPU chunks ({tot:7d} B)")

if __name__ == "__main__":
    find_all_vb_ib("elegy_hi")
    find_all_vb_ib("elegy_mid")
    check_door_paint_vb()
    list_elegy_mod_groups()
