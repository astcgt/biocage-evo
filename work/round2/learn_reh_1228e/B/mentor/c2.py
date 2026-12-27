"""Lists the void face elements the compiler counts as contact over a void (check C2). usage: python c2.py NAME d"""
import sys, json, numpy as np, view
G = view.G; s = json.load(open(f'{view.HERE}/{sys.argv[1]}.spec.json')); s['base_mesh'] = s['base_mesh'].replace('0.800', sys.argv[2]); b = np.load(G.base_path(s), allow_pickle=True); _, a = G.compile_spec(s); F = G.fields(b)
cn = np.zeros(len(b['Q']), bool); cn[np.unique(b['hexes'][a['solid']])] = True
for k, sl in ((F['K'] - 1, slice(4, 8)), (0, slice(0, 4))):
    e = np.where((F['layer'] == k) & ~a['solid'])[0]; e = e[cn[b['hexes'][e][:, sl]].all(1)]; print('layer', k, [(round(float(F['x'][i] - F['cx']), 1), round(float(F['y'][i] - F['cy']), 1)) for i in e])
