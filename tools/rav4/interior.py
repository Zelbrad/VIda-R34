"""RAV4 interior on the Allander pages: dash, console, headliner, pillars, floor, rear seats go into the stock 'interior'
draws; front seats, steering wheel and door cards go into the draw that holds the stock seats/wheel/door cards."""
import sys
import paths
from lod_build import *

I_BONE = BID['interior']
B_WHEEL = BID['steeringwheel']
B_SEAT_L, B_SEAT_R = BID['seat_base_lf'], BID['seat_base_rf']
DCARD = [BID[n] for n in ('doorcard_dside_f', 'doorcard_pside_f', 'doorcard_dside_r', 'doorcard_pside_r')]
SEAT_ALL = {BID[n] for n in BID if n.startswith(('seat_back', 'seat_base'))}
DROP_BULK = {I_BONE, BID['shifter_head'], BID['sunvisor_l'], BID['sunvisor_r']}
DROP_INNER = SEAT_ALL | {B_WHEEL} | set(DCARD)

INT_CFG = {
    'hi':   dict(ws=5, small=[6, 7, 8], bulkA=25, bulkB=26, emis=34),
    'mid0': dict(ws=4, small=[6], bulkA=23, bulkB=24, emis=None),
    'mid1': dict(ws=34, small=[37], bulkA=53, bulkB=54, emis=None),
}

# fraction of a draw's triangle budget each role may take
FRAC_WS = {'wheel': .22, 'seat_l': .22, 'seat_r': .22, 'dcard': .085}   # dcard: per door
FRAC_B = {'dash': .65, 'console': .10, 'roof': .25}
FRAC_A = {'floor': .28, 'trunk': .14, 'seatr': .32, 'ptrim': .26}


def ROOF_Z(c):
    # the RAV4 roof skin over this point (top-down), or no limit
    if HM['z'] is None: return 9.0
    cc = HM['cell']; i, j = int(np.floor(c[0] / cc)), int(np.floor(c[1] / cc))
    t = max((HM['z'].get((i + a, j + b), -9) for a in (-1, 0, 1) for b in (-1, 0, 1)))
    return t if t > -9 else 9.0


def interior_groups(geoms):
    """RAV4 interior triangles by role: keys (role, bone)."""
    def fn(b, c, gi, sh, nz):
        if b.startswith(('hub_', 'wheel')): return None
        if b == 'steeringwheel': return ('wheel', B_WHEEL)
        if b in DOOR:
            x, y, z = c
            return ('dcard', DOOR[b]) if (abs(x) < 0.80 and (z <= 0.62 or in_cabin(c))) else None
        if not in_cabin(c): return None
        if is_roof_skin(c, nz) or c[2] > ROOF_Z(c) - 0.015: return None
        x, y, z = c
        if b == 'misc_a':
            if y > -0.8: return ('seat_l', B_SEAT_L) if x < 0 else ('seat_r', B_SEAT_R)
            return ('seatr', I_BONE)
        if b == 'misc_d':
            if y > 0.28: return ('dash', I_BONE)
            if z >= 0.35: return ('console', I_BONE)
            return ('floor', I_BONE)
        if b == 'bodyshell': return ('roof', I_BONE)
        if b == 'chassis': return ('trunk', I_BONE) if y < -1.05 else ('ptrim', I_BONE)
        return ('ptrim', I_BONE)
    G = alib.extract_nz(geoms, lambda g: g['shader'] in ('vehicle_mesh', 'vehicle_badges'), fn)
    E = pk.extract_by_group(geoms, lambda g: g['shader'] in ('vehicle_dash_emissive',) or (g['shader'] == 'vehicle_lightsemissive' and g['gi'] == 42),
                            lambda b, c, gi, sh: ('emis', I_BONE))
    G = dict(G)
    G.update(E)
    return G


def shift_group(grp, d):
    v, n, t = grp
    return ([(a + d[0], b + d[1], c + d[2]) for a, b, c in v], n, t)


