"""SLIPVEC (pre-registration results/method/fric/SLIPVEC_PREREGISTRATION.md, 2026-12-14 22:43): slip profile from FEBio's own contact
output. Per cage face (surface cage_top / cage_bot) at a friction state (coefficient 0.3):
  C  contact area fraction (pressure > 0)
  S  slipping area fraction: compressed faces with |tau| >= 0.95 * 0.3 * p, over the compressed area
  U  friction utilisation of the face resultant: |sum tangential force| / (0.3 * sum normal force)
  U_both: the same over both faces together.
Tangential = traction minus its component on the CURRENT face normal (nodal displacement of the state). Read-only, no GPU.
Validation set: the 20 MURAMP windows with an onset, hold-start state. Fill set: the official friction windows of verdicts.json
(extension at ROM from obs01 *.t19rom.json, flexion at the e04 time). Rules exactly as registered.
usage: python ops/slipvec.py [--jobs N]     -> results/method/fric/slipvec.json
       python ops/slipvec.py --test
"""
import os, sys, json, struct, zlib, argparse, numpy as np, xml.etree.ElementTree as ET
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(E, 'methods'), os.path.join(E, 'common')]
import xplt, e03_mu_req as e3
R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2')
OUT = os.path.join(E, 'results/method/fric/slipvec.json')
MU, SLIP_K, GATE_K, GATE_AREA, BAND = 0.3, 0.95, 1.05, 0.95, 0.03
SURF = ('cage_top', 'cage_bot')


def read_states(path, times, tol=1e-3):
    """states whose time is within tol of one of `times`: nodal displacement + face data (contact traction / pressure) by surface name."""
    raw = open(path, 'rb').read(); assert struct.unpack_from('<I', raw, 0)[0] == 0x00464542
    body = memoryview(raw)[4:]; dic, surf, states, comp = {}, {}, [], False
    for cid, d in xplt.chunks(body):
        if cid == xplt.ROOT:
            for c2, d2 in xplt.chunks(bytes(d)):
                if c2 == xplt.HEADER:
                    for c3, d3 in xplt.chunks(d2):
                        if c3 == xplt.HDR_COMPRESSION: comp = struct.unpack('<I', d3)[0] != 0
                elif c2 == xplt.DICTIONARY:
                    for sid, sec in xplt.chunks(d2):
                        items = []
                        for c3, it in xplt.chunks(sec):
                            f = {c4: d4 for c4, d4 in xplt.chunks(it)}
                            items.append(dict(type=struct.unpack('<I', f[xplt.DIC_TYPE])[0], name=f[xplt.DIC_NAME].split(b'\0')[0].decode()))
                        dic[sid] = items
        elif cid == xplt.MESH:
            for c3, d3 in xplt.chunks(bytes(d)):
                if c3 != xplt.SURFACE_SECTION: continue
                for c4, s in xplt.chunks(d3):
                    if c4 != xplt.SURFACE: continue
                    hdr = {c5: d5 for c5, d5 in xplt.chunks(xplt.find(s, xplt.SURFACE_HDR)[0])}
                    surf[struct.unpack('<I', hdr[xplt.SURFACE_ID])[0]] = xplt._name(hdr[xplt.SURFACE_NAME]) if xplt.SURFACE_NAME in hdr else ''
        elif cid == xplt.STATE:
            d = zlib.decompress(bytes(d)) if comp else bytes(d); t = None
            for c2, d2 in xplt.chunks(d):
                if c2 == xplt.STATE_HEADER:
                    for c3, d3 in xplt.chunks(d2):
                        if c3 == xplt.STATE_TIME: t = struct.unpack('<f', d3)[0]
                    break
            if t is None or min(abs(t - w) for w in times) > tol: continue
            st = dict(time=t, face={}, node={})
            for c2, d2 in xplt.chunks(d):
                if c2 != xplt.STATE_DATA: continue
                for c3, d3 in xplt.chunks(d2):
                    if c3 not in (xplt.FACE_DATA, xplt.NODE_DATA): continue
                    sec = xplt.DIC_SURFACE if c3 == xplt.FACE_DATA else xplt.DIC_NODAL
                    for c4, v in xplt.chunks(d3):
                        if c4 != xplt.VAR: continue
                        f = {c5: d5 for c5, d5 in xplt.chunks(v)}; item = dic[sec][struct.unpack('<I', f[xplt.VAR_ID])[0] - 1]
                        if item['name'] not in ('contact traction', 'contact pressure', 'displacement'): continue
                        data, o, regs = f[xplt.VAR_DATA], 0, {}
                        while o + 8 <= len(data):
                            rid, sz = struct.unpack_from('<II', data, o)
                            regs[surf.get(rid, rid) if c3 == xplt.FACE_DATA else rid] = np.frombuffer(data, '<f4', sz // 4, o + 8).reshape(-1, xplt.NCOMP[item['type']]).copy()
                            o += 8 + sz
                        (st['face'] if c3 == xplt.FACE_DATA else st['node'])[item['name']] = regs
            states.append(st)
    return states


def surfaces(cd):
    root = ET.parse(os.path.join(cd, 'case.feb')).getroot()
    X = {int(n.get('id')): np.array([float(v) for v in n.text.split(',')]) for n in root.find('Geometry').find('Nodes')}
    out = {}
    for s in root.iter('Surface'):
        if s.get('name') in SURF: out[s.get('name')] = np.array([[int(v) for v in f.text.split(',')] for f in s])
    return X, out


def face_profile(trac, pres, quads, Xcur, mu_ref=None):
    """one surface: per-face current area / unit normal from the quads, then C, S, U and the force sums."""
    P = Xcur[quads]                                               # (m, 4, 3)
    nv = np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1]); A = 0.5 * np.linalg.norm(nv, axis=1); n = nv / (2 * A[:, None])
    t = trac.reshape(-1, 3); p = pres.reshape(-1)
    tau_v = t - (t * n).sum(1)[:, None] * n; tau = np.linalg.norm(tau_v, axis=1)
    comp = p > 0; Ac = A[comp].sum()
    ratio = np.where(comp, tau / np.where(comp, p, 1.0), 0.0)
    Ft = (tau_v * A[:, None]).sum(0); Fn = float((p * A)[comp].sum())
    out = dict(area=float(A.sum()), C=float(Ac / A.sum()), S=float(A[comp & (ratio >= SLIP_K * MU)].sum() / Ac) if Ac > 0 else None,
               U=float(np.linalg.norm(Ft) / (MU * Fn)) if Fn > 0 else None, Fn_N=Fn, Ft_N=Ft.tolist(),
               gate_frac=float(A[comp & (ratio <= GATE_K * MU)].sum() / Ac) if Ac > 0 else None,
               ratio_p50=float(np.median(ratio[comp])) if comp.any() else None, ratio_max=float(ratio[comp].max()) if comp.any() else None,
               normal_vs_pressure=float(np.median(np.abs((t * n).sum(1))[comp] / p[comp])) if comp.any() else None)
    return out


