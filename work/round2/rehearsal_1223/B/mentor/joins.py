"""Hard parts that share faces, edges or corners (26-neighbour): lobes / feet joined to the frame by mistake show up as fewer parts. usage: python joins.py NAME ..."""
import sys, numpy as np, check_lib as L
from scipy import ndimage
for n in sys.argv[1:]:
    for d in ('0.800', '0.500'):
        F, a, G = L.build(n, d); h = a['hard'] & a['solid']; r = []
        for side in ('s_top', 's_bot'):
            l, c = ndimage.label(G.grid(F, h & (F[side] < 1.3)), np.ones((3, 3, 3))); r.append(sorted([int((l == i).sum()) for i in range(1, c + 1)], reverse=True))
        print(n, d, 'upper', r[0], 'lower', r[1])
