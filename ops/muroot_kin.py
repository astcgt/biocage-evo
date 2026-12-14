"""MUROOT post-read check (2026-12-14 22:4x, after the read; not in the pre-registration): the onset mode of ops/muroot.py measures the
top-face slip against the C3 rigid pot motion extrapolated to the face, and the bottom-face slip against the mean of all C4 endplate
nodes. If the C3 bone between the pot and its endplate deforms, s_top is inflated. Here both faces are measured against the bone
surface itself: for each cage top-face node the nearest node of surface C3_endplate (reference configuration), for each bottom-face
node the nearest node of C4_endplate. s = |change, hold start -> onset, of mean(cage face nodes) - mean(paired endplate nodes)| (in plane).
Same states, same thresholds (r >= 0.8 bottom one-face, r <= 0.2 top one-face) as ops/muroot.py.
usage: python ops/muroot_kin.py [--jobs N]   -> results/method/fric/muroot_kin.json
"""
import os, sys, json, argparse, numpy as np, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import muroot as M
from scipy.spatial import cKDTree
OUT = os.path.join(M.E, 'results/method/fric/muroot_kin.json')


def surface_nodes(root, name):
    s = next(s for s in root.iter('Surface') if s.get('name') == name)
    return np.unique([int(v) for f in s for v in f.text.split(',')])


def window(args):
    key, wd, th, to = args
    try:
        root = ET.parse(os.path.join(wd, 'case.feb')).getroot(); G = M.geometry(wd); X = G['X']
        pair = {}
        for side, surf in (('top', 'C3_endplate'), ('bot', 'C4_endplate')):
            bone = surface_nodes(root, surf); tree = cKDTree(np.array([X[i] for i in bone]))
            cage = G['fnodes'][side]; dist, idx = tree.query(np.array([X[i] for i in cage]))
            pair[side] = (cage, bone[idx], float(np.median(dist)))
        S = M.read_states(os.path.join(wd, 'case.xplt'), [th, to])['states']
        sh, so = M.e3.state_at(S, th), M.e3.state_at(S, to)
        U = lambda st: next(iter(st['node']['displacement'].values()))
        Uh, Uo = U(sh), U(so); out = {}
        for side, (cage, bone, md) in pair.items():
            rel = lambda Ux: Ux[cage - 1].mean(0) - Ux[bone - 1].mean(0)
            out[f's_{side}_mm'] = float(np.linalg.norm((rel(Uo) - rel(Uh))[:2])); out[f'pair_dist_median_{side}_mm'] = md
        r = out['s_bot_mm'] / (out['s_top_mm'] + out['s_bot_mm'])
        out.update(r=r, mode='bottom one-face' if r >= 0.8 else ('top one-face' if r <= 0.2 else 'both faces'))
        return key, out
    except Exception as ex: return key, dict(error=repr(ex))


def main(jobs):
    rows = json.load(open(M.OUT))['windows']; tasks = []
    for k, v in rows.items():
        if v.get('mu_onset') is None: continue
        p, w = k.split('/'); mj = json.load(open(os.path.join(M.E, f'results/method/muramp/pilot_murampr__{p}__{w}.json')))
        tasks.append((k, os.path.join(M.R, mj['window_dir']), mj['t_hold_state'], mj['t_onset_state']))
    from multiprocessing import Pool
    with Pool(jobs) as pool: res = dict(pool.map(window, tasks, chunksize=1))
    for k in res: res[k]['muroot_mode'] = rows[k]['fric'].get('mode'); res[k]['muroot_r'] = rows[k]['fric'].get('r')
    fe = [v for k, v in res.items() if 'LB' not in k]
    summ = dict(one_face_flex_ext=sum(1 for v in fe if v.get('mode', '').endswith('one-face')), n_flex_ext=len(fe),
                changed=[k for k, v in res.items() if v.get('mode') != v['muroot_mode']])
    json.dump(dict(_meta=dict(note=__doc__.split('\n')[0], summary=summ), windows=res), open(OUT, 'w'), indent=1)
    print(json.dumps(summ, indent=1))
    for k, v in res.items(): print(k, v.get('mode'), round(v.get('r', -1), 2), 'was', v['muroot_mode'], round(v['muroot_r'], 2), v.get('error', ''))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--jobs', type=int, default=6); main(ap.parse_args().jobs)
