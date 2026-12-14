"""MUROOT (pre-registration results/method/fric/MUROOT_PREREGISTRATION.md, 2026-12-14 22:25): why the tied screening value
mu_squeeze and the friction-ramp onset coefficient mu_onset differ. Read-only: reads the finished tied runs (evaluation state of
results/method/split/best_by_design_merged.json) and the MURAMP friction runs (hold start and onset states), recomputes nothing
in FEBio. Reuses methods/e04_dislocation.py (faces, metrics_at, t19_metrics) and methods/e03_mu_req.py (face_mu, lerp); does
not change them.

Per window: Q_sq_tied (gate 1), Q_A_tied / Q_A_fric (per-face limit-surface coefficient, larger face), Q_B (per-face
cancellation index and local |tau_t|/p area fraction), Q_C (both-face mu_squeeze in the friction run at hold start), onset mode
(s_top, s_bot, r) and Q_D (hard-fit translation change / mean-node change). Rules exactly as registered.

usage: python ops/muroot.py [--jobs N]      -> results/method/fric/muroot.json
       python ops/muroot.py --test
"""
import os, sys, json, struct, zlib, glob, argparse, numpy as np, xml.etree.ElementTree as ET
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(E, 'methods'), os.path.join(E, 'common')]
import xplt, e03_mu_req as e3, e04_dislocation as e4
R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2')
OUT = os.path.join(E, 'results/method/fric/muroot.json')
DESIGNS = ['p002', 'p038', 'p062', 'p075', 'p105', 'p145']
WINDOWS = ['flexion', 'extension', 'LB_right', 'LB_left', 'AR_left', 'AR_right']
BAND, GATE1_TOL, T_TOL = 0.03, 0.002, 1e-3


