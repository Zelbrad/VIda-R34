import struct, numpy as np
for fn in ("drafter_hi_cpu0_r35.bin", "drafter_mid_cpu0_r35.bin"):
    b = open("D:/Games/CarWork/drafter/" + fn, "rb").read()
    inv = 0xcb90 if "hi" in fn else None
    if inv is None:
        print(fn, "(mid: offsets differ, skipped)"); continue
    out = []
    for bi in (120, 121, 127, 23, 24, 25, 31, 32, 22):
        raw = np.array(struct.unpack_from("<16f", b, inv + bi * 0x40)).reshape(4, 4); M = np.eye(4); M[:, :3] = raw[:, :3]
        out.append((bi, tuple(float(x) for x in np.linalg.inv(M)[3, :3].round(3))))
    print(fn, out)
