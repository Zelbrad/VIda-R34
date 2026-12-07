import struct, sys
c0 = open(sys.argv[1], "rb").read(); N = int(sys.argv[2]); lights = set(int(x) for x in sys.argv[3].split(","))
L = len(c0)
found = []
for i in range(0, L - 12, 8):
    p, cnt, cap = struct.unpack_from("<QHH", c0, i)
    if p >> 28 != 5 or not (4 <= cnt <= 120) or cap < cnt or cap > 256: continue
    off = p & 0x0fffffff
    if off >= L: continue
    for stride in range(0x40, 0x240, 8):
        if off + stride * cnt > L: break
        for f in range(0, stride, 2):
            vals = [struct.unpack_from("<H", c0, off + k * stride + f)[0] for k in range(cnt)]
            if all(v in lights for v in vals) and len(set(vals)) >= min(4, cnt):
                found.append((i, off, cnt, stride, f, vals))
for h in found[:20]:
    i, off, cnt, stride, f, vals = h
    print(f"array ptr at {i:#x} -> {off:#x} count {cnt} stride {stride:#x} bone field +{f:#x}: {vals}")
print(len(found), "candidates")