def profile(cd, t_list):
    """profile at each time of t_list (nearest logged state within 1e-3): {t: {cage_top, cage_bot, U_both}} or error."""
    X0, quads = surfaces(cd); S = read_states(os.path.join(cd, 'case.xplt'), t_list)
    nid = max(X0); Xref = np.zeros((nid + 1, 3))
    for i, x in X0.items(): Xref[i] = x
    res = {}
    for t in t_list:
        st = e3.state_at(S, t)
        if st is None: res[t] = dict(error='state missing'); continue
        U = next(iter(st['node']['displacement'].values())); Xcur = Xref.copy(); Xcur[1:len(U) + 1] += U
        tr, pr = st['face'].get('contact traction', {}), st['face'].get('contact pressure', {})
        if not all(s in tr and s in pr for s in SURF): res[t] = dict(error='face data missing'); continue
        row = {s: face_profile(tr[s], pr[s], quads[s], Xcur) for s in SURF}
        if any(len(pr[s].reshape(-1)) != len(quads[s]) for s in SURF): res[t] = dict(error='face count mismatch'); continue
        Ft = sum(np.array(row[s]['Ft_N']) for s in SURF); Fn = sum(row[s]['Fn_N'] for s in SURF)
        row['U_both'] = float(np.linalg.norm(Ft) / (MU * Fn)) if Fn > 0 else None; row['t_state'] = st['time']
        res[t] = row
    return res


def job(a):
    key, cd, ts = a
    try: return key, profile(cd, ts)
    except Exception as ex: return key, dict(error=repr(ex))


def spearman(x, y):
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y)); return float(np.corrcoef(rx, ry)[0, 1])


