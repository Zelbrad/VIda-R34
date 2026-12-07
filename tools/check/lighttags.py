import struct, sys
c0 = open(sys.argv[1], "rb").read(); idxs = [int(x) for x in sys.argv[2].split(",")]
tags = {}
for bi in idxs:
    w, = struct.unpack_from("<I", c0, 0x110 + bi * 0x50 + 0x48)
    tags[w >> 16] = bi
print("tags", {hex(t): b for t, b in tags.items()})
L = len(c0); found = []
for i in range(0, L - 12, 8):
    p, cnt, cap = struct.unpack_from("<QHH", c0, i)
    if p >> 28 != 5 or not (3 <= cnt <= 120) or cap < cnt or cap > 256: continue
    off = p & 0x0fffffff
    if off >= L: continue
    for stride in range(0x30, 0x240, 4):
        if off + stride * cnt > L: break
        for f in range(0, stride, 2):
            vals = [struct.unpack_from("<H", c0, off + k * stride + f)[0] for k in range(cnt)]
            if all(v in tags for v in vals):
                found.append((i, off, cnt, stride, f, [tags[v] for v in vals]))
for h in found[:12]:
    print(f"array ptr at {h[0]:#x} -> {h[1]:#x} count {h[2]} stride {h[3]:#x} tag field +{h[4]:#x}: bones {h[5]}")
print(len(found), "candidates")
