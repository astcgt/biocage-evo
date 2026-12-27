"""Pictures and separation checks. usage: python view.py NAME d  (h hard, s soft, . void; top view of layer k = left picture faces; side cut at |y| = given)"""
import sys, json, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EVO = os.path.abspath(HERE + '/../../../../..'); sys.path.insert(0, EVO + '/ops'); import geom_compile as G
def load(n, d='0.500'):
    s = json.load(open(f'{HERE}/{n}.spec.json')); s['base_mesh'] = s['base_mesh'].replace('0.800', d); _, a = G.compile_spec(s); return G.fields(np.load(G.base_path(s), allow_pickle=True)), a
def pic(n, d, y):
    F, a = load(n, d); c = np.full((F['gi'].max() + 1, F['gj'].max() + 1, F['K']), ' '); c[F['gi'], F['gj'], F['layer']] = np.where(a['solid'], np.where(a['hard'], '#', '+'), '.')
    J = int(round((y + 5.7) / .2)); print(n, d, 'top view of the lower face (up = front)  |  mid-height'); m = F['K'] // 2
    for i in range(c.shape[0])[::-1]: print(f'{-4.28 + .2 * i:5.1f} ' + ''.join(c[i, :, 0]) + '  ' + ''.join(c[i, :, m]))
    print(f'side cut y = {y} (left = front)')
    for k in range(F['K'])[::-1]: print('      ' + ''.join(c[::-1, J, k]))
if __name__ == '__main__': pic(sys.argv[1], sys.argv[2], float(sys.argv[3]))
