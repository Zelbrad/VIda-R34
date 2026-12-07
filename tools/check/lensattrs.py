import sys, numpy as np
from collections import Counter
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
st = P.stock_lamp_verts(0x767840)
sp, sa = st[0x141]
ctr = sp.mean(0)
r = np.sqrt((sp[:, 0] - ctr[0]) ** 2 + (sp[:, 2] - ctr[2]) ** 2)
for slot in (1, 3, 4, 12, 13, 14, 15):
    c = Counter(a[slot].hex() for a in sa)
    print(f"slot {slot}: {len(c)} distinct; top {c.most_common(4)}")
# slot 1 / 13 per radius band
for lo, hi in ((0, .02), (.02, .04), (.04, .06), (.06, .08)):
    idx = [i for i in range(len(sa)) if lo <= r[i] < hi]
    print(f"r {lo:.2f}-{hi:.2f}: n={len(idx)} y={sp[idx,1].mean() if idx else 0:.3f} slot1 {Counter(sa[i][1].hex() for i in idx).most_common(2)} slot13 {Counter(sa[i][13].hex() for i in idx).most_common(2)} slot12 {Counter(sa[i][12].hex() for i in idx).most_common(2)}")
w = np.array([1.0, 0.35, 1.0]); k = int((((sp - ctr) * w) ** 2).sum(1).argmin())
print("centre pick:", {s: v.hex() for s, v in sa[k].items()}, "r", r[k].round(3), "y", sp[k,1].round(3))
