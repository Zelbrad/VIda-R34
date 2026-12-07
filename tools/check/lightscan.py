import struct, sys
from collections import Counter
b = open(sys.argv[1], "rb").read()
pats = {"-Y": struct.pack("<3f", 0.0, -1.0, 0.0), "+Y": struct.pack("<3f", 0.0, 1.0, 0.0)}
for k, p in pats.items():
    offs = []; i = b.find(p)
    while i != -1:
        offs.append(i); i = b.find(p, i + 4)
    d = Counter(offs[j + 1] - offs[j] for j in range(len(offs) - 1))
    print(k, len(offs), "first", [hex(o) for o in offs[:12]], "strides", d.most_common(4))
