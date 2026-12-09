import sys, struct, time
from pathlib import Path
import numpy as np
import paths
from build import *

CFG = {
    'hi': dict(file=str(paths.DONOR / 'allander_hi.zft'), virt=470208, gpu0=10354688, doors=0, inner=1, lamps=3, paint=15, trim=16,
               glass=13, lens=[11, 12], hood_draw=18, collapse=[4, 10, 17, 19, 20, 21, 23, 24, 2, 14, 30, 31, 32, 33, 9, 27], paint_t=0.97, scale=1.0),
    'mid0': dict(file=str(paths.DONOR / 'allander_mid.zft'), virt=528384, gpu0=9502720, doors=0, inner=1, lamps=2, paint=14, trim=15,
                 glass=12, lens=[10, 11], hood_draw=17, collapse=[5, 9, 16, 20, 25, 18, 19, 22, 3, 7, 13, 28, 29, 30, 31, 8]),
    'mid1': dict(file=str(paths.DONOR / 'allander_mid.zft'), virt=528384, gpu0=9502720, doors=32, inner=33, lamps=35, paint=44, trim=45,
                 glass=42, lens=[40, 41], collapse=[36, 39, 46, 47, 49, 48, 51, 43, 57, 38, 52]),
}
DOOR_SKIN_MATS = [59, 60, 63, 64]


def log(*a):
    print(*a, flush=True)


def recipes_for(stock, tab, cfg):
    D = lambda gi: (tab[gi]['vb'], tab[gi]['ib'])
    R = {}
    vb_d, _ = D(cfg['doors']); vb_p, _ = D(cfg['paint']); vb_t, _ = D(cfg['trim']); vb_i, _ = D(cfg['inner'])
    vb_l, _ = D(cfg['lamps']); vb_g, _ = D(cfg['glass'])
    anyr = lambda vb: recipe(stock, vb)
    R['door'] = {b: recipe(stock, vb_d, bones=[b], mat=DOOR_SKIN_MATS) or recipe(stock, vb_d, bones=[b]) or anyr(vb_d) for b in DOOR.values()}
    R['hood'] = recipe(stock, vb_p, bones=[B_BONNET]) or anyr(vb_p)
    R['boot'] = recipe(stock, vb_p, bones=[B_BODY], mat=[0]) or recipe(stock, vb_p, bones=[B_BOOT]) or anyr(vb_p)
    R['body'] = recipe(stock, vb_p, bones=[B_BODY], mat=[0]) or recipe(stock, vb_p, bones=[B_BODY]) or anyr(vb_p)
    R['body'] = R['hood'] = R['boot'] = R['door'][DOOR['door_dside_f']]   # one paint recipe: no colour step between panels
    R['door'] = {k: R['body'] for k in R['door']}
    R['roof'] = R['body']
    R['black'] = recipe(stock, vb_t, mat=[7], bones=[BID['archliner_lf'], BID['archliner_rf']]) or recipe(stock, vb_t, mat=[7]) or recipe(stock, vb_t, mat=[9], bones=BODY_BONES) or recipe(stock, vb_t, mat=[9]) or anyr(vb_t)
    R['black'] = dict(R['black']); R['black'][1] = bytes((0, 255, 0, 7))   # plain unpainted black plastic, as on the headlight housings
    R['under'] = recipe(stock, vb_t, mat=[0], bones=[B_CHASSIS]) or R['black']
    R['chrome'] = recipe(stock, vb_t, mat=[31]) or R['black']
    R['dtrim'] = recipe(stock, vb_i, mat=[9], bones=list(DOOR.values())) or recipe(stock, vb_i, mat=[9]) or anyr(vb_i)
    lamp_any = anyr(vb_l)
    R['lamp'] = lambda b: recipe(stock, vb_l, bones=[b], mat=[23]) or recipe(stock, vb_l, bones=[b]) or lamp_any
    glass_any = anyr(vb_g)
    R['glass'] = lambda b: recipe(stock, vb_g, bones=[b]) or glass_any
    lens_draws = [D(i)[0] for i in cfg['lens']]
    def lens(b):
        for vb in lens_draws:
            r = recipe(stock, vb, bones=[b])
            if r: return r
        return recipe(stock, lens_draws[0])
    R['lens'] = lens
    return R


