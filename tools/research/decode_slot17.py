import struct
from collections import Counter, defaultdict
from pathlib import Path

gpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin").read_bytes()

def parse_vb(off):
    hdr = struct.unpack_from("<20I", gpu, off)
    slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    bx, by, bz, sw, sx, sy, sz = struct.unpack_from("<3fI3f", gpu, off + 0x60)
    return nv, slots, (bx, by, bz, sw, sx, sy, sz), hdr

def decode_pos(off, nv, hp):
    bx, by, bz, sw, sx, sy, sz = hp
    pts = []
    for i in range(nv):
        w0, w1 = struct.unpack_from("<2I", gpu, off + 0x80 + i * 8)
        a = bx + ((w0 >> 8) & 0xffffff) * sx
        b = by + (((w1 & 0xffff) << 8) | (w0 & 0xff)) * sy
        c = bz + ((w1 >> 16) & 0xffff) * sz
        pts.append((c, b, a) if sw == 0 else ((b, c, a) if sw == 1 else (a, b, c)))
    return pts

for name, goff in [
    ("DOOR_PANELS 0x6afa20", 0x6afa20),
    ("PAINT 0x340880", 0x340880),
    ("INTERIOR 0x423d60", 0x423d60),
    ("GLASS 0x74e880", 0x74e880),
    ("DOOR_TRIM 0x56f4a0", 0x56f4a0),
    ("DOOR_CARDS 0x67bc40", 0x67bc40),
]:
    nv, slots, hp, hdr = parse_vb(goff)
    s17_info = [(k, idx, tag, off) for k, (idx, tag, off) in enumerate(slots) if idx == 17]
    if not s17_info:
        print(f"=== {name}: NO slot 17 ===")
        continue
    k17, _, tag17, off17 = s17_info[0]
    st17 = (slots[k17 + 1][2] - off17) // nv if k17 + 1 < len(slots) else 8
    off8 = next(o for i, t, o in slots if i == 8)
    st8 = next((slots[k + 1][2] - o) // nv for k, (i, t, o) in enumerate(slots) if i == 8)
    pts = decode_pos(goff, nv, hp)
    bx, by, bz, sw, sx, sy, sz = hp
    print(f"\n=== {name} (nv={nv}, sw={sw}, s17 tag={tag17:#x} st={st17}B @ +{off17:#x}) ===")
    # Also check header bytes +0x48..+0x60 and +0x7c..+0x80 in case slot 17 has extra params!
    print("  hdr[18..20] (+0x48..+0x50):", [hex(x) for x in hdr[18:20]],
          "hdr+0x50..+0x60:", struct.unpack_from("<4I", gpu, goff + 0x50))
    # Compare slot 0 (pos) vs slot 17 raw words & decoded quant24!
    by_bone = defaultdict(list)
    for i in range(nv):
        b = gpu[goff + off8 + i] if st8 == 1 else struct.unpack_from("<H", gpu, goff + off8 + i * st8)[0]
        p0w0, p0w1 = struct.unpack_from("<2I", gpu, goff + 0x80 + i * 8)
        s17w0, s17w1 = struct.unpack_from("<2I", gpu, goff + off17 + i * 8)
        # Decode s17 as quant24 using the SAME header (bx,by,bz,sw,sx,sy,sz)
        a = bx + ((s17w0 >> 8) & 0xffffff) * sx
        bb = by + (((s17w1 & 0xffff) << 8) | (s17w0 & 0xff)) * sy
        c = bz + ((s17w1 >> 16) & 0xffff) * sz
        p17 = (c, bb, a) if sw == 0 else ((bb, c, a) if sw == 1 else (a, bb, c))
        by_bone[b].append((i, pts[i], p17, p0w0, p0w1, s17w0, s17w1))

    for b, rows in sorted(by_bone.items(), key=lambda kv: -len(kv[1]))[:4]:
        exact_eq = sum(1 for r in rows if r[3] == r[5] and r[4] == r[6])
        diffs = [(r[2][0]-r[1][0], r[2][1]-r[1][1], r[2][2]-r[1][2]) for r in rows]
        xs = [r[2][0] for r in rows]; ys = [r[2][1] for r in rows]; zs = [r[2][2] for r in rows]
        print(f"  bone {b:#06x} (n={len(rows):4d}, exact_eq_pos={exact_eq:4d}):")
        print(f"    pos  bbox X=[{min(r[1][0] for r in rows):+.3f},{max(r[1][0] for r in rows):+.3f}] Y=[{min(r[1][1] for r in rows):+.3f},{max(r[1][1] for r in rows):+.3f}] Z=[{min(r[1][2] for r in rows):+.3f},{max(r[1][2] for r in rows):+.3f}]")
        print(f"    s17  bbox X=[{min(xs):+.3f},{max(xs):+.3f}] Y=[{min(ys):+.3f},{max(ys):+.3f}] Z=[{min(zs):+.3f},{max(zs):+.3f}]")
        for r in rows[:3]:
            print(f"      v={r[0]:4d} pos=({r[1][0]:+.3f},{r[1][1]:+.3f},{r[1][2]:+.3f}) s17_q24=({r[2][0]:+.3f},{r[2][1]:+.3f},{r[2][2]:+.3f}) raw0={r[3]:08x},{r[4]:08x} raw17={r[5]:08x},{r[6]:08x}")
