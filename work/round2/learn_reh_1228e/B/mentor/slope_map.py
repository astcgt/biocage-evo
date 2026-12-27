"""Gap-slope map of both base meshes: change of the gap height per mm towards the rear (+ opens towards the cord, - narrows), smoothed over 3 x 3 columns, by x row and |y| bin.
usage: python slope_map.py > slope_map.out"""
import warnings, numpy as np, view
warnings.simplefilter('ignore'); G = view.G
def rate(F):
    H = np.full((F['gi'].max() + 3, F['gj'].max() + 3), np.nan); H[F['gi'] + 1, F['gj'] + 1] = F['hcol']
    g = np.nanmean([(H[2:, 1:-1] - H[1:-1, 1:-1]) / .2, (H[1:-1, 1:-1] - H[:-2, 1:-1]) / .2], axis=0); P = np.pad(g, 1, constant_values=np.nan)
    s = np.nanmean([P[1 + a:P.shape[0] - 1 + a, 1 + b:P.shape[1] - 1 + b] for a in (-1, 0, 1) for b in (-1, 0, 1)], axis=0); return -s[F['gi'], F['gj']]
if __name__ == '__main__':
    for d in ('0.500', '0.800'):
        F = G.fields(np.load(G.base_path(dict(base_mesh=f'human_study/al/meshes/cage_A_axial_mix_d{d}.npz')), allow_pickle=True)); m = F['layer'] == 0; X, Y, R, D = F['x'][m] - F['cx'], abs(F['y'][m] - F['cy']), rate(F)[m], F['dout'][m]
        print(f'== height {d}: columns {m.sum()}, narrowing by more than 0.035: {(R < -.035).sum()} ({(R < -.035).mean():.1%}), within +-0.035: {(abs(R) <= .035).sum()}, of the narrowing ones at least 1 mm inside the outline: {((R < -.035) & (D > 1)).sum()}')
        print('   x     |y| bins of 0.6 mm from 0: gap change per mm towards the rear x 1000')
        for i in np.unique(X.round(2)):
            q = np.isclose(X, i, atol=.02); print(f'{i:6.2f} ', ' '.join(f'{1000 * R[q & (Y >= a) & (Y < a + .6)].mean():5.0f}' if (q & (Y >= a) & (Y < a + .6)).any() else '    .' for a in np.arange(0, 6, .6)))
