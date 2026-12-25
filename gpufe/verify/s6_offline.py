"""Start-guess study, offline part (processor only; development, no verdict).
What: from the displacement history of a gpufe run, predict the displacement increment of the next deck increment
      and measure the error of the prediction against the increment gpufe accepted.
Why:  a first iterate near the accepted state is the only thing a start-guess model can give the Newton solver. Before
      any solver test, this shows whether a learned predictor is nearer than the classical ones on designs it has not seen.
How:  whole-deck extension runs of tuning designs made with rigid_force_sum (U.npz of gpufe/verify/fit_extract.py, states
      from t = 2.0: release step, rotation step, load window). Predictors of increment k from the two increments before:
        zero  = no prediction (the solver's first iterate today),
        lin   = linear extrapolation of the last increment, scaled by the ratio of the time increments,
        par   = extrapolation of the velocity with the last change of the velocity (quadratic in the displacement),
        mlp   = lin plus a correction from a small per-node network (inputs: the last two node velocities in units of
                the mean node speed, the ratio of the two mean speeds, the deck part, the place inside the part).
      The network is trained on some designs and scored on other designs (every third design of the sorted list; runs of
      the other deck family, names dev_fit4_*, are scored and never trained on). Error of an increment: largest node
      error and root mean square, each divided by the largest node increment. The first increment of each part is
      reported apart (the load changes there, extrapolation is not meant for it).
usage: python3 s6_offline.py [epochs=8]      -> results/gpufe_verify/v2/s6_offline.json (weights: logs/s6/, not tracked)
The stored reports of 2026-12-25 were made by this program from the log folder (only the three path lines differed).
Pass 1 (kept as s6_offline_pass1.json): trained on every increment; the loss did not fall (53.8 against 53.8 for lin alone),
because the first increments of a part gave targets far above the rest. Pass 2 (this file): those increments are left out of the training.
"""
import glob, json, os, sys, time
import numpy as np, torch

HERE = os.path.dirname(os.path.abspath(__file__)); V2 = os.path.abspath(os.path.join(HERE, '../../results/gpufe_verify/v2')); RUNS = os.path.join(V2, 'runs')
EPOCHS = int(dict(a.split('=') for a in sys.argv[1:]).get('epochs', 8)); torch.set_num_threads(1); torch.manual_seed(0); rng = np.random.default_rng(0)
PARTS = ((2.0, 3.0, 'release'), (3.0, 3.5, 'rotation'), (3.5, 9.9, 'window'))


def part_of(t0):
    for i, (a, b, _) in enumerate(PARTS):
        if a - 1e-6 <= t0 < b - 1e-6: return i
    return len(PARTS) - 1


def load(d):
    z = np.load(os.path.join(d, 'U.npz')); t = z['t'].astype(np.float64); U = z['U'].astype(np.float32)
    dt = np.diff(t); V = np.diff(U, axis=0) / dt[:, None, None].astype(np.float32)      # node velocity of every increment
    return t, dt, V


def feats(V, t, dt, k):
    """inputs of the network for increment k (needs k >= 2) at every node, and the scale; all in units of the mean speed."""
    v1, v2 = V[k - 1], V[k - 2]; s = float(np.sqrt((v1 ** 2).sum(1).mean())) + 1e-30; s2 = float(np.sqrt((v2 ** 2).sum(1).mean())) + 1e-30
    p = part_of(t[k]); a, b, _ = PARTS[p]; first = float(part_of(t[k - 1]) != p)
    g = np.zeros(7, np.float32); g[0] = np.log(s2 / s); g[1 + p] = 1; g[4] = (t[k] - a) / (min(b, 4.0) - a); g[5] = first; g[6] = np.log(dt[k] / dt[k - 1])
    X = np.concatenate([v1 / s, v2 / s, np.broadcast_to(g, (len(v1), 7))], 1).astype(np.float32)
    return X, s


def baselines(V, dt, k):
    lin = V[k - 1]; par = V[k - 1] + (V[k - 1] - V[k - 2]) * float((dt[k] + dt[k - 1]) / (dt[k - 1] + dt[k - 2]))
    return dict(zero=np.zeros_like(lin), lin=lin, par=par)


def err(pred_v, true_v):
    e = np.sqrt(((pred_v - true_v) ** 2).sum(1)); d = np.sqrt((true_v ** 2).sum(1)); dm = float(d.max()) + 1e-30
    return float(e.max() / dm), float(np.sqrt((e ** 2).mean()) / dm)


dirs = sorted(d for d in glob.glob(RUNS + '/dev_fit3_p*_ext') + glob.glob(RUNS + '/dev_fit4_p*_ext') if os.path.exists(d + '/U.npz'))
name = lambda d: os.path.basename(d); fam3 = [d for d in dirs if name(d).startswith('dev_fit3_')]; fam4 = [d for d in dirs if name(d).startswith('dev_fit4_')]
held = fam3[2::3]; train = [d for d in fam3 if d not in held]
print('train', [name(d) for d in train], '\nheld', [name(d) for d in held], '\nother family', [name(d) for d in fam4], flush=True)

