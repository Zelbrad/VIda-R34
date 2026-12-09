import sys, struct, math, time, json
from pathlib import Path
from collections import defaultdict, Counter
import numpy as np
import paths
import pk, alib
from alib import *
from miami_car_importer.zft.skeleton import Skeleton
import drawtab

DY, DZ = -0.098, 0.32
Y_OUT = 0.12   # RAV4 arches sit 12 cm behind its own hubs: the body goes forward after classification
W = paths.WORK

# ---------------------------------------------------------------- bones of the host (Allander)
_sk = Skeleton(open(paths.DONOR / 'allander_hi.zft', 'rb').read(), 470208)
BID = {b.name: b.index for b in _sk.bones}
BNAME = {b.index: b.name for b in _sk.bones}
DOOR = {'door_dside_f': BID['door_dside_f'], 'door_pside_f': BID['door_pside_f'],
        'door_dside_r': BID['door_dside_r'], 'door_pside_r': BID['door_pside_r']}
B_BODY, B_BONNET, B_BOOT, B_CHASSIS = BID['bodyshell'], BID['bonnet_mesh'], BID['boot_mesh'], BID['chassis']
pk.CELL_BONES = frozenset(list(DOOR.values()) + [B_BONNET, B_BOOT])
EXC_INNER = set(DOOR.values()) | {BID[n] for n in BID if n.startswith('mirror')}
BODY_BONES = {BID[n] for n in ('chassis', 'boot_mesh', 'bumper_f', 'bumper_r', 'bodyshell', 'bonnet_mesh', 'wing_lf', 'wing_rf',
                               'sill_l', 'sill_r', 'archliner_lf', 'archliner_rf', 'headlightcase_lf', 'headlightcase_rf')}
INNER_DROP = {BID[n] for n in BID if n.startswith(('seat_back', 'seat_base', 'doorcard', 'wiper'))} | {BID['steeringwheel']}
KEEP_LAMP = {BID[n] for n in BID if any(k in n for k in ('doorlight', 'interiorlight', 'bootlight', 'int_fixlight'))}

# RAV4 light/glass bone -> Allander bone
LAMP_MAP = {'headlight_l': 'headlight_l', 'headlight_r': 'headlight_r', 'indicator_lf': 'indicator_lf', 'indicator_rf': 'indicator_rf',
            'indicator_lr': 'indicator_lr', 'indicator_rr': 'indicator_rr', 'taillight_l': 'taillight_l', 'taillight_r': 'taillight_r',
            'reversinglight_l': 'reversinglight_l', 'reversinglight_r': 'reversinglight_r', 'brakelight_m': 'brakelight_m',
            'extralight_1': 'headlight_hi_l', 'extralight_2': 'headlight_hi_r'}
LENS_MAP = {'headlight_l': 'headlight_l_glass', 'headlight_r': 'headlight_r_glass', 'taillight_l': 'taillight_l_glass',
            'taillight_r': 'taillight_r_glass', 'reversinglight_l': 'reversinglight_l_glass', 'reversinglight_r': 'reversinglight_r_glass'}
GLASS_MAP = {'windscreen': 'windscreen', 'windscreen_r': 'windscreen_r', 'window_lf': 'window_lf', 'window_rf': 'window_rf',
             'window_lr': 'window_lr', 'window_rr': 'window_rr', 'window_lm': 'window_lm', 'window_rm': 'window_rm',
             'misc_e': 'sunroof_f'}


_orig_ebg = pk.extract_by_group
def _ebg(geoms, sf, fn, y_nudge=0.0):
    return _orig_ebg(geoms, sf, fn, y_nudge + Y_OUT)
pk.extract_by_group = _ebg
alib.Y_OUT = Y_OUT


SECONDARY = set()     # centroids of triangles seen only from below or only with a door / hood / tailgate open


