"""Writer for FEBio .xplt plot files, the counterpart of common/xplt.py (the reader of the verdict programs): it writes the
chunks that reader takes (dictionary, domains with their element ids, surface names, per-state nodal / element / face
variables), so a gpufe result goes through methods/e03, e04, e05, e07 unchanged (plan item V19). Not a full FEBio
plot file: node coordinates and connectivity are not written (the verdict programs take them from case.feb).
write(path, pf): pf has the layout that common/xplt.read returns:
  dict     {section id: [dict(type, fmt, name), ...]}        section ids DIC_NODAL / DIC_DOMAIN / DIC_SURFACE
  domains  [dict(part, name, n, elem_ids), ...]              in the order of the plot file (= the Elements blocks of the deck)
  surfaces {id: name}
  states   [dict(time, node={name: {region: array}}, elem={...}, face={...}), ...]   arrays float32 (rows, components)"""
import os, sys, struct
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'common'))
import xplt as X


def _c(cid, data): return struct.pack('<II', cid, len(data)) + data
def _u(v): return struct.pack('<I', int(v))
def _nm(s): b = s.encode(); return _u(len(b)) + b


def header(pf):
    """bytes of everything before the states"""
    dic = b''
    for sec in (X.DIC_GLOBAL, 0x01022000, X.DIC_NODAL, X.DIC_DOMAIN, X.DIC_SURFACE):
        if sec not in pf['dict']: continue
        dic += _c(sec, b''.join(_c(X.DIC_ITEM, _c(X.DIC_TYPE, _u(i['type'])) + _c(X.DIC_FMT, _u(i['fmt'])) + _c(X.DIC_NAME, i['name'].encode().ljust(64, b'\0'))) for i in pf['dict'][sec]))
    root = _c(X.ROOT, _c(X.HEADER, _c(X.HDR_COMPRESSION, _u(0))) + _c(X.DICTIONARY, dic))
    doms = b''
    for d in pf['domains']:
        hdr = (_c(X.DOM_PART_ID, _u(d['part'])) if d.get('part') is not None else b'') + _c(X.DOM_ELEMS, _u(d['n'])) + _c(X.DOM_NAME, _nm(d.get('name') or ''))
        doms += _c(X.DOMAIN, _c(X.DOMAIN_HDR, hdr) + _c(X.DOM_ELEM_LIST, b''.join(_c(X.ELEMENT, _u(e)) for e in d['elem_ids'])))
    surf = b''.join(_c(X.SURFACE, _c(X.SURFACE_HDR, _c(X.SURFACE_ID, _u(sid)) + _c(X.SURFACE_NAME, _nm(nm)))) for sid, nm in pf['surfaces'].items())
    return struct.pack('<I', 0x00464542) + root + _c(X.MESH, _c(X.DOMAIN_SECTION, doms) + _c(X.SURFACE_SECTION, surf))


def state(pf, st):
    """bytes of one state chunk"""
    data = b''
    for cid, sec, key in ((X.NODE_DATA, X.DIC_NODAL, 'node'), (X.ELEMENT_DATA, X.DIC_DOMAIN, 'elem'), (X.FACE_DATA, X.DIC_SURFACE, 'face')):
        names = [i['name'] for i in pf['dict'].get(sec, [])]; body = b''
        for nm, regs in st.get(key, {}).items():
            vd = b''.join(struct.pack('<II', rid, a.size * 4) + np.ascontiguousarray(a, '<f4').tobytes() for rid, a in regs.items())
            body += _c(X.VAR, _c(X.VAR_ID, _u(names.index(nm) + 1)) + _c(X.VAR_DATA, vd))
        if body or key != 'face': data += _c(cid, body)
    return _c(X.STATE, _c(X.STATE_HEADER, _c(X.STATE_TIME, struct.pack('<f', st['time']))) + _c(X.STATE_DATA, data))


def write(path, pf):
    with open(path, 'wb') as f:
        f.write(header(pf))
        for st in pf['states']: f.write(state(pf, st))


def same(a, b):
    """True when two read() results hold the same dictionary, domains, surfaces and state data (bit for bit)"""
    if a['dict'] != b['dict'] or a['surfaces'] != b['surfaces'] or len(a['domains']) != len(b['domains']) or len(a['states']) != len(b['states']): return False
    for d, e in zip(a['domains'], b['domains']):
        if (d['part'], d['name'], d['n']) != (e['part'], e['name'], e['n']) or not np.array_equal(d['elem_ids'], e['elem_ids']): return False
    for s, t in zip(a['states'], b['states']):
        if s['time'] != t['time']: return False
        for key in ('node', 'elem', 'face'):
            if s[key].keys() != t[key].keys(): return False
            for nm in s[key]:
                if s[key][nm].keys() != t[key][nm].keys() or any(not np.array_equal(s[key][nm][r], t[key][nm][r]) for r in s[key][nm]): return False
    return True