def center(verts):
    P = np.asarray(verts)
    return (P.min(0) + P.max(0)) / 2


def int_recipes(stock, tab, ic):
    vbA, vbB, vbW = tab[ic['bulkA']]['vb'], tab[ic['bulkB']]['vb'], tab[ic['ws']]['vb']
    rB = lambda mask: recipe(stock, vbB, bones=[I_BONE], mask_fn=mask)
    anyB = recipe(stock, vbB, bones=[I_BONE]) or recipe(stock, vbB)
    anyA = recipe(stock, vbA, bones=[I_BONE]) or recipe(stock, vbA)
    R = {}
    R['dash'] = rB(lambda P: (P[:, 1] > 0.6) & (P[:, 2] > 0.45)) or anyB
    R['console'] = rB(lambda P: (abs(P[:, 0]) < 0.2) & (P[:, 1] > -0.1) & (P[:, 1] < 0.5) & (P[:, 2] > 0.15)) or R['dash']
    R['roof'] = rB(lambda P: P[:, 2] > 1.0) or anyB
    rA = lambda mask: recipe(stock, vbA, bones=[I_BONE], mask_fn=mask)
    R['ptrim'] = rA(lambda P: (abs(P[:, 0]) > 0.55) & (P[:, 2] > 0.4) & (P[:, 2] < 1.0)) or anyA
    R['seatr'] = rA(lambda P: (P[:, 1] < -0.9) & (P[:, 1] > -1.6) & (P[:, 2] > 0.15) & (P[:, 2] < 0.8) & (abs(P[:, 0]) < 0.6)) or anyA
    R['floor'] = recipe(stock, vbA, bones=[I_BONE], mask_fn=lambda P: P[:, 2] < 0.12) or anyA
    R['trunk'] = recipe(stock, vbA, bones=[I_BONE], mask_fn=lambda P: P[:, 1] < -1.4) or R['floor']
    R['wheel'] = recipe(stock, vbW, bones=[B_WHEEL]) or recipe(stock, vbW)
    R['seat'] = recipe(stock, vbW, bones=[BID['seat_back_lf']]) or recipe(stock, vbW, bones=list(SEAT_ALL)) or recipe(stock, vbW)
    R['dcard'] = recipe(stock, vbW, bones=DCARD) or recipe(stock, vbW)
    if ic.get('emis') is not None:
        vbE = tab[ic['emis']]['vb']
        R['emis'] = recipe(stock, vbE, bones=[I_BONE]) or recipe(stock, vbE)
    return R


def fit_roles(gpu, label, vb, ib, kept, groups, key_to_attrs, fracs, default, **kw):
    """Like fit_mixed, but each group is capped to its fraction of the triangle budget that is left after the kept part."""
    cap_nv, cap_nt, cap_nm, cap_vi = caps(gpu, vb, ib)
    t = max(40, cap_nt - len(kept[2]) - 6)
    v = max(40, cap_nv - len(kept[0]) - 6)
    for _ in range(30):
        capd = {k: max(12, int(fracs[k[0]] * t)) for k in groups if k[0] in fracs}
        new = pk.simplify_grouped(groups, t, v, lambda k: k[1], key_to_attrs, cap_tris=capd, **kw) \
            if groups and any(len(g[2]) for g in groups.values()) else empty_mesh()
        m = concat(kept, new)
        if len(m[0]) <= cap_nv and len(m[2]) <= cap_nt and pk.mesh_fits(gpu, vb, ib, m):
            pk.pack_slot(gpu, vb, ib, m[0], m[1], m[2], m[3], default, m[4], f"{label} kept {len(kept[2])} + new {len(new[2])}")
            return m
        log(f'   {label}: try t={t} v={v} -> verts {len(m[0])}/{cap_nv} tris {len(m[2])}/{cap_nt}')
        nn_t, nn_v = max(1, len(new[2])), max(1, len(new[0]))
        f = min(0.93, (cap_nt - len(kept[2]) - 6) / nn_t * 0.96, (cap_nv - len(kept[0]) - 6) / nn_v * 0.96)
        t = max(40, int(t * f)); v = max(40, int(v * f))
    raise SystemExit(f'{label}: does not fit')


