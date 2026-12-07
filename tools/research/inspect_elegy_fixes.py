import struct
from collections import Counter, defaultdict
from pathlib import Path

WORK_ELEGY = Path(r"D:\Games\CarWork\elegy")
R34_HI_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin")
R34_BASE_SYS = Path(r"D:\Games\CarWork\r34\unpacked\skyline.yft.sys.bin")

def parse_vb(gpu, off):
    hdr = struct.unpack_from("<20I", gpu, off)
    slots = sorted([(idx, x & 0xff, (x >> 8) * 2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    if len(slots) < 2 or slots[0][2] != 0x80:
        return None
    nv = (slots[1][2] - 0x80) // 8
    bx, by, bz, sw, sx, sy, sz = struct.unpack_from("<3fI3f", gpu, off + 0x60)
    return nv, slots, (bx, by, bz, sw, sx, sy, sz)

def decode_pos(gpu, off, nv, hdr_p):
    bx, by, bz, sw, sx, sy, sz = hdr_p
    pts = []
    base = off + 0x80
    for i in range(nv):
        w0, w1 = struct.unpack_from("<2I", gpu, base + i * 8)
        q0 = (w0 >> 8) & 0xffffff
        q1 = ((w1 & 0xffff) << 8) | (w0 & 0xff)
        q2 = (w1 >> 16) & 0xffff
        pts.append((bx + q0 * sx, by + q1 * sy, bz + q2 * sz))
    return pts

def get_slot_bytes(gpu, off, nv, slots, target_idx):
    for k, (idx, tag, soff) in enumerate(slots):
        if idx == target_idx:
            st = (slots[k+1][2] - soff) // nv if k + 1 < len(slots) else (8 if idx == 17 else 4)
            return st, gpu[off + soff : off + soff + nv * st]
    return 0, b""

def scan_all_vbs(name, cpu, gpu):
    cpu_vbs = set()
    for coff in range(0, len(cpu) - 8, 8):
        v, = struct.unpack_from("<Q", cpu, coff)
        if (v >> 28) == 6 and (v & 0x0fffffff) < len(gpu):
            goff = v & 0x0fffffff
            if gpu[goff:goff+4] == b"\x42\x40\x00\x00":
                cpu_vbs.add(goff)
    if gpu[:4] == b"\x42\x40\x00\x00":
        cpu_vbs.add(0)

    # Brute scan GPU for any 42 40 00 00 at 16-byte alignment
    raw_vbs = set()
    pos = 0
    while True:
        idx = gpu.find(b"\x42\x40\x00\x00", pos)
        if idx == -1:
            break
        if (idx & 0xf) == 0 and idx + 0x80 < len(gpu):
            info = parse_vb(gpu, idx)
            if info and 1 <= info[0] <= 200000 and info[2][3] in (0, 1, 2):
                raw_vbs.add(idx)
        pos = idx + 4

    missed = raw_vbs - cpu_vbs
    print(f"=== {name}: cpu_vbs={len(cpu_vbs)}, raw_vbs={len(raw_vbs)}, MISSED_BY_CPU_SCAN={len(missed)} ===")
    if missed:
        for m in sorted(missed):
            nv, slots, hp = parse_vb(gpu, m)
            pts = decode_pos(gpu, m, nv, hp)
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; zs = [p[2] for p in pts]
            print(f"  MISSED VB {m:#08x}: nv={nv:5d} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}]")
    return sorted(cpu_vbs | raw_vbs)

def main():
    hi_cpu = (WORK_ELEGY / "elegy_hi_cpu0.bin").read_bytes() + (WORK_ELEGY / "elegy_hi_cpu1.bin").read_bytes()
    hi_gpu = (WORK_ELEGY / "elegy_hi_gpu0.bin").read_bytes()
    hi_vbs = scan_all_vbs("elegy_hi", hi_cpu, hi_gpu)

    mid_cpu = (WORK_ELEGY / "elegy_mid_cpu0.bin").read_bytes() + (WORK_ELEGY / "elegy_mid_cpu1.bin").read_bytes()
    mid_gpu = (WORK_ELEGY / "elegy_mid_gpu0.bin").read_bytes()
    mid_vbs = scan_all_vbs("elegy_mid", mid_cpu, mid_gpu)

    lo_cpu = (WORK_ELEGY / "elegy_lo_cpu0.bin").read_bytes() + (WORK_ELEGY / "elegy_lo_cpu1.bin").read_bytes()
    lo_gpu = (WORK_ELEGY / "elegy_lo_gpu0.bin").read_bytes()
    scan_all_vbs("elegy_lo", lo_cpu, lo_gpu)

    # 1. Inspect ALL bones of elegy_hi across ALL VBs (especially 0x340880, 0x56f4a0, 0x6afa20, 0x000000, 0x4ddc90)
    print("\n=== ELEGY_HI ALL VBs SUMMARY (nv, slot8 stride, bbox, top bones) ===")
    all_bone_boxes = defaultdict(lambda: [1e9,-1e9, 1e9,-1e9, 1e9,-1e9, 0, set()])
    for goff in hi_vbs:
        nv, slots, hp = parse_vb(hi_gpu, goff)
        pts = decode_pos(hi_gpu, goff, nv, hp)
        st8, b8 = get_slot_bytes(hi_gpu, goff, nv, slots, 8)
        st1, b1 = get_slot_bytes(hi_gpu, goff, nv, slots, 1)
        bc = Counter()
        for i in range(nv):
            if st8 == 1: bid = b8[i]
            elif st8 == 2: bid = struct.unpack_from("<H", b8, i*2)[0]
            elif st8 == 8: bid = struct.unpack_from("<H", b8, i*8)[0]
            else: bid = -1
            bc[bid] += 1
            bb = all_bone_boxes[bid]
            x, y, z = pts[i]
            bb[0]=min(bb[0],x); bb[1]=max(bb[1],x)
            bb[2]=min(bb[2],y); bb[3]=max(bb[3],y)
            bb[4]=min(bb[4],z); bb[5]=max(bb[5],z)
            bb[6]+=1; bb[7].add(hex(goff))
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; zs = [p[2] for p in pts]
        top_b = ", ".join(f"{b:#06x}:{c}" for b, c in bc.most_common(6))
        s1_top = Counter(b1[i*st1:(i+1)*st1].hex() for i in range(nv)).most_common(2) if st1 else []
        print(f"  VB {goff:#08x}: nv={nv:5d} st8={st8} X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] s1={s1_top} | bones: {top_b}")

    print("\n=== ELEGY_HI CANDIDATE DOOR / HOOD / TRUNK / SPOILER / WINDOW BONES (in 0x340880, 0x74e880, 0x56f4a0, 0x6afa20) ===")
    for bid, bb in sorted(all_bone_boxes.items(), key=lambda kv: -kv[1][6]):
        if bb[6] >= 150:
            print(f"  bone {bid:#06x}: verts={bb[6]:5d} X=[{bb[0]:+.2f},{bb[1]:+.2f}] Y=[{bb[2]:+.2f},{bb[3]:+.2f}] Z=[{bb[4]:+.2f},{bb[5]:+.2f}] vbs={sorted(bb[7])[:4]}")

    # 2. Detailed inspection of elegy_hi VB 0x74e880 (GLASS)
    print("\n=== ELEGY_HI GLASS VB 0x74e880 ATTRIBUTE BREAKDOWN ===")
    nv, slots, hp = parse_vb(hi_gpu, 0x74e880)
    print("  slots:", [(idx, hex(tag), hex(off), (slots[k+1][2]-off)//nv if k+1<len(slots) else -1) for k,(idx,tag,off) in enumerate(slots)])
    pts = decode_pos(hi_gpu, 0x74e880, nv, hp)
    _, b1 = get_slot_bytes(hi_gpu, 0x74e880, nv, slots, 1)
    _, b12 = get_slot_bytes(hi_gpu, 0x74e880, nv, slots, 12)
    _, b13 = get_slot_bytes(hi_gpu, 0x74e880, nv, slots, 13)
    st3, b3 = get_slot_bytes(hi_gpu, 0x74e880, nv, slots, 3)
    st8, b8 = get_slot_bytes(hi_gpu, 0x74e880, nv, slots, 8)
    # Check unique s1/s12/s13 combos
    combos = defaultdict(list)
    for i in range(nv):
        k = (b1[i*4:(i+1)*4].hex(), b12[i*4:(i+1)*4].hex(), b13[i*4:(i+1)*4].hex(), struct.unpack_from("<H", b8, i*2)[0])
        combos[k].append((pts[i], b3[i*st3:(i+1)*st3].hex()))
    for k, vals in sorted(combos.items(), key=lambda kv: -len(kv[1]))[:20]:
        xs = [p[0] for p,_ in vals]; ys = [p[1] for p,_ in vals]; zs = [p[2] for p,_ in vals]
        print(f"  cnt={len(vals):4d} bone={k[3]:#06x} s1={k[0]} s12={k[1]} s13={k[2]} | X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] s3_ex={vals[len(vals)//2][1]}")

    # Also sample vertices right in the CENTER of windshield (|X|<0.3, Y in [0.4, 0.9], Z in [0.65, 0.85])
    print("  --- Windshield CENTER vertices (|X|<0.25, Y in [0.3, 0.9], Z in [0.65, 0.88]) ---")
    cnt_c = 0
    for i in range(nv):
        x, y, z = pts[i]
        if abs(x) < 0.25 and 0.3 <= y <= 0.9 and 0.65 <= z <= 0.88:
            row = {}
            for idx, tag, off in slots:
                st, bs = get_slot_bytes(hi_gpu, 0x74e880, nv, slots, idx)
                if idx not in (0, 2, 17):
                    row[idx] = bs[i*st:(i+1)*st].hex()
            print(f"    v={i:4d} ({x:+.2f},{y:+.2f},{z:+.2f}) {row}")
            cnt_c += 1
            if cnt_c >= 8: break

    # 3. Detailed inspection of elegy_hi VB 0x767840 (LIGHTS)
    print("\n=== ELEGY_HI LIGHTS VB 0x767840 ATTRIBUTE BREAKDOWN (HEADLIGHTS vs TAILLIGHTS) ===")
    nv, slots, hp = parse_vb(hi_gpu, 0x767840)
    print("  slots:", [(idx, hex(tag), hex(off), (slots[k+1][2]-off)//nv if k+1<len(slots) else -1) for k,(idx,tag,off) in enumerate(slots)])
    pts = decode_pos(hi_gpu, 0x767840, nv, hp)
    _, b1 = get_slot_bytes(hi_gpu, 0x767840, nv, slots, 1)
    _, b12 = get_slot_bytes(hi_gpu, 0x767840, nv, slots, 12)
    _, b13 = get_slot_bytes(hi_gpu, 0x767840, nv, slots, 13)
    st3, b3 = get_slot_bytes(hi_gpu, 0x767840, nv, slots, 3)
    st8, b8 = get_slot_bytes(hi_gpu, 0x767840, nv, slots, 8)
    combos = defaultdict(list)
    for i in range(nv):
        k = (struct.unpack_from("<H", b8, i*2)[0], b1[i*4:(i+1)*4].hex(), b12[i*4:(i+1)*4].hex(), b13[i*4:(i+1)*4].hex())
        combos[k].append((pts[i], b3[i*st3:(i+1)*st3].hex() if st3 else ""))
    for k, vals in sorted(combos.items(), key=lambda kv: -len(kv[1]))[:25]:
        xs = [p[0] for p,_ in vals]; ys = [p[1] for p,_ in vals]; zs = [p[2] for p,_ in vals]
        print(f"  cnt={len(vals):4d} bone={k[0]:#06x} s1={k[1]} s12={k[2]} s13={k[3]} | X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}] s3_ex={vals[len(vals)//2][1]}")

    # 4. Also inspect elegy_mid VBs to see which draw simultaneously vs sub-LODs!
    print("\n=== ELEGY_MID ALL VBs SUMMARY ===")
    for goff in mid_vbs:
        nv, slots, hp = parse_vb(mid_gpu, goff)
        pts = decode_pos(mid_gpu, goff, nv, hp)
        st8, b8 = get_slot_bytes(mid_gpu, goff, nv, slots, 8)
        st1, b1 = get_slot_bytes(mid_gpu, goff, nv, slots, 1)
        bc = Counter()
        for i in range(nv):
            if st8 == 1: bid = b8[i]
            elif st8 == 2: bid = struct.unpack_from("<H", b8, i*2)[0]
            elif st8 == 8: bid = struct.unpack_from("<H", b8, i*8)[0]
            else: bid = -1
            bc[bid] += 1
        top_b = ", ".join(f"{b:#06x}:{c}" for b, c in bc.most_common(5))
        s1_top = Counter(b1[i*st1:(i+1)*st1].hex() for i in range(nv)).most_common(2) if st1 else []
        print(f"  VB {goff:#08x}: nv={nv:5d} st8={st8} s1={s1_top} | bones: {top_b}")

if __name__ == "__main__":
    main()