# ---- gpufe result -> plot file --------------------------------------------------------------------------------------------
def _six(T):
    """(E, 3, 3) symmetric -> (E, 6) float32 in the plot-file order xx yy zz xy yz xz"""
    return np.stack([T[:, 0, 0], T[:, 1, 1], T[:, 2, 2], T[:, 0, 1], T[:, 1, 2], T[:, 0, 2]], 1).astype('<f4')


def layout(m):
    """dictionary + domains of a gpufe plot file for the deck m (feb.read): nodal displacement, element stress and Lagrange
    strain; one domain per Elements block of the deck, in deck order (the verdict programs index the domains by that order)"""
    return dict(dict={X.DIC_NODAL: [dict(type=1, fmt=0, name='displacement')],
                      X.DIC_DOMAIN: [dict(type=2, fmt=1, name='stress'), dict(type=2, fmt=1, name='Lagrange strain')]},
                domains=[dict(part=b['mat'], name=b['name'], n=len(b['conn']), elem_ids=b['eid']) for b in m['blocks']],
                surfaces={}, states=[])


def fields(s, x=None, t=None):
    """one plot state of the solver s at the positions x (default: its current state).
    stress: plain mean of the Cauchy stress over the integration points of each element (FEBio plots this mean). The solver
    kernels return the mean weighted by the reference volume of the points, so they are called again in a form that gives
    the plain mean: a kernel without coupling between the points is called once per integration point with that point alone;
    the three-field kernel ('gentps': the pressure comes from Jbar = sum(J w) / V0 over the element) is called with equal
    weights and with V0 scaled by sum(J wbar) / sum(J w), which leaves Jbar and so every point stress unchanged.
    Lagrange strain: plain mean over the integration points of (F^T F - 1) / 2. Rigid blocks carry no element data (as in FEBio)."""
    import torch, kern
    x = s.x if x is None else x; m = s.m['feb']
    num = {(b['name'], int(b['eid'][0])): i + 1 for i, b in enumerate(m['blocks'])}
    with torch.no_grad():
        sig = s.internal(x, want_stress=True)[1]; S, E = {}, {}
        multi = [g for g in s.groups if g.G.shape[1] > 1]; keep = [(g.G, g.w, getattr(g, 'V0', None)) for g in multi]
        try:
            for q in range(max([G.shape[1] for (G, w, V0), g in zip(keep, multi) if g.kind != 'gentps'], default=1 if multi else 0)):
                for g, (G, w, V0) in zip(multi, keep):
                    if g.kind == 'gentps':
                        J = kern.det3(kern.defgrad(x[g.conn], G)); wu = w.mean(1, keepdim=True).expand_as(w).contiguous()
                        g.w = wu; g.V0 = V0 * (J * wu).sum(1) / (J * w).sum(1)
                    else: k = q % G.shape[1]; g.G = G[:, k:k + 1]; g.w = w[:, k:k + 1]
                one = s.internal(x, want_stress=True)[1]
                for g, (G, w, V0) in zip(multi, keep):
                    if g.kind == 'gentps': sig[id(g)] = one[id(g)]
                    elif q < G.shape[1]: sig[id(g)] = one[id(g)] / G.shape[1] + (sig[id(g)] if q else 0)
        finally:
            for g, (G, w, V0) in zip(multi, keep):
                g.G, g.w = G, w
                if V0 is not None: g.V0 = V0
        I = torch.eye(3, dtype=x.dtype, device=x.device)
        for g in s.groups:
            F = kern.defgrad(x[g.conn], g.G); e = (0.5 * (kern.mm3(kern.T3(F), F) - I)).mean(1); sg = sig[id(g)]
            for name, off, n, eid in g.blocks:
                d = num[(name, int(eid[0]))]
                S[d] = _six(sg[off:off + n].cpu().numpy()); E[d] = _six(e[off:off + n].cpu().numpy())
        u = (x - s.X0).cpu().numpy().astype('<f4')
    return dict(time=float(s.t if t is None else t), node={'displacement': {0: u}}, elem={'stress': S, 'Lagrange strain': E}, face={})


class Plot:
    """plot file of a gpufe run: Plot(path, solver), then add(solver) after each accepted increment"""
    def __init__(self, path, s):
        self.pf = layout(s.m['feb']); self.path = path
        with open(path, 'wb') as f: f.write(header(self.pf))

    def add(self, s, x=None, t=None):
        with open(self.path, 'ab') as f: f.write(state(self.pf, fields(s, x, t)))