def load_rav4():
    pk.X_SCALE = pk.Y_SCALE = pk.Z_SCALE = 1.0; pk.Y_SHIFT = pk.Z_SHIFT = 0.0
    g = pk.load_r34_geoms(paths.RAV4_YFT, 0)
    for x in g:
        x['verts'] = [(a, b + DY, c + DZ) for a, b, c in x['verts']]
    import cull
    moving = lambda gg, b, c: b in DOOR or b == 'boot' or (b == 'bodyshell' and is_hood(c))
    thru = lambda gg: gg['shader'] in ('vehicle_vehglass', 'vehicle_vehglass_inner')
    masks = cull.cull(g, moving, thru)
    n0 = sum(len(x['tris']) for x in g)
    nflip = ndup = 0
    SECONDARY.clear()
    for x, (m, side, prom) in zip(g, masks):
        tris = []
        vs, ns = list(x['verts']), list(x['norms']); bs = list(x['bones'])
        flipped = {}
        def fv(i):     # a copy of vertex i with its normal reversed (for faces turned round)
            j = flipped.get(i)
            if j is None:
                j = len(vs); flipped[i] = j
                vs.append(vs[i]); ns.append(tuple(-q for q in ns[i])); bs.append(bs[i])
            return j
        two = x['shader'] in ('vehicle_mesh', 'vehicle_badges')      # black trim parts can be two-sided in the mod; paint stays as is
        for t, k, s, p in zip(x['tris'], m, side, prom):
            if not k: continue
            if not p:
                SECONDARY.add(tuple(np.round(np.mean([x['verts'][i] for i in t], 0), 4)))
            if not two: s = 0
            if s == 1 or s == 2:
                tris.append((fv(t[0]), fv(t[2]), fv(t[1])))
                if s == 1: nflip += 1; continue
                ndup += 1
            tris.append(t)
        x['verts'], x['norms'], x['bones'], x['tris'] = vs, ns, bs, tris
    print(f'   hidden surfaces removed: {n0} -> {sum(len(x["tris"]) for x in g)} triangles ({nflip} turned round, {ndup} two-sided)', flush=True)
    return g


def in_cabin(c):   # source part of the interior: the Allander's own interior stays
    x, y, z = c
    return abs(x) < 0.66 and -1.62 < y < 1.0 and 0.18 < z < 1.1


def is_roof_skin(c, nz):   # outer roof panel: up-facing, high, inside the cabin box (the headliner faces down)
    return in_cabin(c) and c[2] > 0.93 and nz > 0.30


def is_hood(c):
    x, y, z = c
    return y > 1.08 and abs(x) < 0.79 and z > 0.34


EMBLEM_ZONES = [((-0.12, 1.75, 0.25), (0.12, 2.30, 0.75)),     # front badge (RAV4 coordinates, before the 12 cm shift)
                ((-0.25, -2.45, 0.45), (0.25, -2.05, 0.75))]    # tailgate badge and lettering