def rules(val):
    rows = [v for v in val.values() if 'profile' in v]
    on = np.array([v['mu_onset'] for v in rows]); muU = np.array([MU * max(v['profile']['cage_top']['U'], v['profile']['cage_bot']['U']) for v in rows])
    Smax = np.array([max(v['profile']['cage_top']['S'], v['profile']['cage_bot']['S']) for v in rows]); des = [v['design'] for v in rows]
    n1 = int((np.abs(muU - on) <= BAND).sum()); rho = spearman(Smax, on)
    pred = np.zeros_like(on)
    for d in set(des):
        tr = np.array([x != d for x in des]); a, b = np.polyfit(Smax[tr], on[tr], 1); pred[~tr] = a * Smax[~tr] + b
    n2 = int((np.abs(pred - on) <= BAND).sum())
    grp = lambda m: dict(n=int(m.sum()), muU_agree=int((np.abs(muU - on) <= BAND)[m].sum()), S_lodo_agree=int((np.abs(pred - on) <= BAND)[m].sum()))
    lb = np.array(['LB' in v['window'] for v in rows]); ub = np.array([MU * v['profile']['U_both'] for v in rows])
    return dict(n=len(rows), rule1=dict(muU_agree=n1, verdict='通過' if n1 >= 14 else '不通過'),
                rule2=dict(spearman=rho, lodo_agree=n2, verdict='通過' if rho >= 0.6 and n2 >= 14 else '不通過'),
                rule3=dict(lateral=dict(grp(lb), U_both_agree=int((np.abs(ub - on) <= BAND)[lb].sum())), flex_ext=grp(~lb)),
                per_window=[dict(design=v['design'], window=v['window'], mu_onset=float(o), mu_U=float(m), S_max=float(s), S_lodo_pred=float(p_), mu_U_both=float(u))
                            for v, o, m, s, p_, u in zip(rows, on, muU, Smax, pred, ub)])


def main(jobs):
    tasks, val, fill = [], {}, {}
    kin = json.load(open(os.path.join(E, 'results/method/fric/muroot_kin.json')))['windows']
    for k in kin:
        p, w = k.split('/'); mj = json.load(open(os.path.join(E, f'results/method/muramp/pilot_murampr__{p}__{w}.json')))
        val[k] = dict(design=p, window=w, mu_onset=mj['mu_onset'], mode=kin[k].get('mode'), t=mj['t_hold_state'])
        tasks.append(('val:' + k, os.path.join(R, mj['window_dir']), [mj['t_hold_state']]))
    ver = json.load(open(os.path.join(E, 'results/method/fric/verdicts.json')))
    for p, d in ver.items():
        if p.startswith('_'): continue
        for w in ('extension', 'flexion'):
            x = d['windows'].get(w)
            if not x or not x.get('set'): continue
            cd = os.path.join(R, x['set'], x['case_dir'], f'w_{w}')
            src = os.path.join(E, f'results/method/obs01/FRIC__{p}__{w}.' + ('t19rom.json' if w == 'extension' else 'e04.json'))
            if not os.path.isdir(cd) or not os.path.exists(src): fill[f'{p}/{w}'] = dict(error='window or time source missing'); continue
            j = json.load(open(src))
            if w == 'extension': ts = [j['t_a'], j['t_b']] if j.get('interpolated') else [j['t_eval']]; frac = ((j['t_eval'] - j['t_a']) / (j['t_b'] - j['t_a'])) if j.get('interpolated') and j['t_b'] > j['t_a'] else 0.0
            else: ts = [j['windows'][w]['t']]; frac = 0.0
            fill[f'{p}/{w}'] = dict(set=x['set'], read_at='ROM' if w == 'extension' else 'e04 evaluation time', times=ts, frac=frac)
            tasks.append(('fill:' + f'{p}/{w}', cd, ts))
    from multiprocessing import Pool
    with Pool(jobs) as pool: done = pool.map(job, tasks, chunksize=1)
    for key, res in done:
        kind, k = key.split(':', 1)
        if 'error' in res: (val if kind == 'val' else fill)[k]['error'] = res['error']; continue
        if kind == 'val':
            r = next(iter(res.values()))
            if 'error' in r: val[k]['error'] = r['error']
            else: val[k]['profile'] = r
        else:
            rs = [res[t] for t in fill[k]['times']]
            if any('error' in r for r in rs): fill[k]['error'] = next(r['error'] for r in rs if 'error' in r); continue
            f = fill[k]['frac']; a = rs[0]; b = rs[-1]
            num = lambda x, y: None if x is None or y is None else x + f * (y - x)
            fill[k]['profile'] = {s: {q: num(a[s][q], b[s][q]) for q in ('C', 'S', 'U')} for s in SURF}
            fill[k]['profile']['U_both'] = num(a['U_both'], b['U_both'])
    gfr = [v['profile'][s]['gate_frac'] for v in val.values() if 'profile' in v for s in SURF]
    gate1 = len(gfr) == 2 * len(val) and min(gfr) >= GATE_AREA
    gate2 = all('profile' in v for v in val.values())
    out = dict(_meta=dict(prereg='results/method/fric/SLIPVEC_PREREGISTRATION.md', gate1=dict(passed=gate1, min_frac=min(gfr) if gfr else None),
                          gate2=dict(passed=gate2, errors={k: v['error'] for k, v in val.items() if 'error' in v})),
               validation=val, fill=fill)
    out['rules'] = rules(val) if gate1 and gate2 else 'void: a gate failed'
    json.dump(out, open(OUT, 'w'), indent=1, default=float)
    print(json.dumps(out['_meta'], indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in out['rules'].items() if k != 'per_window'} if isinstance(out['rules'], dict) else out['rules'], indent=1, ensure_ascii=False))
    print('fill rows', len(fill), 'with profile', sum(1 for v in fill.values() if 'profile' in v))


