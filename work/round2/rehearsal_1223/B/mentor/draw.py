"""Front-to-back sections as text. usage: python draw.py NAME D y [y ...]   (left = rear; # hard, + soft)"""
import sys, numpy as np, check_lib as L
n, d = sys.argv[1:3]; F, a, G = L.build(n, d); s, h = a['solid'], a['hard']; X, Y = F['x'] - F['cx'], F['y'] - F['cy']
for y in map(float, sys.argv[3:]):
    m = abs(Y - y) < .05; xs = np.unique(X[m].round(2)); print(n, d, 'y', y)
    for k in range(F['K'] - 1, -1, -1): print('%2d ' % k + ''.join((lambda q: '.' if not s[q].any() else '#' if h[q].all() else '+')(m & (abs(X - x) < .05) & (F['layer'] == k)) for x in xs))
