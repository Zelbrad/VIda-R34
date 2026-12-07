import sys, struct, numpy as np
sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as P
st = P.stock_lamp_verts(0x767840)
sp, sa = st[0x141]
X = np.c_[sp[:, 0], sp[:, 2], np.ones(len(sp))]
def dec(slot, how):
    out = []
    for a in sa:
        b = a[slot]
        if how == "u16": out.append(struct.unpack("<2H", b))
        elif how == "s16": out.append(struct.unpack("<2h", b))
        elif how == "f16": out.append(struct.unpack("<2e", b))
        elif how == "1010": w = int.from_bytes(b, "little"); out.append(((w & 0xffff), (w >> 16)))
    return np.array(out, dtype=np.float64)
for slot in (3, 4, 14):
    for how in ("u16", "s16", "f16"):
        U = dec(slot, how)
        if not np.all(np.isfinite(U)): print(slot, how, "nonfinite"); continue
        res = []
        for c in range(2):
            coef, r, *_ = np.linalg.lstsq(X, U[:, c], rcond=None)
            pred = X @ coef; ss = ((U[:, c] - U[:, c].mean()) ** 2).sum() or 1
            res.append(1 - ((U[:, c] - pred) ** 2).sum() / ss)
        print(f"slot {slot} {how}: R2 per comp {np.round(res, 4)} range {U.min(0)}..{U.max(0)}")
print("--- slot 3 as 10-10-10-2")
W = np.array([int.from_bytes(a[3], "little") for a in sa])
comp = np.c_[(W & 0x3ff), (W >> 10) & 0x3ff, (W >> 20) & 0x3ff, W >> 30].astype(float)
v = comp[:, :3] / 1023 * 2 - 1
ln = np.linalg.norm(v, axis=1)
print("len mean/std", ln.mean().round(3), ln.std().round(3), "top2 bits", np.unique(comp[:, 3], return_counts=True))
ctr = sp.mean(0); d = sp - ctr; r = np.sqrt(d[:, 0] ** 2 + d[:, 2] ** 2)
for i in range(6):
    print(np.round(d[i], 3), np.round(v[i], 3), np.round(ln[i], 3))
