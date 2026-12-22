"""V1, part 'nodes against FEBio': the mesh that FEBio wrote to its plot file against the mesh that gpufe reads.
Picture: two builders got the same drawing; FEBio's finished frame is measured (the mesh section of case.xplt, written by
FEBio from the model it built) and laid over the frame gpufe built from the same drawing (feb.read of case.feb).
Compared per run folder (case.feb and case.xplt of the same FEBio run):
  nodes        count, ids 1..N in order, and every coordinate: the plot file holds single precision, so the reader's
               double value rounded to single precision must be the same number, bit for bit
  blocks       every element block of the reader has a plot domain of the same name with the same material number,
               the same element ids and the same node list of every element
  springs      the plot domains that are not element blocks (FEBio writes each spring set as a domain without a name, in
               the order of the deck) against the discrete sets of the reader, in order: the same node pairs
Controls (the reader side changed on purpose in the first folder; each must be reported): one coordinate moved by 1e-5 of
its value; two nodes of one element swapped; the material number of one block changed; one spring given another end node.
Not covered: the points of the load curves and the node sets / surfaces (the plot file has no curves; its surface section
is not read here).
PASS: 0 differences in every folder and all four controls reported.
usage: python v01f_mesh_plot.py <tag> <case.feb | @list> [...]      (list lines: case.feb[=anything]; case.xplt is taken beside case.feb)"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, copy, struct, time, numpy as np
from prov import provenance, save, ROOT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
sys.path[:0] = [ROOT]
import feb
from common import xplt
REL = lambda p: os.path.relpath(os.path.abspath(p), os.path.dirname(ROOT))
MESH, NODE_SECTION, NODE_COORDS = 0x01040000, 0x01041000, 0x01041200


def plot_mesh(path):
    raw = open(path, 'rb').read(); out = dict(domains=[])
    for cid, d in xplt.chunks(raw[4:]):
        if cid == xplt.STATE: break
        if cid != MESH: continue
        for c3, d3 in xplt.chunks(d):
            if c3 == NODE_SECTION:
                a = np.frombuffer(xplt.find(d3, NODE_COORDS)[0], dtype=np.dtype([('id', '<i4'), ('x', '<f4', 3)])); out['ids'] = a['id'].copy(); out['x'] = a['x'].copy()
            elif c3 == xplt.DOMAIN_SECTION:
                for c4, dom in xplt.chunks(d3):
                    if c4 != xplt.DOMAIN: continue
                    hdr = {c5: d5 for c5, d5 in xplt.chunks(xplt.find(dom, xplt.DOMAIN_HDR)[0])}
                    rec = [e for c6, e in xplt.chunks(xplt.find(dom, xplt.DOM_ELEM_LIST)[0]) if c6 == xplt.ELEMENT]
                    n = len(rec[0]) // 4 if rec else 0; arr = np.frombuffer(b''.join(rec), '<i4').reshape(-1, n) if rec else np.zeros((0, 1), int)
                    out['domains'].append(dict(name=xplt._name(hdr[xplt.DOM_NAME]) if xplt.DOM_NAME in hdr else '', part=struct.unpack('<I', hdr[xplt.DOM_PART_ID])[0],
                                               eid=arr[:, 0].copy(), conn=arr[:, 1:].copy()))
    return out


def compare(F, P):
    bad = []; n = dict(nodes=0, coords=0, elements=0, springs=0)
    N = len(F['X']); n['nodes'] = N
    if len(P['ids']) != N or not np.array_equal(P['ids'], np.arange(1, N + 1)): bad.append(('nodes', f"{len(P['ids'])} plot nodes, {N} read"))
    else:
        d = int((F['X'].astype(np.float32) != P['x']).sum()); n['coords'] = 3 * N
        if d: bad.append(('coords', f'{d} of {3 * N} coordinates differ'))
    dom = {}
    for q in P['domains']: dom.setdefault(q['name'], []).append(q)
    for b in F['blocks']:
        q = dom.pop(b['name'], None); n['elements'] += len(b['conn'])
        if q is None or len(q) != 1: bad.append(('blocks', f"block {b['name']}: {0 if q is None else len(q)} plot domains of this name")); continue
        q = q[0]
        if q['part'] != b['mat']: bad.append(('blocks', f"block {b['name']}: material {b['mat']}, plot part {q['part']}"))
        if q['conn'].shape != b['conn'].shape or not np.array_equal(q['eid'], b['eid']): bad.append(('blocks', f"block {b['name']}: {q['conn'].shape} plot elements / ids, {b['conn'].shape} read"))
        else:
            d = int((q['conn'] != b['conn']).any(1).sum())
            if d: bad.append(('blocks', f"block {b['name']}: {d} elements with other nodes"))
    left = [q for q in P['domains'] if q['name'] in dom]; sets = [(d_['set'], F['discrete_sets'][d_['set']]) for d_ in F['discrete']]     # what is left: springs,
    n['springs'] = sum(len(q['conn']) for q in left)                    # written by FEBio without a name, in the order of the deck
    if len(left) != len(sets): bad.append(('springs', f'{len(left)} plot domains that are not blocks, {len(sets)} discrete sets in use'))
    else:
        for q, (name, S) in zip(left, sets):
            if q['conn'].shape != S.shape or not np.array_equal(q['conn'], S): bad.append(('springs', f'discrete set {name}: node pairs differ'))
    return n, bad


def controls(F, P):
    out = {}
    G = copy.deepcopy(F); G['X'][7, 1] *= 1 + 1e-5; out['coordinate'] = [c for c, _ in compare(G, P)[1]]
    G = copy.deepcopy(F); c = G['blocks'][0]['conn'][3]; c[0], c[1] = c[1], c[0]; out['element_nodes'] = [c for c, _ in compare(G, P)[1]]
    G = copy.deepcopy(F); G['blocks'][0]['mat'] += 1; out['material'] = [c for c, _ in compare(G, P)[1]]
    used = [d_['set'] for d_ in F['discrete']]
    if used: G = copy.deepcopy(F); G['discrete_sets'][used[0]][0, 1] += 1; out['spring'] = [c for c, _ in compare(G, P)[1]]
    want = dict(coordinate='coords', element_nodes='blocks', material='blocks', spring='springs')
    return {k: dict(reported=v, fired=v == [want[k]]) for k, v in out.items()}


tag = sys.argv[1]; paths = []
for a in sys.argv[2:]:
    if a.startswith('@'): paths += [l.split('=')[0].strip() for l in open(a[1:]) if l.strip() and not l.startswith('#')]     # paths as seen from gpufe/verify
    else: paths.append(a)
cases = []; tot = dict(nodes=0, coords=0, elements=0, springs=0); nbad = 0; ctl = None; unread = 0
for i, p in enumerate(paths):
    t0 = time.time(); xp = os.path.join(os.path.dirname(p), 'case.xplt'); c = dict(case=REL(p))
    try:
        F = feb.read(p); P = plot_mesh(xp); n, bad = compare(F, P); c.update(compared=n, differences=[dict(cls=a, what=b) for a, b in bad[:20]], n_differences=len(bad))
        for k in tot: tot[k] += n[k]
        nbad += len(bad)
        if ctl is None: ctl = controls(F, P)
    except (OSError, KeyError, IndexError, ValueError, struct.error) as ex: c.update(unread=f'{type(ex).__name__}: {str(ex)[:150]}'); unread += 1
    c['wall_s'] = round(time.time() - t0, 1); cases.append(c)
    print(c['case'], c.get('compared'), 'differences', c.get('n_differences'), c.get('unread', ''), flush=True)
    for dd in c.get('differences', [])[:3]: print('   ', dd, flush=True)
rep = dict(prov=provenance([]), n_cases=len(cases), compared=tot, differences=nbad, unread=unread, controls=ctl, cases=cases)
rep['prov']['inputs_listed'] = len(paths)                               # the decks are named per case; hashing 110 x 2 large files is left out
rep['pass'] = nbad == 0 and unread == 0 and ctl is not None and len(ctl) == 4 and all(v['fired'] for v in ctl.values())
print(save('v01f_mesh_plot_' + tag, rep)); print('compared', tot, 'differences', nbad, 'unread', unread, 'controls', {k: v['fired'] for k, v in (ctl or {}).items()}); print('PASS' if rep['pass'] else 'FAILED')