def fit_mixed(gpu, label, vb, ib, kept, groups, key_to_bone, key_to_attrs, T, V, default, **kw):
    cap_nv, cap_nt, cap_nm, cap_vi = caps(gpu, vb, ib)
    t = max(20, min(T, cap_nt - len(kept[2]) - 4)); v = max(20, min(V, cap_nv - len(kept[0]) - 4))
    for _ in range(24):
        new = pk.simplify_grouped(groups, t, v, key_to_bone, key_to_attrs, **kw) if groups and any(len(g[2]) for g in groups.values()) else empty_mesh()
        m = concat(kept, new)
        if len(m[0]) <= cap_nv and len(m[2]) <= cap_nt and pk.mesh_fits(gpu, vb, ib, m):
            pk.pack_slot(gpu, vb, ib, m[0], m[1], m[2], m[3], default, m[4], f"{label} kept {len(kept[2])} + new {len(new[2])}")
            return m
        log(f'   {label}: try t={t} v={v} -> verts {len(m[0])}/{cap_nv} tris {len(m[2])}/{cap_nt}')
        nn_t, nn_v = max(1, len(new[2])), max(1, len(new[0]))
        f = min(0.92, (cap_nt - len(kept[2]) - 4) / nn_t * 0.95, (cap_nv - len(kept[0]) - 4) / nn_v * 0.95)
        t = max(20, int(t * f)); v = max(20, int(v * f))
    raise SystemExit(f'{label}: does not fit')


