"""Per-VB table of a stock Elegy gpu0 (+gpu1 at gpu0's end). Draw k: VB pointer at vb_tab + k*0xa0, IB pointer at ib_tab + k*0x60 (cpu0+cpu1)."""
import struct, sys
from collections import Counter
from pathlib import Path
W = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(r"D:\Games\CarWork\elegy")
name = sys.argv[1] if len(sys.argv) > 1 else "elegy_hi"
cpu = (W / f"{name}_cpu0.bin").read_bytes() + (W / f"{name}_cpu1.bin").read_bytes()
gpu = (W / f"{name}_gpu0.bin").read_bytes()
def p6(c):
    if c < 0 or c + 8 > len(cpu): return None
    v, = struct.unpack_from("<Q", cpu, c)
    return v & 0x0fffffff if v >> 28 == 6 else None
vbp = [(c, p6(c)) for c in range(0, len(cpu) - 8, 8) if p6(c) is not None and p6(c) + 4 <= len(gpu) and gpu[p6(c):p6(c) + 4] == b"\x42\x40\x00\x00"]
vb_tab = vbp[0][0]
n = (vbp[-1][0] - vb_tab) // 0xa0 + 1
def score(c):
    return sum(1 for k in range(n) if p6(c + k * 0x60) is not None and not (p6(c + k * 0x60) + 4 <= len(gpu) and gpu[p6(c + k * 0x60):p6(c + k * 0x60) + 4] == b"\x42\x40\x00\x00"))
ib_tab = max(range(0, vb_tab, 8), key=score)
print(f"{name}: {len(vbp)} VBs in gpu0, {n} draws, vb table {vb_tab:#x}, ib table {ib_tab:#x} (score {score(ib_tab)})")
for k in range(n):
    g = p6(vb_tab + k * 0xa0); ib = p6(ib_tab + k * 0x60)
    if g is None or g + 0x80 > len(gpu) or gpu[g:g + 4] != b"\x42\x40\x00\x00":
        print(f"k{k:2d} VB {g if g is None else hex(g)} (outside gpu0: gpu1) IB {ib if ib is None else hex(ib)}"); continue
    if ib + 12 <= len(gpu):
        w0, nt, vi = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
    else:
        nt = vi = nm = -1  # IB in gpu1
    hdr = struct.unpack_from("<20I", gpu, g)
    slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    bones = Counter(); mats = Counter(); bst = None
    for j, (idx, tag, o) in enumerate(slots):
        st = (slots[j + 1][2] - o) // nv if j + 1 < len(slots) else (8 if idx == 17 else 4)
        if idx == 8:
            bst = st
            for v in range(nv):
                bones[gpu[g + o + v] if st == 1 else struct.unpack_from("<H", gpu, g + o + v * st)[0]] += 1
        if idx == 1:
            for v in range(nv):
                mats[gpu[g + o + v * 4 + 3]] += 1
    bl = ",".join(f"{b:#x}:{c}" for b, c in bones.most_common(7))
    ml = ",".join(f"{m:#04x}:{c}" for m, c in mats.most_common(4))
    print(f"k{k:2d} VB {g:#08x} IB {ib:#08x} v={nv:6d} t={nt:6d} m={nm:4d} vi={vi:6d} bst={bst} slots={[s[0] for s in slots]} bones[{bl}] mats[{ml}]")
