import struct
from collections import Counter, defaultdict
from pathlib import Path

W = Path(r"D:\Games\CarWork\elegy")
cpu = (W / "elegy_hi_cpu0.bin").read_bytes() + (W / "elegy_hi_cpu1.bin").read_bytes()
gpu = (W / "elegy_hi_gpu0.bin").read_bytes()

def p6(c):
    v, = struct.unpack_from("<Q", cpu, c)
    return v & 0x0fffffff if v >> 28 == 6 else None

vbp = [(c, p6(c)) for c in range(0, len(cpu) - 8, 8)
       if p6(c) is not None and p6(c) + 4 <= len(gpu) and gpu[p6(c):p6(c) + 4] == b"\x42\x40\x00\x00"]
vb_tab = vbp[0][0]
n = (vbp[-1][0] - vb_tab) // 0xa0 + 1
def score(c):
    return sum(1 for k in range(n) if p6(c + k * 0x60) is not None
               and not (p6(c + k * 0x60) + 4 <= len(gpu) and gpu[p6(c + k * 0x60):p6(c + k * 0x60) + 4] == b"\x42\x40\x00\x00"))
ib_tab = max(range(0, vb_tab, 8), key=score)

# Find Elegy skeleton bone names!
ch = cpu.find(b"chassis\x00")
pat = struct.pack("<Q", 0x50000000 | ch)
hit = cpu.find(pat)
bnames = {}
if hit != -1:
    b0 = hit - 0x30
    for bi in range(400):
        bo = b0 + bi * 0x50
        v = struct.unpack_from("<Q", cpu, bo + 0x30)[0]
        if (v >> 28) != 5: break
        no = v & 0x0fffffff
        e = cpu.find(b"\x00", no)
        s = cpu[no:e].decode("ascii", "replace")
        if not s or not all(32 <= ord(ch_) < 127 for ch_ in s): break
        bnames[bi] = s
print(f"elegy_hi: {n} draws, skeleton={len(bnames)} bones (b0={b0:#x})")

print("\n=== ALL Elegy rear lamp bones in skeleton ===")
for bi, nm in sorted(bnames.items()):
    if any(w in nm.lower() for w in ("tail", "brake", "revers", "indic", "plate", "lamp")):
        bo = b0 + bi * 0x50
        tx, ty, tz = struct.unpack_from("<3f", cpu, bo + 0x10)
        par = struct.unpack_from("<h", cpu, bo + 0x46)[0]
        print(f"  [{bi:3d} {bi:#05x}] {nm:24s} par={par:3d} ({bnames.get(par,'?'):16s}) local=({tx:+.3f},{ty:+.3f},{tz:+.3f})")

print("\n=== ALL Elegy HI draws touching rear lamps (Y < -1.95) ===")
for k in range(n):
    g = p6(vb_tab + k * 0xa0); ib = p6(ib_tab + k * 0x60)
    if g is None or g + 0x80 > len(gpu) or gpu[g:g+4] != b"\x42\x40\x00\x00": continue
    hdr = struct.unpack_from("<20I", gpu, g)
    slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    bx, by, bz, _, sx, sy, sz = struct.unpack_from("<3fI3f", gpu, g + 0x60)
    si = {idx: (o, (slots[j+1][2]-o)//nv if j+1<len(slots) else (8 if idx==17 else 4)) for j,(idx,tag,o) in enumerate(slots)}
    bo, bs = si.get(8, (0, 0))
    rear_b = defaultdict(list)
    for i in range(nv):
        pw0, pw1 = struct.unpack_from("<2I", gpu, g + 0x80 + i*8)
        x = bx+((pw0>>8)&0xffffff)*sx; y = by+((pw0&0xff)|((pw1&0xffff)<<8))*sy; z = bz+((pw1>>16)&0xffff)*sz
        if y < -1.95 and 0.12 < z < 0.60 and abs(x) > 0.10:
            b = (gpu[g+bo+i] if bs==1 else struct.unpack_from("<H", gpu, g+bo+i*bs)[0]) if 8 in si else 0
            s1 = gpu[g+si[1][0]+i*4:g+si[1][0]+(i+1)*4].hex() if 1 in si else ""
            s13 = gpu[g+si[13][0]+i*4:g+si[13][0]+(i+1)*4].hex() if 13 in si else ""
            rear_b[b].append((x, y, z, s1, s13))
    if rear_b:
        w0, nt, vi = struct.unpack_from("<3I", gpu, ib) if (ib and ib+12<=len(gpu)) else (0,-1,-1)
        nm = w0 & 0x1ffff
        lamp_bs = {b: lst for b, lst in rear_b.items() if any(w in bnames.get(b,"").lower() for w in ("tail","brake","revers","indic","light","lamp")) or g >= 0x6e0000}
        if lamp_bs:
            print(f"\n  k{k:2d} VB={g:#08x} IB={ib:#08x} v={nv:5d} t={nt:5d} m={nm:3d} slots={list(si.keys())}")
            for b, lst in sorted(lamp_bs.items()):
                xs=[p[0] for p in lst]; ys=[p[1] for p in lst]; zs=[p[2] for p in lst]
                s1c=Counter(p[3] for p in lst).most_common(3)
                s13c=Counter(p[4] for p in lst).most_common(2)
                bn = bnames.get(b, "?")
                print(f"    bone {b:#05x} ({bn:22s}) n={len(lst):4d} X[{min(xs):+.2f},{max(xs):+.2f}] Y[{min(ys):+.2f},{max(ys):+.2f}] Z[{min(zs):+.2f},{max(zs):+.2f}] s1={s1c} s13={s13c}")
