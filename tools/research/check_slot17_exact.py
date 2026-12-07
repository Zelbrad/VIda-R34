import struct
import numpy as np
from collections import Counter, defaultdict
from pathlib import Path

for fname, vbs in [
    ("elegy_hi_gpu0.bin",  [0x340880, 0x4ddc90, 0x000000, 0x423d60, 0x74e880, 0x6e00b0, 0x767840, 0x6afa20, 0x56f4a0, 0x67bc40]),
    ("elegy_mid_gpu0.bin", [0x3a48b0, 0x4da140, 0x000000, 0x45d6d0, 0x74d7c0, 0x652010, 0x555b20, 0x69f350,
                            0x5dd840, 0x619850, 0x2b47b0, 0x67b090, 0x7ed3f0, 0x7a5ac0, 0x727720, 0x77d9e0]),
]:
    gpu = (Path(r"D:\Games\CarWork\elegy") / fname).read_bytes()
    print(f"\n================ {fname} ================")
    for goff in vbs:
        hdr = struct.unpack_from("<20I", gpu, goff)
        slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
        nv = (slots[1][2] - 0x80) // 8
        off17 = next((o for i, t, o in slots if i == 17), None)
        if off17 is None:
            print(f"  VB {goff:#08x}: NO slot 17")
            continue
        off8 = next(o for i, t, o in slots if i == 8)
        st8 = next((slots[k + 1][2] - o) // nv for k, (i, t, o) in enumerate(slots) if i == 8)
        bx, by, bz, sw, sx, sy, sz = struct.unpack_from("<3fI3f", gpu, goff + 0x60)

        by_b = defaultdict(list)
        for i in range(nv):
            b = gpu[goff + off8 + i] if st8 == 1 else struct.unpack_from("<H", gpu, goff + off8 + i * st8)[0]
            u0, u1, u2, u3 = struct.unpack_from("<4H", gpu, goff + off17 + i * 8)
            w0, w1 = struct.unpack_from("<2I", gpu, goff + 0x80 + i * 8)
            a = bx + ((w0 >> 8) & 0xffffff) * sx
            bb = by + (((w1 & 0xffff) << 8) | (w0 & 0xff)) * sy
            c = bz + ((w1 >> 16) & 0xffff) * sz
            pos = (c, bb, a) if sw == 0 else ((bb, c, a) if sw == 1 else (a, bb, c))
            by_b[b].append((pos, u0, u1, u2, u3))

        summary = []
        for b, rows in sorted(by_b.items(), key=lambda kv: -len(kv[1])):
            if b in (0x06, 0x0b, 0x17, 0x43, 0x44, 0x4c, 0x4e, 0x4f, 0x57, 0x8b, 0xab, 0x14c, 0x14d, 0x14e, 0x14f, 0x140, 0x141):
                c0 = Counter(r[1] for r in rows).most_common(2)
                summary.append(f"b={b:#x}->u0={[hex(x) for x,_ in c0]}")
        print(f"  VB {goff:#08x} (nv={nv:5d}): " + ", ".join(summary))

        # On elegy_hi 0x6afa20 (doors), 0x340880 (bonnet/boot), 0x423d60 (steering), 0x74e880 (windows), check linear fit!
        if fname == "elegy_hi_gpu0.bin" and goff in (0x6afa20, 0x340880, 0x423d60, 0x74e880):
            for b in (0x43, 0x4e, 0x0b, 0x17, 0xab, 0x4c, 0x57, 0x14e):
                if b not in by_b: continue
                rows = by_b[b]
                P = np.array([r[0] for r in rows], dtype=np.float64)
                U = np.array([[r[2], r[3], r[4]] for r in rows], dtype=np.float64) / 65535.0
                # Fit U = [P, 1] @ M
                X = np.hstack([P, np.ones((len(P), 1))])
                M, _, _, _ = np.linalg.lstsq(X, U, rcond=None)
                err = np.abs(X @ M - U).max()
                c0 = Counter(r[1] for r in rows).most_common(3)
                print(f"    FIT bone {b:#06x} u0={[(hex(k),v) for k,v in c0]} max_lin_err={err:.5f} | Umin={U.min(0).round(3)} Umax={U.max(0).round(3)}")
                if err < 0.01:
                    print(f"      M (rows=x,y,z,1; cols=u1,u2,u3): {np.round(M, 3).tolist()}")