def read_states(path, times, tol=T_TOL):
    """xplt.read restricted to the states whose time is within tol of one of `times` (keeps memory small on 2-3 GB files)."""
    raw = open(path, 'rb').read()
    assert struct.unpack_from('<I', raw, 0)[0] == 0x00464542, 'not an xplt file'
    body = memoryview(raw)[4:]
    out = dict(dict={}, states=[]); compressed = False
    for cid, d in xplt.chunks(body):
        d = bytes(d) if cid != xplt.STATE else d
        if cid == xplt.ROOT:
            for c2, d2 in xplt.chunks(d):
                if c2 == xplt.HEADER:
                    for c3, d3 in xplt.chunks(d2):
                        if c3 == xplt.HDR_COMPRESSION: compressed = struct.unpack('<I', d3)[0] != 0
                elif c2 == xplt.DICTIONARY:
                    for sec_id, sec in xplt.chunks(d2):
                        items = []
                        for c3, item in xplt.chunks(sec):
                            if c3 != xplt.DIC_ITEM: continue
                            f = {c4: d4 for c4, d4 in xplt.chunks(item)}
                            items.append(dict(type=struct.unpack('<I', f[xplt.DIC_TYPE])[0], name=f[xplt.DIC_NAME].split(b'\0')[0].decode()))
                        out['dict'][sec_id] = items
        elif cid == xplt.STATE:
            d = zlib.decompress(bytes(d)) if compressed else bytes(d)
            t = None
            for c2, d2 in xplt.chunks(d):
                if c2 == xplt.STATE_HEADER:
                    for c3, d3 in xplt.chunks(d2):
                        if c3 == xplt.STATE_TIME: t = struct.unpack('<f', d3)[0]
                    break
            if t is None or min(abs(t - w) for w in times) > tol: continue
            st = dict(time=t, face={}, elem={}, node={})
            for c2, d2 in xplt.chunks(d):
                if c2 != xplt.STATE_DATA: continue
                for c3, d3 in xplt.chunks(d2):
                    if c3 not in (xplt.ELEMENT_DATA, xplt.NODE_DATA): continue
                    sec = xplt.DIC_DOMAIN if c3 == xplt.ELEMENT_DATA else xplt.DIC_NODAL
                    target = st['elem'] if c3 == xplt.ELEMENT_DATA else st['node']
                    for c4, v in xplt.chunks(d3):
                        if c4 != xplt.VAR: continue
                        f = {c5: d5 for c5, d5 in xplt.chunks(v)}
                        item = out['dict'][sec][struct.unpack('<I', f[xplt.VAR_ID])[0] - 1]
                        if item['name'] not in ('stress', 'displacement'): continue
                        data, o, regs = f[xplt.VAR_DATA], 0, {}
                        while o + 8 <= len(data):
                            rid, sz = struct.unpack_from('<II', data, o)
                            regs[rid] = np.frombuffer(data, '<f4', sz // 4, o + 8).reshape(-1, xplt.NCOMP[item['type']]).copy()
                            o += 8 + sz
                        target[item['name']] = regs
            out['states'].append(st)
    return out


def geometry(cd):
    """faces exactly as e04_dislocation.main builds them, plus the node ids of each face and the T19 geometry."""
    root = ET.parse(os.path.join(cd, 'case.feb')).getroot(); g = root.find('Geometry')
    com, X = e4.rigid_com(root)
    blocks = [(eb.get('name'), np.array([[int(v) for v in e.text.split(',')] for e in eb])) for eb in g.findall('Elements')]
    dom = {nm: i for i, (nm, _) in enumerate(blocks)}; conn = dict(blocks)
    ce = np.load(os.path.join(cd, 'cage_elems.npz')); K = int(ce['K'])
    faces, pos, fnodes = [], {}, dict(top=set(), bot=set())
    for b, lay in zip(ce['block'], ce['layer']):
        pos[b] = pos.get(b, -1) + 1
        if 'biodisc' in b or lay not in (0, K - 1): continue
        h = conn[b][pos[b]]; q = h[4:8] if lay == K - 1 else h[0:4]
        Pq = np.array([X[i] for i in q]); nrm = np.cross(Pq[2] - Pq[0], Pq[3] - Pq[1]); A = 0.5 * np.linalg.norm(nrm); nrm /= 2 * A
        sgn = 1.0 if lay == K - 1 else -1.0
        if nrm[2] * sgn < 0: nrm = -nrm
        side = 'top' if lay == K - 1 else 'bot'
        faces.append((dom[b], pos[b], side, nrm, A, Pq.mean(0))); fnodes[side].update(int(i) for i in q)
    return dict(com=com, X=X, faces=faces, fnodes={k: np.array(sorted(v)) for k, v in fnodes.items()}, geo=e4.t19_geometry(blocks, X))


def face_quantities(st, faces, mu_ref=None):
    """per face: e03.face_mu (mu_scaled, mu_force, tension_frac), area, cancellation index, local |tau_t|/p area fraction >= mu_ref."""
    S = st['elem']['stress']; per = {}
    for di, i, side, nv, A, c in faces:
        s6 = S[di + 1][i]; sig = np.array([[s6[0], s6[3], s6[5]], [s6[3], s6[1], s6[4]], [s6[5], s6[4], s6[2]]])
        a = per.setdefault(side, dict(c=[], n=[], A=[], t=[])); a['c'].append(c); a['n'].append(nv); a['A'].append(A); a['t'].append(sig @ nv)
    out = {}
    for side, a in per.items():
        c, n, A, t = (np.array(a[k]) for k in ('c', 'n', 'A', 't'))
        fm = e3.face_mu(c, n, A, t)
        f = t * A[:, None]; fn = (f * n).sum(1); ft = f - fn[:, None] * n
        ci = float(np.linalg.norm(ft, axis=1).sum() / max(np.linalg.norm(ft.sum(0)), 1e-12))
        p = -(t * n).sum(1); tau = np.linalg.norm(t - (t * n).sum(1)[:, None] * n, axis=1); comp = p > 0
        ratio = np.where(comp, tau / np.where(comp, p, 1.0), np.inf)
        row = dict(area=float(A.sum()), mu_scaled=float(fm['mu_scaled']), mu_force=float(fm['mu_force']), tension_frac=float(fm['tension_frac']),
                   N_net=float(fm['N_net']), cancel_index=ci, comp_area_frac=float(A[comp].sum() / A.sum()),
                   local_ratio_p50=float(np.median(ratio[comp])) if comp.any() else None,
                   local_ratio_p90=float(np.quantile(ratio[comp], 0.9)) if comp.any() else None)
        if mu_ref is not None and comp.any(): row['local_frac_ge_onset'] = float(A[comp & (ratio >= mu_ref)].sum() / A[comp].sum())
        out[side] = row
    return out


def lerp_faces(a, b, f):
    return {s: e3.lerp(a[s], b.get(s, a[s]), f) for s in a}


def c3_disp(c3row, com, P):
    """C3 rigid-body displacement at points P from the logged translation (x, y, z) and rotation vector (thx, thy, thz)."""
    x, th = np.asarray(c3row[:3]), np.asarray(c3row[3:6]); a = np.linalg.norm(th)
    if a < 1e-15: Rm = np.eye(3)
    else:
        k = th / a; Kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        Rm = np.eye(3) + np.sin(a) * Kx + (1 - np.cos(a)) * Kx @ Kx
    return x + ((Rm - np.eye(3)) @ (P - com).T).T


def tied_case(cd, wins, mu_onsets):
    """tied evaluation-state quantities of the windows `wins` ({window: best row}) of one case directory."""
    G = geometry(cd)
    times = sorted({r['eval'][k] for r in wins.values() for k in ('t_a', 't_b') if r['eval'].get(k) is not None})
    S = read_states(os.path.join(cd, 'case.xplt'), times)['states']
    c3 = e4.read_log(os.path.join(cd, 'C3pot.txt')); cn = e4.read_log(os.path.join(cd, 'cage_nodes.txt')); c4 = e4.read_log(os.path.join(cd, 'C4_endplate_nodes.txt'))
    res = {}
    for w, r in wins.items():
        ev = r['eval']; sa, sb = e3.state_at(S, ev['t_a']), e3.state_at(S, ev['t_b']) if ev.get('t_b') is not None else None
        if sa is None: res[w] = dict(error='tied state missing'); continue
        fr = ev.get('frac') or 0.0
        ma = e4.metrics_at(sa, G['faces'], G['com'], c3, cn, c4, None); qa = face_quantities(sa, G['faces'], mu_onsets.get(w))
        if sb is not None and sb is not sa and fr > 0:
            m = e3.lerp(ma, e4.metrics_at(sb, G['faces'], G['com'], c3, cn, c4, None), fr); q = lerp_faces(qa, face_quantities(sb, G['faces'], mu_onsets.get(w)), fr)
        else: m, q = ma, qa
        res[w] = dict(source=os.path.relpath(cd, R), Q_sq_tied=m['mu_squeeze'], stored_mu_squeeze=r['mu_squeeze'], faces=q,
                      Q_A_tied=max(q[s]['mu_scaled'] for s in q), Q_A_tied_face=max(q, key=lambda s: q[s]['mu_scaled']))
    return res


def fric_window(wd, mj):
    """friction-run quantities at hold start and at onset for one MURAMP window (mj = its read-out JSON)."""
    G = geometry(wd); th, to = mj['t_hold_state'], mj.get('t_onset_state')
    S = read_states(os.path.join(wd, 'case.xplt'), [t for t in (th, to) if t is not None])['states']
    sh = e3.state_at(S, th); so = e3.state_at(S, to) if to is not None else None
    if sh is None or (to is not None and so is None): return dict(error='state missing', gate3=False)
    c3 = e4.read_log(os.path.join(wd, 'C3pot.txt')); cn = e4.read_log(os.path.join(wd, 'cage_nodes.txt')); c4 = e4.read_log(os.path.join(wd, 'C4_endplate_nodes.txt'))
    mh = e4.metrics_at(sh, G['faces'], G['com'], c3, cn, c4, None); qh = face_quantities(sh, G['faces'], mj.get('mu_onset'))
    out = dict(gate3=True, t_hold=sh['time'], Q_C=mh['mu_squeeze'], faces_hold=qh, Q_A_fric=max(qh[s]['mu_scaled'] for s in qh),
               Q_A_fric_face=max(qh, key=lambda s: qh[s]['mu_scaled']))
    if so is None: return out
    def kin(st):
        U = next(iter(st['node']['displacement'].values()))
        u4 = np.array(list(e4.nearest(c4, st['time'])[0].values())).mean(0)
        uc = np.array(list(e4.nearest(cn, st['time'])[0].values())).mean(0) - u4
        c3row = e4.nearest(c3, st['time'])[0][2]
        top, bot = G['fnodes']['top'], G['fnodes']['bot']
        Ptop = np.array([G['X'][i] for i in top])
        return dict(top=U[top - 1].mean(0), bot=U[bot - 1].mean(0), c3top=c3_disp(c3row, G['com'], Ptop).mean(0), u4=u4, uc=uc,
                    t19=e4.t19_metrics(st, G['geo'], u4, uc))
    kh, ko = kin(sh), kin(so)
    d = lambda k: ko[k] - kh[k]
    s_top = float(np.linalg.norm((d('top') - d('c3top'))[:2])); s_bot = float(np.linalg.norm((d('bot') - d('u4'))[:2]))
    r = s_bot / (s_top + s_bot) if s_top + s_bot > 0 else None
    mode = None if r is None else ('bottom one-face' if r >= 0.8 else ('top one-face' if r <= 0.2 else 'both faces'))
    mean_change = float(np.linalg.norm(d('uc')[:2]))
    hf = lambda k: np.array(k['t19'].get('hard_fit_translation_mm') or [np.nan] * 3)
    hard_change = float(np.linalg.norm((hf(ko) - hf(kh))[:2]))
    out.update(t_onset=so['time'], s_top_mm=s_top, s_bot_mm=s_bot, r=r, mode=mode, mean_change_mm=mean_change,
               c3_vs_c4_change_mm=float(np.linalg.norm((d('c3top') - d('u4'))[:2])), hard_fit_change_mm=hard_change,
               Q_D=hard_change / mean_change if mean_change > 0 else None)
    return out


def job(arg):
    kind, a, b, c = arg
    try: return kind, a, (tied_case(a, b, c) if kind == 'tied' else fric_window(a, b))
    except Exception as ex: return kind, a, dict(error=repr(ex))


def rules(rows):
    on = {k: v for k, v in rows.items() if v.get('mu_onset') is not None and not v.get('fric', {}).get('error') and v.get('fric', {}).get('gate3')}
    fe = {k: v for k, v in on.items() if k.split('/')[1] in ('flexion', 'extension')}
    agree = lambda v, q: v.get(q) is not None and abs(v[q] - v['mu_onset']) <= BAND
    nA_mode = sum(1 for v in fe.values() if (v['fric'].get('mode') or '').endswith('one-face'))
    nA_fric = sum(1 for v in on.values() if agree(dict(v['fric'], mu_onset=v['mu_onset']), 'Q_A_fric'))
    A_mode, A_val = nA_mode >= 8 and len(fe) == 10, nA_fric >= 14
    below = [v for v in fe.values() if v['tied'].get('Q_A_tied') is not None and v['tied']['Q_A_tied'] < v['mu_onset'] - BAND]
    ci = [v['tied']['faces'][s]['cancel_index'] for v in below for s in v['tied']['faces']]
    lf = [v['tied']['faces'][s].get('local_frac_ge_onset') for v in below for s in v['tied']['faces'] if v['tied']['faces'][s].get('local_frac_ge_onset') is not None]
    B = len(below) >= 2 * len(fe) / 3 and bool(ci) and np.median(ci) >= 2 and bool(lf) and np.median(lf) >= 0.2
    nC = sum(1 for v in on.values() if agree(dict(v['fric'], mu_onset=v['mu_onset']), 'Q_C'))
    qd = [v['fric']['Q_D'] for v in on.values() if v['fric'].get('Q_D') is not None]
    D = bool(qd) and float(np.median(qd)) < 0.5
    return dict(n_onset=len(on), n_flex_ext=len(fe),
                A=dict(one_face_flex_ext=nA_mode, Q_A_fric_agree=nA_fric, verdict='成立' if A_mode and A_val else ('部分' if A_mode or A_val else '不成立')),
                B=dict(flex_ext_below=len(below), cancel_index_median=float(np.median(ci)) if ci else None,
                       local_frac_median=float(np.median(lf)) if lf else None, verdict='成立' if B else '不成立'),
                C=dict(Q_C_agree=nC, verdict='成立' if nC >= 14 else '不成立'),
                D=dict(Q_D_median=float(np.median(qd)) if qd else None, n=len(qd), verdict='成立' if D else '不成立'))


def main(jobs):
    best = json.load(open(os.path.join(E, 'results/method/split/best_by_design_merged.json')))
    mjs = {(p, w): json.load(open(os.path.join(E, f'results/method/muramp/pilot_murampr__{p}__{w}.json'))) for p in DESIGNS for w in WINDOWS}
    tasks, bycase = [], {}
    for p in DESIGNS:
        for w in WINDOWS:
            r = best[p][w]; cd = os.path.join(R, r['source']); bycase.setdefault(cd, {})[(p, w)] = r
    for cd, wins in bycase.items():
        tasks.append(('tied', cd, {w: r for (p, w), r in wins.items()}, {w: mjs[(p, w)].get('mu_onset') for (p, w) in wins}))
    owner = {cd: [k for k in wins] for cd, wins in bycase.items()}
    for (p, w), mj in mjs.items():
        if mj.get('mu_onset') is not None: tasks.append(('fric', os.path.join(R, mj['window_dir']), mj, None))
    from multiprocessing import Pool
    with Pool(jobs) as pool: done = pool.map(job, tasks, chunksize=1)
    rows = {f'{p}/{w}': dict(mu_onset=mjs[(p, w)].get('mu_onset'), status=mjs[(p, w)].get('status')) for p in DESIGNS for w in WINDOWS}
    for kind, a, res in done:
        if kind == 'tied':
            for (p, w) in owner[a]: rows[f'{p}/{w}']['tied'] = res.get(w, res) if 'error' not in res else res
        else:
            k = next(f'{p}/{w}' for (p, w), mj in mjs.items() if os.path.join(R, mj['window_dir']) == a); rows[k]['fric'] = res
    g1 = [abs(v['tied']['Q_sq_tied'] - v['tied']['stored_mu_squeeze']) for v in rows.values() if v.get('tied', {}).get('Q_sq_tied') is not None]
    gate1 = len(g1) == 36 and max(g1) <= GATE1_TOL
    gate2 = all(set(v.get('tied', {}).get('faces', {})) == {'top', 'bot'} and all(f['area'] > 0 for f in v['tied']['faces'].values()) for v in rows.values())
    out = dict(_meta=dict(prereg='results/method/fric/MUROOT_PREREGISTRATION.md', band=BAND, gate1=dict(passed=gate1, n=len(g1), max_abs_diff=max(g1) if g1 else None),
                          gate2=dict(passed=gate2), gate3=dict(n_missing=sum(1 for v in rows.values() if v.get('mu_onset') is not None and not v.get('fric', {}).get('gate3')))),
               windows=rows)
    if gate1 and gate2: out['rules'] = rules(rows)
    else: out['rules'] = 'void: a gate failed (rules not evaluated)'
    json.dump(out, open(OUT, 'w'), indent=1, default=float); print(json.dumps(out['_meta'], indent=1)); print(json.dumps(out['rules'], indent=1, ensure_ascii=False))


def selftest():
    """flat 2 x 2 face pair: top traction (q, 0, -p), bottom traction (-q, 0, p) on outward normals: per-face mu = q/p on each face,
    both faces together cancel (mu_squeeze-like resultant 0); cancellation index 1; Rodrigues displacement of a 90-degree turn."""
    p, q = 2.0, 0.5; faces = []; S = {}
    for k, (side, nz) in enumerate((('top', 1.0), ('bot', -1.0))):
        for j, (x, y) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
            faces.append((k, j, side, np.array([0, 0, nz]), 1.0, np.array([x, y, 0.5 * nz])))
        S[k + 1] = np.tile([0, 0, -p, 0, 0, q], (4, 1)).astype(float)
    st = dict(elem=dict(stress=S))
    fq = face_quantities(st, faces, 0.2)
    ok = all(abs(fq[s]['mu_force'] - q / p) < 1e-9 and abs(fq[s]['cancel_index'] - 1) < 1e-9 for s in fq) and all(fq[s]['local_frac_ge_onset'] == 1.0 for s in fq)
    u = c3_disp([0, 0, 0, 0, 0, np.pi / 2], np.zeros(3), np.array([[1.0, 0, 0]]))
    ok2 = np.allclose(u, [[-1, 1, 0]])
    print('face_quantities', 'OK' if ok else f'FAIL {fq}'); print('rodrigues', 'OK' if ok2 else f'FAIL {u}')
    return ok and ok2


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--jobs', type=int, default=6); ap.add_argument('--test', action='store_true')
    a = ap.parse_args()
    if a.test: sys.exit(0 if selftest() else 1)
    main(a.jobs)