def build_interior(name, GI, gpu, stock, tab):
    cfg, ic = CFG[name], INT_CFG[name]
    D = lambda gi: (tab[gi]['vb'], tab[gi]['ib'])
    R = int_recipes(stock, tab, ic)
    log(f'== {name} interior: recipes', {k: (v is not None) for k, v in R.items()})
    for gi in ic['small']:
        collapse_one(gpu, D(gi)[0])
    # steering wheel: move the RAV4 wheel onto the Allander wheel's centre so that it turns about the right axis
    vbW, ibW = D(ic['ws'])
    wk = [k for k in GI if k[0] == 'wheel']
    hostW = stock_part(stock, vbW, ibW, lambda b3, P3, m3: b3[0] == B_WHEEL)
    G = {k: v for k, v in GI.items() if k[0] in ('seat_l', 'seat_r', 'dcard', 'wheel')}
    if wk and hostW[0]:
        d = np.asarray(center(hostW[0])) - np.asarray(center(G[wk[0]][0]))
        G[wk[0]] = shift_group(G[wk[0]], d)
        log('   wheel shift', np.round(d, 3))
    attr_ws = lambda k: R['wheel'] if k[0] == 'wheel' else (R['dcard'] if k[0] == 'dcard' else R['seat'])
    fit_roles(gpu, f'{name} wheel/seats/cards', vbW, ibW, empty_mesh(), G, attr_ws, FRAC_WS, R['seat'], agg=3, crease_deg=40.0)
    # bulk A: engine bay etc. stay, the stock 'interior' triangles go; RAV4 floor and trunk trim
    vbA, ibA = D(ic['bulkA'])
    def keepA(b3, P3, m3):
        if b3[0] in DROP_BULK or BNAME.get(b3[0], '') in ('bonnet_mesh', 'boot_mesh', 'mirror_mount', 'mirror') or 'light' in BNAME.get(b3[0], ''): return False
        c = np.mean(P3, axis=0)
        if b3[0] == B_CHASSIS and c[2] > 0.45 and c[1] > 0.5: return False   # stock cowl / bay top: above the RAV4 hood line
        return not above_body(P3)
    kept = stock_part(stock, vbA, ibA, keepA)
    GA = {k: v for k, v in GI.items() if k[0] in ('floor', 'trunk', 'seatr', 'ptrim')}
    fit_roles(gpu, f'{name} bulkA', vbA, ibA, kept, GA, lambda k: R[k[0]], FRAC_A, R['floor'], agg=4, crease_deg=40.0)
    # bulk B: dash, console, headliner, pillars, rear seats
    vbB, ibB = D(ic['bulkB'])
    kept = empty_mesh()
    GB = {k: v for k, v in GI.items() if k[0] in ('dash', 'console', 'roof')}
    fit_roles(gpu, f'{name} bulkB', vbB, ibB, kept, GB, lambda k: R[k[0]], FRAC_B, R['dash'], agg=4, crease_deg=40.0)
    # instrument cluster / dash lights
    if ic.get('emis') is not None:
        vbE, ibE = D(ic['emis'])
        kept = empty_mesh()
        GE = {k: v for k, v in GI.items() if k[0] == 'emis'}
        fit_roles(gpu, f'{name} dashlights', vbE, ibE, kept, GE, lambda k: R['emis'], {'emis': 1.0}, R['emis'], agg=3, keep_border=False)
    return gpu


if __name__ == '__main__':
    import time
    t0 = time.time()
    geoms = load_rav4()
    GI = interior_groups(geoms)
    for k, v in sorted(GI.items(), key=lambda kv: -len(kv[1][2])):
        log(k, len(v[2]))
