"""v9 edits to pack_r34_into_elegy.py (user on v8: gap between hood and windscreen, gaps at the rear window's
lower corners, trunk see-through, the black arch liner showing past the front arch)."""
from pathlib import Path
p = Path(r"D:\Games\CarWork\pack_r34_into_elegy.py")
s = p.read_text(encoding="utf-8")
def rep(old, new, n=1):
    global s
    assert s.count(old) == n, (s.count(old), old[:80])
    s = s.replace(old, new)

# 1. constants
rep("""ENGINE_DZ = -0.025       # v8""",
"""TRUNK_Y = -1.28          # v9: R34 interior pieces behind this (trunk lining, panel behind the rear seat) stay, as in v6c
ARCH_X = 0.69            # v9: the R34 front arch's inner return is at |x| 0.70..0.72; the GTA 6 arch liners reach 0.88
                         # and showed past the fender lip (user): liner points further out are brought in to here
ENGINE_DZ = -0.025       # v8""")

# 2. arch liners brought inside the R34 arch (rigid on their bone, as the lowered engine)
rep("""    v = list(v); n_low = 0
    for i in range(len(v)):
        if bn[i] in ENGINE_LOWER:
            v[i] = (v[i][0], v[i][1], v[i][2] + ENGINE_DZ)
            a[i] = {k: x for k, x in a[i].items() if k not in (("raw", 6), ("raw", 8), ("raw", 17))}
            n_low += 1""",
"""    v = list(v); n_low = 0; n_arch = 0
    for i in range(len(v)):
        if bn[i] in ENGINE_LOWER:
            v[i] = (v[i][0], v[i][1], v[i][2] + ENGINE_DZ)
            a[i] = {k: x for k, x in a[i].items() if k not in (("raw", 6), ("raw", 8), ("raw", 17))}
            n_low += 1
        elif bn[i] in (2, 3):   # v9: archliner_lf / archliner_rf
            if abs(v[i][0]) > ARCH_X:
                v[i] = (math.copysign(ARCH_X, v[i][0]), v[i][1], v[i][2]); n_arch += 1
            a[i] = {k: x for k, x in a[i].items() if k not in (("raw", 6), ("raw", 8), ("raw", 17))}""")
rep("""{n_low} engine verts {ENGINE_DZ * 100:+.1f} cm")""",
    """{n_low} engine verts {ENGINE_DZ * 100:+.1f} cm, {n_arch} arch liner verts in to |x| {ARCH_X}")""")

# 3. the cabin box: ends at the dash and at the rear seat back
rep("""    def in_cabin(c):   # v8: the GTA 6 interior fills this box; R34 parts inside it go (they poked through it)
        return GTA6_INTERIOR and abs(c[0]) < 0.62 and -1.58 < c[1] < 0.95 and 0.0 < c[2] < INT_CUT_Z   # the R34 pillar trims stay""",
"""    def in_cabin(c):   # v8: the GTA 6 interior fills this box; R34 parts inside it go (they poked through it)
        # v9 (user: gap between hood and windscreen, gaps at the rear window's lower corners, trunk see-through): the box
        # ends at the dash (y 0.70: the cowl and the hood's back edge stay) and at the rear seat back (y -0.95: the rear
        # wheel tubs, the rear window's trim and the trunk lid's front edge stay; the shelf at y -1.0 still goes)
        if not (GTA6_INTERIOR and abs(c[0]) < 0.62 and 0.0 < c[2] < INT_CUT_Z): return False   # the R34 pillar trims stay
        return -0.95 < c[1] < 0.70 or (-1.10 < c[1] <= -0.95 and 0.30 < c[2] < 0.55)""")

# 4. the R34 trunk lining
rep("""    print("  v8 R34 upper interior:", {k: len(v[2]) for k, v in upper_int_g.items()})""",
"""    print("  v8 R34 upper interior:", {k: len(v[2]) for k, v in upper_int_g.items()})
    # v9 (user: the trunk is see-through, it was black inside): the R34 trunk lining and the panel behind the rear seat
    trunk_g = extract_by_group(hi_geoms, lambda g: g["shader"] in INTERIOR_SHADERS,
                               lambda b, c, gi, sh: map_interior(b, c, gi, sh) if c[1] < TRUNK_Y and c[2] <= INT_CUT_Z else None)
    print("  v9 R34 trunk lining:", {k: len(v[2]) for k, v in trunk_g.items()})""")