def build(name, G, out_bin, gpu=None, post=None):
    cfg = CFG[name]
    d = open(cfg['file'], 'rb').read()
    stock = bytes(d[cfg['virt']:])
    gpu = gpu if gpu is not None else bytearray(stock)
    tab = drawtab.table(cfg['file'], cfg['virt'], 0)
    D = lambda gi: (tab[gi]['vb'], tab[gi]['ib'])
    tmp = str(paths.WORK / f'stock_{name}.bin'); open(tmp, 'wb').write(stock)
    pk.set_cage_source(tmp)
    R = recipes_for(stock, tab, cfg)
    log(f'== {name}: recipes ok')
    for gi in cfg['collapse']:
        collapse_one(gpu, D(gi)[0])
    sc = cfg.get('scale', 1.0)

    # doors (paint draw)
    vb, ib = D(cfg['doors']); nv, nt, nm, vi = caps(stock, vb, ib)
    pk.pack_fit(gpu, vb, ib, G['doors_paint'], int(nt * .96), int(nv * .96), lambda k: k[1], lambda k: R['door'][k[1]],
                R['door'][DOOR['door_dside_f']], f'{name} doors', agg=2, crease_deg=22.0)
    # body paint
    GP = G['paint']
    if cfg.get('hood_draw') is not None:      # the hood gets a paint draw of its own: more triangles for the rest
        GP = {k: v for k, v in G['paint'].items() if k[0] != 'hood'}
        GH = {k: v for k, v in G['paint'].items() if k[0] == 'hood'}
        vbh, ibh = D(cfg['hood_draw']); nvh, nth, _, _ = caps(stock, vbh, ibh)
        pk.pack_fit(gpu, vbh, ibh, GH, int(nth * .96), int(nvh * .96), lambda k: k[1], lambda k: R['hood'], R['hood'],
                    f'{name} hood', agg=2, crease_deg=22.0)
    vb, ib = D(cfg['paint']); nv, nt, nm, vi = caps(stock, vb, ib)
    pk.pack_fit(gpu, vb, ib, GP, int(nt * .96), int(nv * .96), lambda k: k[1], lambda k: R[k[0]], R['body'],
                f'{name} paint', agg=2, crease_deg=22.0)
    # inner: stock minus doors/mirrors + RAV4 door trim
    vb, ib = D(cfg['inner'])
    kept = empty_mesh()
    fit_mixed(gpu, f'{name} inner', vb, ib, kept, G['door_trim'], lambda k: k[1], lambda k: R['dtrim'], 10 ** 6, 10 ** 6, R['dtrim'],
              agg=4, crease_deg=28.0)
    # lamps: stock interior lights + RAV4 bulbs
    vb, ib = D(cfg['lamps'])
    kept = empty_mesh()
    capl = caps(stock, vb, ib)[1]
    fit_mixed(gpu, f'{name} lamps', vb, ib, kept, alib.prereduce(G['lamp'], int(capl * .9)), lambda k: k[1], lambda k: R['lamp'](k[1]), 10 ** 6, 10 ** 6, R['lamp'](BID['headlight_l']),
              agg=3, keep_border=False)
    # trim / underbody: stock mechanicals + RAV4 body trim
    vb, ib = D(cfg['trim'])
    kept = shift_exhaust(stock_part(stock, vb, ib, lambda b3, P3, m3: b3[0] not in BODY_BONES and 'light' not in BNAME.get(b3[0], '') and not above_body(P3)))
    n_k = len(kept[2]); kept = alib.simplify_kept(kept, 0.4 if name == 'hi' else 0.55)       # suspension under the car: lighter
    log(f'   {name}: stock mechanicals {n_k} -> {len(kept[2])} tris')
    attr_t = lambda k: R['chrome'] if k[0] in ('chrome', 'emblem') else (R['under'] if k[0] == 'under' else R['black'])
    if G.get('emblem'):
        e_t = {'hi': 10 ** 6, 'mid0': 2000, 'mid1': 500}.get(name, 400)     # full detail close up, less further away
        emb = pk.simplify_grouped(alib.prereduce(G['emblem'], e_t) if e_t < 10 ** 6 else G['emblem'], e_t, e_t, lambda k: k[1], attr_t,
                                  agg=1, crease_deg=30.0)
        kept = concat(kept, emb); log(f'   {name}: emblems kept whole: {len(emb[2])} tris')
    cap_u = {'hi': 3000, 'mid0': 1500, 'mid1': 600}.get(name, 400)    # the stock chassis carries the underbody; RAV4 floor panels only lightly
    fit_mixed(gpu, f'{name} trim', vb, ib, kept, G['trim'], lambda k: k[1], attr_t, 10 ** 6, 10 ** 6, R['black'], agg=4, crease_deg=28.0,
              cap_tris={k: (cap_u if k[0] == 'under' or k[1] == B_BODY else cap_u // 3) for k in G['trim'] if k[0] in ('under', 'trim2')})
    # glass
    vb, ib = D(cfg['glass']); nv, nt, nm, vi = caps(stock, vb, ib)
    pk.pack_fit(gpu, vb, ib, G['glass'], int(nt * .95), int(nv * .95), lambda k: k[1], lambda k: R['glass'](k[1]), R['glass'](BID['windscreen']),
                f'{name} glass', agg=3, no_simplify_keys=())
    # lens covers: first lens draw gets them (plus the stock plate-light glass), the other is collapsed
    vbA, ibA = D(cfg['lens'][0]); vbB, ibB = D(cfg['lens'][1])
    keep_plate = lambda b3, P3, m3: BNAME.get(b3[0], '').startswith('platelight')
    keptA = stock_part(stock, vbA, ibA, keep_plate)
    keptB = stock_part(stock, vbB, ibB, keep_plate)
    kept = empty_mesh()
    rear = lambda k: BNAME[k[1]].startswith(('taillight', 'reversing', 'brakelight'))
    GLA = {k: v for k, v in G['lens'].items() if not rear(k)}
    GLB = {k: v for k, v in G['lens'].items() if rear(k)}
    fit_mixed(gpu, f'{name} lens rear', vbB, ibB, empty_mesh(), alib.prereduce(GLB, int(caps(stock, vbB, ibB)[1] * .9)), lambda k: k[1],
              lambda k: R['lens'](k[1]), 10 ** 6, 10 ** 6, R['lens'](BID['taillight_l_glass']), agg=3, keep_border=False)
    fit_mixed(gpu, f'{name} lens', vbA, ibA, kept, alib.prereduce(GLA, int(caps(stock, vbA, ibA)[1] * .9)), lambda k: k[1], lambda k: R['lens'](k[1]), 10 ** 6, 10 ** 6, R['lens'](BID['taillight_l_glass']),
              agg=3, keep_border=False)
    if post is not None:
        post(name, gpu, stock, tab)
    open(out_bin, 'wb').write(gpu)
    return gpu, tab, cfg


LO_DROP = None
def lo_drop_set():
    s = set(BODY_BONES) | set(DOOR.values()) | {BID[n] for n in BID if n.startswith('mirror')}
    s |= {BID[n] for n in BID if any(k in n for k in ('glass', 'indicator', 'brakelight', 'taillight', 'reversinglight', 'headlight', 'marker'))}
    return s


def build_lo(G, out_bin):
    file = str(paths.DONOR / 'allander.zft'); virt = 813600
    d = open(file, 'rb').read(); stock = bytes(d[virt:]); gpu = bytearray(stock)
    tab = drawtab.table(file, virt, 0)
    tmp = str(paths.WORK / 'stock_lo.bin'); open(tmp, 'wb').write(stock); pk.set_cage_source(tmp)
    vb, ib = tab[0]['vb'], tab[0]['ib']
    drop = lo_drop_set()
    kept = shift_exhaust(stock_part(stock, vb, ib, lambda b3, P3, m3: b3[0] not in drop and b3[0] != BID['interior'] and not above_body(P3)))
    log('lo kept', len(kept[0]), len(kept[2]))
    rec = lambda **kw: recipe(stock, vb, **kw)
    anyr = rec()
    R = {}
    R['door'] = {b: rec(bones=[b], mat=DOOR_SKIN_MATS) or rec(bones=[b]) or anyr for b in DOOR.values()}
    R['hood'] = rec(bones=[B_BONNET], mat=[1]) or anyr
    R['boot'] = rec(bones=[BID['bumper_f']], mat=[2]) or anyr
    R['body'] = rec(bones=[BID['bumper_f']], mat=[2]) or anyr
    R['body'] = R['hood'] = R['boot'] = R['door'][DOOR['door_dside_f']]
    R['door'] = {k: R['body'] for k in R['door']}
    R['roof'] = R['body']
    R['black'] = rec(mat=[7], bones=[BID['archliner_lf'], BID['archliner_rf']]) or rec(mat=[7]) or rec(bones=[B_CHASSIS], mat=[9]) or anyr
    R['black'] = dict(R['black']); R['black'][1] = bytes((0, 255, 0, 7))
    R['under'] = rec(bones=[B_CHASSIS], mat=[0]) or R['black']
    groups = defaultdict(lambda: ([], [], []))
    for k, v in G['paint'].items(): groups[k] = v
    for k, v in G['doors_paint'].items(): groups[k] = v
    for k, v in G['trim'].items():
        if k[0] in ('trim', 'under'): groups[k] = v
    attr = lambda k: R['door'][k[1]] if k[0] == 'door' else (R[k[0]] if k[0] in ('hood', 'boot', 'body', 'under', 'roof') else R['black'])
    cap = {('trim', B_BODY): 420, ('trim', B_BOOT): 60, ('under', B_CHASSIS): 180}
    fit_mixed(gpu, 'lo body', vb, ib, kept, groups, lambda k: k[1], attr, 2300, 3000, R['black'], agg=2, cap_tris=cap, crease_deg=40.0)
    # mirrors (tiny draw) collapse
    collapse_one(gpu, tab[1]['vb'])
    # lens (g2) and glass (g3)
    vb2, ib2 = tab[2]['vb'], tab[2]['ib']; vb3, ib3 = tab[3]['vb'], tab[3]['ib']
    lensR = lambda b: recipe(stock, vb2, bones=[b]) or recipe(stock, vb2)
    gR = lambda b: recipe(stock, vb3, bones=[b]) or recipe(stock, vb3)
    nv, nt, nm, vi = caps(stock, vb2, ib2)
    pk.pack_fit(gpu, vb2, ib2, {k: v for k, v in G['lens'].items() if BNAME[k[1]].startswith(('taillight', 'reversing'))}, int(nt * .9), int(nv * .9),
                lambda k: k[1], lambda k: lensR(k[1]), recipe(stock, vb2), 'lo lens', agg=3, keep_border=False)
    nv, nt, nm, vi = caps(stock, vb3, ib3)
    pk.pack_fit(gpu, vb3, ib3, G['glass'], int(nt * .9), int(nv * .9), lambda k: k[1], lambda k: gR(k[1]), recipe(stock, vb3), 'lo glass', agg=3)
    open(out_bin, 'wb').write(gpu)
    return gpu, tab