def rav4_groups(geoms):
    G = {}
    def pick(shader_f, fn):
        return pk.extract_by_group(geoms, shader_f, fn)
    # paint
    def paint_fn(b, c, gi, sh):
        if b in DOOR: return ('door', DOOR[b])
        if b == 'boot': return ('boot', B_BOOT)
        if b == 'bodyshell': return ('hood', B_BONNET) if is_hood(c) else ('body', B_BODY)
        return ('body', B_BODY)
    pg = pick(lambda g: g['shader'] == 'vehicle_paint1', paint_fn)
    G['doors_paint'] = {k: v for k, v in pg.items() if k[0] == 'door'}
    G['paint'] = {k: v for k, v in pg.items() if k[0] != 'door'}
    # trim / underbody / door trim / chrome
    SKIP = ('hub_', 'wheel')
    EMB = alib.emblem_parts(geoms, EMBLEM_ZONES)
    def trim_fn(b, c, gi, sh):
        if b.startswith(SKIP) or b in ('steeringwheel', 'misc_d', 'misc_a'): return None
        if in_cabin(c): return None
        if tuple(np.round(c, 4)) in EMB:
            return ('emblem', B_BOOT if b == 'boot' else (B_BONNET if is_hood(c) else B_BODY))
        if sh == 'vehicle_badges': return ('chrome', B_BODY if b != 'boot' else B_BOOT)
        if b in DOOR:
            return ('door_trim', DOOR[b]) if (abs(c[0]) >= 0.80 or c[2] > 0.62) else None
        if b in ('chassis', 'misc_c'): return ('under', B_CHASSIS)
        sec = tuple(np.round(c, 4)) in SECONDARY
        if b == 'boot': return ('trim2' if sec else 'trim', B_BOOT)
        return ('trim2' if sec else 'trim', B_BODY)
    tg = pick(lambda g: g['shader'] in ('vehicle_mesh', 'vehicle_badges'), trim_fn)
    G['emblem'] = {k: v for k, v in tg.items() if k[0] == 'emblem'}
    G['trim'] = {k: v for k, v in tg.items() if k[0] not in ('door_trim', 'emblem')}
    # the black roof skin (two-tone): the cabin box cut it out of the trim; all of it goes to black trim
    rs = alib.extract_nz(geoms, lambda g: g['shader'] == 'vehicle_mesh',
                         lambda b, c, gi, sh, nz: ('trim', B_BODY) if is_roof_skin(c, nz) else None)
    pk.merge_groups(G['trim'], rs)
    G['door_trim'] = {k: v for k, v in tg.items() if k[0] == 'door_trim'}
    # glass
    def glass_fn(b, c, gi, sh):
        n = GLASS_MAP.get(b)
        return ('glass', BID[n]) if n else None
    G['glass'] = pick(lambda g: g['shader'] == 'vehicle_vehglass' and g['gi'] == 46, glass_fn)
    # lens covers
    def lens_fn(b, c, gi, sh):
        n = LENS_MAP.get(b)
        return ('lens', BID[n]) if n else None
    G['lens'] = pick(lambda g: g['shader'] == 'vehicle_vehglass' and g['gi'] == 46, lens_fn)
    # rear bar lens (g4: misc_w / misc_x / misc_m / bodyshell): by side
    def lens4_fn(b, c, gi, sh):
        if b in ('misc_w', 'misc_x'):
            return ('lens', BID['brakelight_r_glass'] if c[0] > 0 else BID['brakelight_l_glass'])
        return None
    merge_lens = pick(lambda g: g['gi'] == 4, lens4_fn)
    pk.merge_groups(G['lens'], merge_lens) if merge_lens else None
    # emissive bulbs
    def lamp_fn(b, c, gi, sh):
        if b in LAMP_MAP: return ('lamp', BID[LAMP_MAP[b]])
        if b == 'misc_m': return ('lamp', BID['headlight_m'] if c[0] < 0 else BID['headlight_m1'])
        if b in ('misc_w', 'misc_x'):
            return ('lamp', BID['brakelight_r'] if c[0] > 0 else BID['brakelight_l'])
        return None
    G['lamp'] = pick(lambda g: g['shader'] == 'vehicle_lightsemissive', lamp_fn)
    return G


def tricount(groups):
    return sum(len(v[2]) for v in groups.values())


# ---- stock parts that would show through the RAV4 hood: top-down height map of the RAV4 outer body
HM = {'cell': 0.03, 'z': None}
EXH_DY = -0.05     # stock exhaust tips go 5 cm back so they clear the RAV4 bumper
EXH_BONES = {BID['exhaust_pipe_lr'], BID['exhaust_pipe_rr']}


def set_heightmap(G):
    P = []
    for key in ('paint', 'trim'):
        for k, (v, n, t) in G[key].items():
            if k[0] != 'under': P.extend(v)
    P = np.asarray(P)
    c = HM['cell']
    z = {}
    for (i, j), zz in zip(map(tuple, np.floor(P[:, :2] / c).astype(int)), P[:, 2]):
        if zz > z.get((i, j), -9): z[(i, j)] = zz
    HM['z'] = z


def above_body(P3):
    """True if a stock triangle (front bay) reaches above the RAV4 body surface over it."""
    if HM['z'] is None: return False
    c = HM['cell']
    for p in P3:
        if p[1] < 0.4 or p[2] < 0.2: continue
        i, j = int(np.floor(p[0] / c)), int(np.floor(p[1] / c))
        top = max((HM['z'].get((i + di, j + dj), -9) for di in (-1, 0, 1) for dj in (-1, 0, 1)))
        if top > -9 and p[2] > top - 0.02: return True
    return False


def shift_exhaust(mesh):
    v, n, t, b, a = mesh
    for k in range(len(v)):
        if b[k] in EXH_BONES:
            v[k] = (v[k][0], v[k][1] + EXH_DY, v[k][2])
            if a[k] is not None:
                a[k] = {kk: vv for kk, vv in a[k].items() if kk != ('raw', 17)}
    return mesh