# ---------------------------------------------------------------- training set: 8000 random nodes + the 2000 nodes with the largest change of velocity, per increment
Xs, Ys = [], []
for d in train:
    t, dt, V = load(d)
    for k in range(2, len(dt)):
        if part_of(t[k - 2]) != part_of(t[k]): continue                                       # pass 2: the first two increments of a part are not trained on (pass 1: their targets, up to 1e3 mean speeds, were the whole loss)
        X, s = feats(V, t, dt, k); y = (V[k] - V[k - 1]) / s                                 # target: correction to lin
        ch = ((V[k - 1] - V[k - 2]) ** 2).sum(1); idx = np.unique(np.concatenate([rng.choice(len(X), 8000, replace=False), np.argpartition(ch, -2000)[-2000:]]))
        Xs.append(X[idx]); Ys.append(y[idx])
X = torch.from_numpy(np.concatenate(Xs)); Y = torch.from_numpy(np.concatenate(Ys)); del Xs, Ys
print('samples', len(X), flush=True)
net = torch.nn.Sequential(torch.nn.Linear(13, 128), torch.nn.SiLU(), torch.nn.Linear(128, 128), torch.nn.SiLU(), torch.nn.Linear(128, 3))
torch.nn.init.zeros_(net[-1].weight); torch.nn.init.zeros_(net[-1].bias)                    # starts as lin exactly
opt = torch.optim.Adam(net.parameters(), 1e-3); sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, EPOCHS * (len(X) // 65536 + 1)); T0 = time.time(); hist = []
for ep in range(EPOCHS):
    perm = torch.randperm(len(X)); tot = 0.0; nb = 0
    for i in range(0, len(X), 65536):
        j = perm[i:i + 65536]; loss = torch.nn.functional.huber_loss(net(X[j]), Y[j], delta=1.0)
        opt.zero_grad(); loss.backward(); opt.step(); sched.step(); tot += float(loss); nb += 1
    hist.append(tot / nb); print(f'epoch {ep} loss {tot / nb:.5f} (lin alone: {float(torch.nn.functional.huber_loss(torch.zeros_like(Y), Y, delta=1.0)):.5f}) {time.time() - T0:.0f} s', flush=True)

# ---------------------------------------------------------------- score on all nodes of every increment
rows = []
for grp, lst in (('train', train), ('held', held), ('other_family', fam4)):
    for d in lst:
        t, dt, V = load(d)
        for k in range(2, len(dt)):
            P = baselines(V, dt, k); Xk, s = feats(V, t, dt, k)
            with torch.no_grad(): P['mlp'] = V[k - 1] + net(torch.from_numpy(Xk)).numpy() * s
            p = part_of(t[k]); r = dict(group=grp, run=name(d), t=float(t[k]), part=PARTS[p][2], first=bool(part_of(t[k - 1]) != p))
            for nm, pv in P.items(): r[nm + '_max'], r[nm + '_rms'] = err(pv, V[k])
            rows.append(r)
        print('scored', name(d), flush=True)
summ = {}
for grp in ('train', 'held', 'other_family'):
    for part in ('release', 'rotation', 'window'):
        for first in (False, True):
            rr = [r for r in rows if r['group'] == grp and r['part'] == part and r['first'] == first]
            if not rr: continue
            e = dict(n=len(rr))
            for nm in ('zero', 'lin', 'par', 'mlp'):
                e[nm] = dict(median_max=float(np.median([r[nm + '_max'] for r in rr])), median_rms=float(np.median([r[nm + '_rms'] for r in rr])),
                             p90_max=float(np.quantile([r[nm + '_max'] for r in rr], 0.9)))
            e['mlp_better_than_lin_max'] = sum(r['mlp_max'] < r['lin_max'] for r in rr); e['mlp_better_than_lin_rms'] = sum(r['mlp_rms'] < r['lin_rms'] for r in rr)
            e['lin_better_than_zero_max'] = sum(r['lin_max'] < r['zero_max'] for r in rr)
            summ[f"{grp}/{part}/{'first' if first else 'later'}"] = e
            print(f"{grp:13s} {part:9s} {'first' if first else 'later'} n={e['n']:4d}  median largest-node error / largest increment: " +
                  '  '.join(f"{nm} {e[nm]['median_max']:.3f}" for nm in ('zero', 'lin', 'par', 'mlp')) + '   rms: ' +
                  '  '.join(f"{nm} {e[nm]['median_rms']:.4f}" for nm in ('zero', 'lin', 'par', 'mlp')) + f"   mlp<lin (max) {e['mlp_better_than_lin_max']}/{e['n']}", flush=True)
json.dump(dict(what='start-guess study, offline part; development, no verdict', train=[name(d) for d in train], held=[name(d) for d in held], other_family=[name(d) for d in fam4],
               samples=len(X), epochs=EPOCHS, loss=hist, train_wall_s=time.time() - T0, summary=summ, rows=rows), open(os.path.join(V2, 's6_offline.json'), 'w'))
os.makedirs(os.path.join(V2, 'logs/s6'), exist_ok=True); torch.save(net.state_dict(), os.path.join(V2, 'logs/s6/s6_offline_net.pt')); print('written', os.path.join(V2, 's6_offline.json'))
