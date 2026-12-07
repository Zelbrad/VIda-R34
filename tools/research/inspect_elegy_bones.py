import struct
from collections import defaultdict
from pathlib import Path

out = Path(r"D:\Games\CarWork\elegy")

def inspect_bone_aabbs(name, vb_off, label):
    gpu = (out / f"{name}_gpu0.bin").read_bytes()
    hdr = struct.unpack_from("<20I", gpu, vb_off)
    slots = sorted([(idx, x & 0xff, (x >> 8)*2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    bias = struct.unpack_from("<3f", gpu, vb_off + 0x60)
    swiz, = struct.unpack_from("<I", gpu, vb_off + 0x6c)
    scale = struct.unpack_from("<3f", gpu, vb_off + 0x70)
    b_off = b_st = None
    for k, (idx, tag, off) in enumerate(slots):
        if idx == 8:
            b_off = off
            b_st = (slots[k+1][2] - off) // nv
    by_bone = defaultdict(lambda: [[1e9,1e9,1e9], [-1e9,-1e9,-1e9], 0])
    for i in range(nv):
        pw0, pw1 = struct.unpack_from("<2I", gpu, vb_off + 0x80 + i*8)
        a = scale[0]*(pw0>>8) + bias[0]
        b = scale[1]*(((pw1&0xffff)<<8)|(pw0&0xff)) + bias[1]
        c = scale[2]*(pw1>>16) + bias[2]
        x, y, z = (c,b,a) if swiz==0 else ((b,c,a) if swiz==1 else (a,b,c))
        bid = struct.unpack_from("<H", gpu, vb_off + b_off + i*b_st)[0] if b_st >= 2 else gpu[vb_off + b_off + i*b_st]
        st = by_bone[bid]
        for k, val in enumerate((x, y, z)):
            if val < st[0][k]: st[0][k] = val
            if val > st[1][k]: st[1][k] = val
        st[2] += 1
    print(f"\n=== {name} {label} (VB {vb_off:#08x}, {nv} v) — TOP BONE IDs BY AABB ===")
    for bid, (mn, mx, cnt) in sorted(by_bone.items(), key=lambda kv: -kv[1][2])[:14]:
        print(f"  bone={bid:#06x} ({cnt:5d} v) | X=[{mn[0]:+.2f},{mx[0]:+.2f}] Y=[{mn[1]:+.2f},{mx[1]:+.2f}] Z=[{mn[2]:+.2f},{mx[2]:+.2f}]")

inspect_bone_aabbs("elegy_hi", 0x340880, "PAINT VB1 (26.8k t)")
inspect_bone_aabbs("elegy_hi", 0x4ddc90, "VB3 (11.8k t — why did it Z-fight?)")
inspect_bone_aabbs("elegy_hi", 0x74e880, "GLASS VB9")
inspect_bone_aabbs("elegy_mid", 0x3a48b0, "MID PAINT VB1 (18.7k t)")
inspect_bone_aabbs("elegy_mid", 0x4da140, "MID VB (8.3k t)")
inspect_bone_aabbs("elegy_mid", 0x5dd840, "MID VB (4.0k t)")
