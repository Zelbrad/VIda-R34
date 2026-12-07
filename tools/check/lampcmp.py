import sys, numpy as np
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
for vb, bones in ((0x6e00b0, (0x140, 0x142, 0x144, 0x146, 0x2e, 0x25)), (0x767840, (0x141, 0x143, 0x145, 0x147, 0x2f, 0x26))):
    st = P.stock_lamp_verts(vb)
    for b in bones:
        if b not in st: print(hex(vb), hex(b), "absent"); continue
        sp, sa = st[b]
        mats = {}
        for a in sa: mats[a[1][3]] = mats.get(a[1][3], 0) + 1
        keep = [k for k, a in enumerate(sa) if a[1][3] == 0x17]
        line = f"{vb:#x} bone {b:#05x}: n={len(sa)} mats={ {hex(m): c for m, c in mats.items()} } center={sp.mean(0).round(3)} size={(sp.max(0)-sp.min(0)).round(3)}"
        if keep:
            sk = sp[keep]; ctr = sk.mean(0); best = sa[keep[int(((sk-ctr)**2).sum(1).argmin())]]
            line += " best17=" + " ".join(f"{i}:{best[i].hex()}" for i in sorted(best))
        print(line)