def selftest():
    """unit square face in the xy plane, normal +z: traction (0.2, 0, -1) with pressure 1 -> |tau|/p 0.2 < 0.285: S 0, U 0.2/0.3;
    traction (0.3, 0, -1): S 1, U 1."""
    X = np.array([[0, 0, 0], [0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float); q = np.array([[1, 2, 3, 4]])
    a = face_profile(np.array([0.2, 0, -1.0]), np.array([1.0]), q, X); b = face_profile(np.array([0.3, 0, -1.0]), np.array([1.0]), q, X)
    ok = a['S'] == 0 and abs(a['U'] - 2 / 3) < 1e-9 and b['S'] == 1 and abs(b['U'] - 1) < 1e-9 and a['C'] == 1 and abs(a['normal_vs_pressure'] - 1) < 1e-9
    print('face_profile', 'OK' if ok else f'FAIL {a} {b}'); return ok


# ---- SLIPVEC2 (pre-registration results/method/fric/SLIPVEC2_PREREGISTRATION.md, 2026-12-14 22:58) ----
OUT2 = os.path.join(E, 'results/method/fric/slipvec2.json'); FILL_TOL = 0.05


def rules2():
    d = json.load(open(OUT)); val = d['validation']; rows = [v for v in val.values() if 'profile' in v]
    faces = [v['profile'][s] for v in rows for s in SURF]
    g1 = all(abs(f['ratio_p50'] - MU) <= 0.015 and f['ratio_max'] <= 1.2 * MU for f in faces)
    g2 = len(rows) == 20 and all(v['profile'][s]['U'] is not None for v in rows for s in SURF) and all(v['profile']['U_both'] is not None for v in rows)
    out = dict(_meta=dict(prereg='results/method/fric/SLIPVEC2_PREREGISTRATION.md', gate1=dict(passed=g1, note='threshold set after seeing the SLIPVEC gate read-outs: a record, not a test'), gate2=dict(passed=g2)))
    if g1 and g2:
        on = np.array([v['mu_onset'] for v in rows]); muU = np.array([MU * max(v['profile']['cage_top']['U'], v['profile']['cage_bot']['U']) for v in rows])
        muB = np.array([MU * v['profile']['U_both'] for v in rows]); lb = np.array(['LB' in v['window'] for v in rows]); ag = lambda x: np.abs(x - on) <= BAND
        out['rules'] = dict(rule1=dict(muU_agree=int(ag(muU).sum()), n=20, verdict='通過' if ag(muU).sum() >= 14 else '不通過'),
                            rule2=dict(lateral_muUboth_agree=int(ag(muB)[lb].sum()), n=int(lb.sum()), verdict='通過' if ag(muB)[lb].sum() >= 7 else '不通過'),
                            rule3=dict(flex_ext_muU_agree=int(ag(muU)[~lb].sum()), n=int((~lb).sum()), verdict='通過' if ag(muU)[~lb].sum() >= 7 else '不通過'))
        out['per_window'] = [dict(design=v['design'], window=v['window'], mode=v.get('mode'), mu_onset=float(o), mu_U=float(a), mu_Uboth=float(b),
                                  U_top=v['profile']['cage_top']['U'], U_bot=v['profile']['cage_bot']['U'], C_top=v['profile']['cage_top']['C'],
                                  C_bot=v['profile']['cage_bot']['C'], S_top=v['profile']['cage_top']['S'], S_bot=v['profile']['cage_bot']['S'])
                             for v, o, a, b in zip(rows, on, muU, muB)]
    else: out['rules'] = 'void: a gate failed'
    prev = json.load(open(OUT2)) if os.path.exists(OUT2) else {}
    out['fill'] = prev.get('fill'); json.dump(out, open(OUT2, 'w'), indent=1, default=float)
    print(json.dumps({k: v for k, v in out.items() if k not in ('per_window', 'fill')}, indent=1, ensure_ascii=False))


def profile_nearest(cd, t_list):
    X0, quads = surfaces(cd); S = read_states(os.path.join(cd, 'case.xplt'), t_list, tol=FILL_TOL)
    Xref = np.zeros((max(X0) + 1, 3))
    for i, x in X0.items(): Xref[i] = x
    res = {}
    for t in t_list:
        if not S: res[t] = dict(error='no state within %.2f' % FILL_TOL); continue
        st = min(S, key=lambda s: abs(s['time'] - t))
        if abs(st['time'] - t) > FILL_TOL: res[t] = dict(error='no state within %.2f' % FILL_TOL); continue
        U = next(iter(st['node']['displacement'].values())); Xcur = Xref.copy(); Xcur[1:len(U) + 1] += U
        tr, pr = st['face'].get('contact traction', {}), st['face'].get('contact pressure', {})
        if not all(s in tr and s in pr for s in SURF): res[t] = dict(error='face data missing'); continue
        row = {s: face_profile(tr[s], pr[s], quads[s], Xcur) for s in SURF}
        Ft = sum(np.array(row[s]['Ft_N']) for s in SURF); Fn = sum(row[s]['Fn_N'] for s in SURF)
        row['U_both'] = float(np.linalg.norm(Ft) / (MU * Fn)) if Fn > 0 else None; row['t_state'] = st['time']; row['dt'] = float(st['time'] - t)
        res[t] = row
    return res


def job2(a):
    key, cd, ts = a
    try: return key, profile_nearest(cd, ts)
    except Exception as ex: return key, dict(error=repr(ex))


def fill2(jobs):
    fill, tasks = {}, []
    ver = json.load(open(os.path.join(E, 'results/method/fric/verdicts.json')))
    for p, d in ver.items():
        if p.startswith('_'): continue
        for w in ('extension', 'flexion'):
            x = d['windows'].get(w)
            if not x or not x.get('set'): continue
            cd = os.path.join(R, x['set'], x['case_dir'], f'w_{w}')
            src = os.path.join(E, f'results/method/obs01/FRIC__{p}__{w}.' + ('t19rom.json' if w == 'extension' else 'e04.json'))
            if not os.path.isdir(cd) or not os.path.exists(src): fill[f'{p}/{w}'] = dict(error='window or time source missing'); continue
            j = json.load(open(src)); t = j['t_eval'] if w == 'extension' else j['windows'][w]['t']
            fill[f'{p}/{w}'] = dict(set=x['set'], read_at='ROM' if w == 'extension' else 'e04 evaluation time', t=t); tasks.append((f'{p}/{w}', cd, [t]))
    from multiprocessing import Pool
    with Pool(jobs) as pool: done = pool.map(job2, tasks, chunksize=1)
    for k, res in done:
        r = res if 'error' in res else next(iter(res.values()))
        if 'error' in r: fill[k]['error'] = r['error']; continue
        fill[k].update(t_state=r['t_state'], dt=r['dt'], U_top=r['cage_top']['U'], U_bot=r['cage_bot']['U'], U_both=r['U_both'],
                       C_top=r['cage_top']['C'], C_bot=r['cage_bot']['C'], S_top=r['cage_top']['S'], S_bot=r['cage_bot']['S'])
    prev = json.load(open(OUT2)) if os.path.exists(OUT2) else {}
    prev['fill'] = fill; json.dump(prev, open(OUT2, 'w'), indent=1, default=float)
    print('fill rows', len(fill), 'computed', sum(1 for v in fill.values() if 'error' not in v), {e: sum(1 for v in fill.values() if v.get('error') == e) for e in set(v.get('error') for v in fill.values() if 'error' in v)})


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--jobs', type=int, default=6); ap.add_argument('--test', action='store_true')
    ap.add_argument('--rules2', action='store_true'); ap.add_argument('--fill2', action='store_true'); a = ap.parse_args()
    if a.test: sys.exit(0 if selftest() else 1)
    if a.rules2: rules2(); sys.exit(0)
    if a.fill2: fill2(a.jobs); sys.exit(0)
    main(a.jobs)
