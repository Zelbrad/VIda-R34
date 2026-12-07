"""Stock vs packed meshlet headers of the HI door draw (VB 0x6afa20, IB 0x7e4570): m0..m3 per meshlet + bones per meshlet."""
import struct, sys
from collections import Counter
from pathlib import Path
def dump(path, vb, ib, n=12):
    gpu = Path(path).read_bytes()
    hdr = struct.unpack_from("<20I", gpu, vb)
    slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    st = {idx: (o, (slots[j + 1][2] - o) // nv if j + 1 < len(slots) else 4) for j, (idx, tag, o) in enumerate(slots)}
    bo, bs = st[8]
    bone = lambda v: gpu[vb + bo + v] if bs == 1 else struct.unpack_from("<H", gpu, vb + bo + v * bs)[0]
    w0, nt, vi = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
    print(f"== {Path(path).name}  hdr w0={w0:#x} nm_cap={nm} nt_cap={nt} vi_cap={vi}")
    mb = ib + 12; vib = mb + nm * 16 + nt * 4
    multi = 0
    for m in range(nm):
        m0, m1, m2, m3 = struct.unpack_from("<4I", gpu, mb + m * 16)
        nvm = (m0 & 0x7f) + 1; bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
        bones = Counter(bone(struct.unpack_from("<H", gpu, vib + (bvi + k) * 2)[0]) for k in range(nvm))
        if len(bones) > 1: multi += 1
        if m < n:
            hi = m0 >> 16
            print(f"  m{m:3d} nv={nvm:3d} nt={((m0>>7)&0x7f)+1:3d} m0hi={hi:#06x} m2={m2:#010x} m3={m3:#010x} bones={dict(bones)}")
    print(f"  meshlets with >1 bone: {multi}/{nm}")
dump(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin", 0x6afa20, 0x7e4570)
dump(r"D:\Games\CarWork\elegy\elegy_hi_gpu0_r34.bin", 0x6afa20, 0x7e4570)
