r"""gpu0 layout of a stock car part: every draw's VB and IB byte ranges, and the cpu0 descriptor words
that could hold counts/sizes. Usage: py -3 layout.py <dir> <name>   e.g. D:\Games\CarWork\elegy elegy_hi"""
import struct, sys
from pathlib import Path
W = Path(sys.argv[1]); name = sys.argv[2]
cpu0 = (W / f"{name}_cpu0.bin").read_bytes()
cpu1p = W / f"{name}_cpu1.bin"
cpu = cpu0 + (cpu1p.read_bytes() if cpu1p.exists() else b"")
gpu = (W / f"{name}_gpu0.bin").read_bytes()
def p6(c):
    if c < 0 or c + 8 > len(cpu): return None
    v, = struct.unpack_from("<Q", cpu, c)
    return v & 0x0fffffff if v >> 28 == 6 else None
isvb = lambda g: g is not None and g + 4 <= len(gpu) and gpu[g:g+4] == b"\x42\x40\x00\x00"
vbp = [(c, p6(c)) for c in range(0, len(cpu) - 8, 8) if isvb(p6(c))]
vb_tab = vbp[0][0]; n = (vbp[-1][0] - vb_tab) // 0xa0 + 1
def score(c):
    return sum(1 for k in range(n) if p6(c + k*0x60) is not None and not isvb(p6(c + k*0x60)))
ib_tab = max(range(0, vb_tab, 8), key=score)
print(f"{name}: gpu0 {len(gpu):#x} B, cpu0 {len(cpu0):#x}, {n} draws, vb table {vb_tab:#x}, ib table {ib_tab:#x}")
ranges = []
for k in range(n):
    g = p6(vb_tab + k*0xa0); ib = p6(ib_tab + k*0x60)
    if not isvb(g): print(f"k{k:2d} VB outside gpu0"); continue
    hdr = struct.unpack_from("<20I", gpu, g)
    slots = sorted([(i, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[1])
    nv = (slots[1][1] - 0x80) // 8
    last_i, last_o = slots[-1]
    vb_end = g + last_o + nv * (8 if last_i == 17 else 4)
    if ib is not None and ib + 12 <= len(gpu):
        w0, nt, vi = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
        ib_end = ib + 12 + nm*16 + nt*4 + vi*2
    else: nt = vi = nm = -1; ib_end = None
    vbd = cpu[vb_tab + k*0xa0: vb_tab + k*0xa0 + 0xa0]
    ibd = cpu[ib_tab + k*0x60: ib_tab + k*0x60 + 0x60]
    ranges.append((g, vb_end, f"k{k} VB")); 
    if ib_end: ranges.append((ib, ib_end, f"k{k} IB"))
    print(f"k{k:2d} VB {g:#08x}..{vb_end:#08x} ({vb_end-g:8d} B) nv={nv:6d} | IB {ib:#08x}..{(ib_end or 0):#08x} ({(ib_end or ib)-ib:8d} B) nm={nm} nt={nt} vi={vi}")
    if '-v' in sys.argv:
        print("     vbdesc", " ".join(f"{w:08x}" for w in struct.unpack_from("<40I", vbd)))
        print("     ibdesc", " ".join(f"{w:08x}" for w in struct.unpack_from("<24I", ibd)))
ranges.sort()
used = 0; prev = 0; gaps = []
for a, b, t in ranges:
    if a > prev: gaps.append((prev, a))
    if a < prev: print("OVERLAP", t, hex(a), hex(prev))
    used += b - a; prev = max(prev, b)
gaps.append((prev, len(gpu)))
print(f"used by draws {used} B of {len(gpu)}; gaps total {sum(b-a for a,b in gaps)} B; biggest gaps", sorted(((b-a, hex(a)) for a,b in gaps), reverse=True)[:6])