# HI: door-trim draw: trunk lining before the rear corners (it fits with all three of them)
rep("""        m_ = concat_mesh(concat_mesh(dt_hi, dc_hi), int_hi)
        m_ = add_rear_corners(hi_gpu, 0x56f4a0, 0x7c1f80, m_, WORK_ELEGY / "elegy_hi_gpu0.bin", 0x000000, 0x5f4c10, "HI")
        pack_slot(hi_gpu, 0x56f4a0, 0x7c1f80, m_[0], m_[1], m_[2], m_[3], ATTR_EXT_BLACK_PLASTIC, m_[4],
                  f"HI Door Trim + {len(dc_hi[2])} GTA 6 door-card trim + {len(int_hi[2])} interior pieces + rear corners")""",
"""        tr_hi = simplify_grouped(trunk_g, 10 ** 6, 10 ** 6, lambda k: k[1], INT_ATTR_FN, agg=4)   # v9: as it is
        m_ = concat_mesh(concat_mesh(concat_mesh(dt_hi, dc_hi), int_hi), tr_hi)
        if not mesh_fits(hi_gpu, 0x56f4a0, 0x7c1f80, m_): raise SystemExit("HI door trim draw: the trunk lining does not fit")
        m_ = add_rear_corners(hi_gpu, 0x56f4a0, 0x7c1f80, m_, WORK_ELEGY / "elegy_hi_gpu0.bin", 0x000000, 0x5f4c10, "HI")
        pack_slot(hi_gpu, 0x56f4a0, 0x7c1f80, m_[0], m_[1], m_[2], m_[3], ATTR_EXT_BLACK_PLASTIC, m_[4],
                  f"HI Door Trim + {len(dc_hi[2])} GTA 6 door-card trim + {len(int_hi[2])} interior pieces + {len(tr_hi[2])} trunk lining + rear corners")""")

# MID-1: the rear hubs first (seen through the rims), then the trunk lining if it fits
rep("""        m_ = add_rear_corners(mid_gpu, 0x555b20, 0x7f3e10, m_, WORK_ELEGY / "elegy_mid_gpu0.bin", 0x000000, 0x59c070, "MID-1")
        pack_slot(mid_gpu, 0x555b20, 0x7f3e10, m_[0], m_[1], m_[2], m_[3], ATTR_EXT_BLACK_PLASTIC, m_[4],
                  f"MID-1 Door Trim + {len(dc_m1[2])} GTA 6 door-card trim + {len(int_m1[2])} interior pieces + rear corners")""",
"""        m_ = add_rear_corners(mid_gpu, 0x555b20, 0x7f3e10, m_, WORK_ELEGY / "elegy_mid_gpu0.bin", 0x000000, 0x59c070, "MID-1")
        n_tr = 0
        for tr_t in (450, 350, 250, 180):   # v9: the trunk lining, as much as the room left takes
            tr_m1 = simplify_grouped(trunk_g, tr_t, tr_t + 60, lambda k: k[1], INT_ATTR_FN, agg=5)
            trial = concat_mesh(m_, tr_m1)
            if mesh_fits(mid_gpu, 0x555b20, 0x7f3e10, trial):
                m_ = trial; n_tr = len(tr_m1[2]); break
        pack_slot(mid_gpu, 0x555b20, 0x7f3e10, m_[0], m_[1], m_[2], m_[3], ATTR_EXT_BLACK_PLASTIC, m_[4],
                  f"MID-1 Door Trim + {len(dc_m1[2])} GTA 6 door-card trim + {len(int_m1[2])} interior pieces + rear corners + {n_tr} trunk lining")""")

# manifest header
rep("""(v8 — GTA 6 interior, GTA 6 engine 2.5 cm lower, GTA 6 wheel corners + arch liners, fog lamps as v6c, front plate bar back, no simplifier gaps, Allander tips, wheels x1.12)""",
"""(v9 — v8 + cowl and hood back edge, rear window trim, rear wheel tubs and trunk lining back; front arch liners inside the R34 arch)""")
p.write_text(s, encoding="utf-8")
print("ok")
