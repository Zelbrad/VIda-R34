"""Scan every VB of the stock elegy_hi gpu0: per (VB, bone) AABB and vertex count, to find which bones the doors, hood and boot really use."""
import struct, sys
from collections import defaultdict
from pathlib import Path
name = sys.argv[1] if len(sys.argv) > 1 else "elegy_hi_gpu0"
gpu = Path(rf"D:\Games\CarWork\elegy\{name}.bin").read_bytes()
vbs = []
pos = 0
while True:
    i = gpu.find(b"\x42\x40\x00\x00", pos)
    if i == -1: break
    if i & 0xf == 0 and i + 0x80 < len(gpu):
        hdr = struct.unpack_from("<20I", gpu, i)
        slots = sorted([(k, x & 0xff, (x >> 8) * 2) for k, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
        if len(slots) >= 2 and slots[0][2] == 0x80:
            nv = (slots[1][2] - 0x80) // 8
            swz = struct.unpack_from("<I", gpu, i + 0x6c)[0]
            if 1 <= nv <= 200000 and swz in (0, 1, 2):
                vbs.append((i, nv, slots))
    pos = i + 4
agg = defaultdict(lambda: [[9, 9, 9], [-9, -9, -9], 0, set()])
for off, nv, slots in vbs:
    bias = struct.unpack_from("<3f", gpu, off + 0x60); swz, = struct.unpack_from("<I", gpu, off + 0x6c); sc = struct.unpack_from("<3f", gpu, off + 0x70)
    b_off = b_st = None
    for k, (idx, tag, o) in enumerate(slots):
        if idx == 8:
            b_off = o; b_st = (slots[k + 1][2] - o) // nv if k + 1 < len(slots) else 1
    for v in range(nv):
        pw0, pw1 = struct.unpack_from("<2I", gpu, off + 0x80 + v * 8)
        a = sc[0] * (pw0 >> 8) + bias[0]; b = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
        x, y, z = (c, b, a) if swz == 0 else ((b, c, a) if swz == 1 else (a, b, c))
        if b_off is None: bid = -1
        elif b_st == 1: bid = gpu[off + b_off + v]
        else: bid = struct.unpack_from("<H", gpu, off + b_off + v * b_st)[0]
        st = agg[bid]
        for k, val in enumerate((x, y, z)):
            st[0][k] = min(st[0][k], val); st[1][k] = max(st[1][k], val)
        st[2] += 1; st[3].add(off)
print(f"{name}: {len(vbs)} VBs")
for bid, (mn, mx, cnt, offs) in sorted(agg.items()):
    side = abs(mn[0]) > 0.6 or abs(mx[0]) > 0.6
    door_zone = mn[1] < 0.7 and mx[1] > -0.9 and (min(abs(mn[0]), abs(mx[0])) > 0.5)
    tag = " <- door zone" if door_zone else ""
    print(f"bone {bid:#06x} {cnt:6d}v X[{mn[0]:+.2f},{mx[0]:+.2f}] Y[{mn[1]:+.2f},{mx[1]:+.2f}] Z[{mn[2]:+.2f},{mx[2]:+.2f}] VBs {sorted(hex(o) for o in offs)}{tag}")
