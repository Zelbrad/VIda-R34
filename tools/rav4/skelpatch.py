import sys, struct
import paths
import numpy as np
from miami_car_importer.zft.skeleton import Skeleton
DEF, INV = 0xdbc0, 0x13c80


def patch(path, virt, c0, targets):
    """targets: {bone name: world position}. Bone record, default and inverse-bind move together; the inverse binds
    of every bone under a moved one follow, so geometry bound to them stays where it is."""
    d = open(path, 'rb').read(); buf = bytearray(d[:c0]); sk = Skeleton(d, virt)
    N = len(sk.bones); par = [(-1 if b.parent is None else b.parent) for b in sk.bones]
    def rd(base, i):
        raw = np.array(struct.unpack_from('<16f', buf, base + i * 0x40), np.float64).reshape(4, 4)
        M = np.eye(4); M[:, :3] = raw[:, :3]; return M, raw[:, 3].copy()
    def wr(base, i, M, w):
        o = M.copy(); o[:, 3] = w; struct.pack_into('<16f', buf, base + i * 0x40, *map(float, o.reshape(16)))
    def world(i):
        return np.eye(4) if i < 0 else np.linalg.inv(rd(INV, i)[0])
    kids = {i: [c for c in range(N) if par[c] == i] for i in range(N)}
    for name, tw in targets.items():
        bi = sk[name].index
        Mp = world(par[bi])
        t_loc = (np.asarray(tw, float) - Mp[3, :3]) @ np.linalg.inv(Mp[:3, :3])
        struct.pack_into('<3f', buf, sk[name].offset + 0x10, *map(float, t_loc))
        M, w = rd(DEF, bi); M[3, :3] = t_loc; wr(DEF, bi, M, w)
        todo = [bi]
        while todo:
            i = todo.pop()
            Ml, _ = rd(DEF, i); _, wi = rd(INV, i)
            wr(INV, i, np.linalg.inv(Ml @ world(par[i])), wi)
            todo.extend(kids[i])
        got = world(bi)[3, :3]
        assert np.allclose(got, tw, atol=2e-3), (name, got, tw)
    # world-space copies (the game's attach/light tables): every bone whose world position changed is rewritten there
    old = {i: np.asarray(sk.world(sk.bones[i].name)[1]) for i in range(N)}
    F = np.frombuffer(bytes(buf), '<f4')
    rows = np.arange(0, len(F) - 3, 4)          # 16-byte aligned rows
    R3 = F[rows[:, None] + np.arange(3)]
    nrep = 0
    for i in range(N):
        new = world(i)[3, :3]
        if np.allclose(new, old[i], atol=1e-4): continue
        hit = np.where(np.all(np.abs(R3 - old[i].astype(np.float32)) < 2e-4, axis=1))[0]
        for h in hit:
            o = int(rows[h]) * 4
            if o < 0x110 + N * 0x50 or DEF <= o < INV + N * 0x40: continue   # records / default / inverse arrays: done above
            struct.pack_into('<3f', buf, o, *map(float, new)); nrep += 1
    print('   world copies rewritten:', nrep)
    return bytes(buf)


if __name__ == '__main__':
    from build import load_rav4, rav4_groups, BNAME, EXH_DY
    import build
    G = rav4_groups(load_rav4())
    T = {'plate_r': (0.006, -2.200, 0.405), 'plate_f': (0.0, 2.307, 0.018)}
    # light bones stay where the Allander has them: moving them drags the lamp geometry bound to them in game
    for n in ('exhaust', 'exhaust_2'):
        p = build._sk.world(n)[1]; T[n] = (p[0], p[1] + EXH_DY, p[2])
    for n in sorted(T): print(n, np.round(build._sk.world(n)[1], 3), '->', np.round(T[n], 3))
    o = str(paths.OUT / 'car') + '/'
    for f, v, c0, name in ((str(paths.DONOR / 'allander_hi.zft'), 470208, 458752, 'allander_hi'), (str(paths.DONOR / 'allander_mid.zft'), 528384, 524288, 'allander_mid'),
                           (str(paths.DONOR / 'allander.zft'), 813600, 786432, 'allander')):
        b = patch(f, v, c0, T)
        open(o + f'{name}_cpu0_rav4.bin', 'wb').write(b); print(name, len(b))
