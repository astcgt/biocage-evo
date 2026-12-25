"""The frozen rule of the second screen check (results/gpufe_verify/v2/GPUFE_SCREEN2_PREREGISTRATION.md): constants and
pure functions, used by the read program and the list builder. No solve, no file access.
The first registration (fit_screen_rule.py) is void and stays as it was; from it only the functions that hold no guard
are taken (run_state, window) with their patterns. settle and verdict are written anew here with the new guards."""
import re
from fit_screen_rule import run_state as _run_state, window, MACHINE, NO_SNAPSHOT, KIND, SHORT, OPTIONS   # none of these reads a guard
G_POST = 0.06          # mm: guard below the lower grey limit of the posterior displacement (fit_screen2_guard.py)
G_U = 0.12             # mm: guard below the limit of the horizontal displacement (fit_screen2_guard.py)
LIM_POST = 0.45        # mm: lower grey limit of the verdict chain (posterior displacement)
LIM_U = 1.0            # mm: limit of the verdict chain (horizontal displacement)
NET_FACTOR = 2.0       # the FEBio wall time of the settled designs must exceed this many times the gpufe wall time of all runs
MIN_ANSWERED = 24      # per quantity: fewer test windows with a FEBio value and a gpufe answer than this -> the guards are not tested
MU_SCOPE = '0.3'       # friction coefficient of the production verdict and of every guard-setting window: a window of another value is listed, not tested
BREAKER = 3            # this many windows in a row (run order of one lane) that end without an answer for a cause other than the machine: no new run
QUANTITY = dict(extension='post_mm', flexion='u_h_mm'); GUARD = dict(extension=G_POST, flexion=G_U); LIMIT = dict(extension=LIM_POST, flexion=LIM_U)
ENVIRONMENT = re.compile(r'No space left on device|Disk quota exceeded|Input/output error|PermissionError', re.I)   # the machine's doing, like MACHINE


def family(d):
    """deck family of a design, from the FEBio sets of its windows (fit_split.json)"""
    s = [w['set'] for w in d['windows'].values() if w]
    if any(x.startswith('physio') for x in s): return 'physio'
    if any(x.startswith('pilot_mu03') and x.endswith('N') for x in s): return 'mu03N'
    if any(x.startswith('pilot_mu03') for x in s): return 'mu03'
    return 'g56' if any(x.startswith('pilot_g56') for x in s) else 'other'


def run_windows(d):
    """the windows of a design that are run: those with a FEBio value at the registered kind of evaluation point"""
    return [w for w in ('extension', 'flexion') if d['windows'][w] and d['windows'][w]['eval_point'] == KIND[w]]


def order(sp, group, only=None):
    """run order of a group: the first design (by id) of each deck family, then the rest by id. Lane a takes the even
    places, lane b the odd ones, so the first two designs of each lane cover the four families."""
    P = sorted(p for p in sp['groups'][group] if run_windows(sp['designs'][p]) and (not only or p in only)); head = []
    for k in ('g56', 'mu03', 'mu03N', 'physio'):
        f = next((p for p in P if family(sp['designs'][p]) == k), None)
        if f: head.append(f)
    return head + [p for p in P if p not in head]


def run_state(run, read, kind):
    """as fit_screen_rule.run_state, with a stop of the file system counted as a machine stop"""
    if run is not None and ENVIRONMENT.search(str(run.get('stop'))): return 'machine stop', None, None
    return _run_state(run, read, kind)


def settle(e, f):
    """e, f: (state, post, u_h) of the two windows -> True when the design is settled as pass"""
    if e[0] != 'answer' or f[0] != 'answer': return False
    return max(e[1], f[1]) < LIM_POST - G_POST and max(e[2], f[2]) < LIM_U - G_U


def under_read(w):
    """w: dict with window, state, febio, gpufe (values of the window's own quantity) -> FEBio - gpufe, or None when
    the window has no FEBio value at the registered kind of evaluation point, no gpufe answer, or a deck outside the
    scope (key in_scope False: its friction coefficient is not MU_SCOPE)"""
    if w.get('in_scope') is False or w['state'] != 'answer' or w['febio'] is None or w['gpufe'] is None: return None
    return w['febio'] - w['gpufe']


def room(w):
    """the under-read a window may have before its guard is used up: the guard, plus the distance of the FEBio value
    above the limit (amendment 1 of the registration). The guard is the bound of the under-read AT the limit; the
    under-read grows with the FEBio value, and a window above the limit is let through wrongly only when the under-read
    exceeds the guard plus that distance. Below the limit the room is the guard itself."""
    return GUARD[w['window']] + max(0.0, w['febio'] - LIMIT[w['window']])


def guard_test(wins):
    """-> (windows whose under-read exceeds their room, number of tested windows per window kind)"""
    over = []; n = dict(extension=0, flexion=0)
    for w in wins:
        u = under_read(w)
        if u is None: continue
        n[w['window']] += 1
        if u > room(w): over.append(f"{w['design']} {w['window']}: under-read {u:.4f} mm > {room(w):.4f} mm (guard {GUARD[w['window']]} mm, FEBio value {w['febio']:.4f} mm)")
    return over, n


def verdict(rows, wins, febio_wall_settled, gpufe_wall):
    """rows: one dict per design (design, febio_verdict, settled, ext_state, fle_state); wins: one dict per window
    (design, window, state, febio, gpufe) -> (verdict word, reason). Order of the tests = order of precedence."""
    cnt = [r for r in rows if r['febio_verdict'] in ('pass', 'grey', 'fail')]
    unsafe = [r['design'] for r in cnt if r['settled'] and r['febio_verdict'] != 'pass']
    if unsafe: return '不通過', f'unsafe settle: {unsafe}'
    over, n = guard_test(wins)
    if over: return '不通過', 'guard exceeded: ' + '; '.join(over)
    notrun = [r['design'] for r in cnt if 'not run' in (r['ext_state'], r['fle_state'])]
    if notrun: return '算不出', f'windows not run: {notrun}'
    if min(n.values()) < MIN_ANSWERED: return '無法判定', f'guards tested on too few windows: {n} (needed {MIN_ANSWERED} of each kind)'
    if febio_wall_settled > NET_FACTOR * gpufe_wall: return '通過', f'no unsafe settle, no guard exceeded on {n}; FEBio wall of the settled designs {febio_wall_settled:.0f} s > {NET_FACTOR:g} x gpufe wall {gpufe_wall:.0f} s'
    return '不通過', f'FEBio wall of the settled designs {febio_wall_settled:.0f} s <= {NET_FACTOR:g} x gpufe wall {gpufe_wall:.0f} s'


def breaker(states):
    """states: window states of one lane in run order (started runs only, first runs, no '_r2') -> True when the last
    BREAKER of them all ended without an answer for a cause other than the machine"""
    bad = ('no answer', 'no snapshot', 'not started')
    return len(states) >= BREAKER and all(s in bad for s in states[-BREAKER:])


def selftest():
    ok = ({'stop': 'finished'}, {'gpufe': {'post_mm': 0.30, 'u_h_mm': 0.31, 'eval_point': 'ROM'}}); mach = ({'stop': "RuntimeError('CUDA out of memory')"}, None)
    disk = ({'stop': "OSError(28, 'No space left on device')"}, None); slv = ({'stop': "RuntimeError('Newton not converged')"}, None)
    S = lambda pair, kind='ROM': run_state(pair[0], pair[1], kind); none = ('not started', None, None)
    assert S(ok)[0] == 'answer' and S(ok, '1.5Nm')[0] == 'no answer' and S(slv)[0] == 'no answer' and S(mach)[0] == 'machine stop' and S(disk)[0] == 'machine stop' and S((None, None))[0] == 'not started'
    assert window(S(disk), S(ok))[0] == 'answer' and window(S(disk), none)[0] == 'not run' and window(S(slv), none)[0] == 'no answer'
    A = lambda post, uh: ('answer', post, uh)
    assert (G_POST, G_U, LIM_POST, LIM_U) == (0.06, 0.12, 0.45, 1.0)
    assert settle(A(0.3895, 0.3895), A(-0.2, 0.2)) and not settle(A(0.3905, 0.3905), A(-0.2, 0.2)) and not settle(A(0.395, 0.395), A(-0.2, 0.2))   # the first rule settled 0.395
    assert settle(A(0.30, 0.30), A(-0.8795, 0.8795)) and not settle(A(0.30, 0.30), A(-0.8805, 0.8805)) and not settle(A(0.30, 0.30), A(-0.89, 0.89))   # the first rule settled 0.89
    assert not settle(A(0.3, 0.3), ('no answer', None, None)) and not settle(('not run', None, None), A(-0.2, 0.2))
    W = lambda w, fe, gp, st='answer', d='x': dict(design=d, window=w, state=st, febio=fe, gpufe=gp)
    assert under_read(W('flexion', 0.9, 0.85)) is not None and under_read(W('flexion', None, 0.85)) is None and under_read(W('flexion', 0.9, None, 'no answer')) is None
    assert guard_test([W('extension', 0.45, 0.3905), W('flexion', 0.9, 0.7805)])[0] == [] and len(guard_test([W('extension', 0.45, 0.3895)])[0]) == 1 and len(guard_test([W('flexion', 0.9, 0.7795)])[0]) == 1
    assert abs(room(W('extension', 0.30, 0.3)) - 0.06) < 1e-12 and abs(room(W('extension', 0.598, 0.5)) - 0.208) < 1e-12 and abs(room(W('flexion', 0.9, 0.8)) - 0.12) < 1e-12 and abs(room(W('flexion', 1.05, 0.9)) - 0.17) < 1e-12
    assert guard_test([W('extension', 0.813, 0.74), W('extension', 0.598, 0.395), W('flexion', 1.05, 0.89)])[0] == []          # above the limit: an under-read above the guard that leaves the window on the right side
    assert len(guard_test([W('extension', 0.598, 0.385)])[0]) == 1 and len(guard_test([W('flexion', 1.05, 0.87)])[0]) == 1      # above the limit and read below limit - guard
    assert under_read(dict(W('extension', 0.5, 0.3), in_scope=False)) is None and under_read(dict(W('extension', 0.5, 0.3), in_scope=True)) is not None
    assert guard_test([dict(W('extension', 0.5, 0.3), in_scope=False)]) == ([], dict(extension=0, flexion=0))          # a window outside the scope is not tested
    assert guard_test([W('extension', 0.30, 0.40), W('flexion', 0.5, 0.9)])[0] == []                                    # an over-read never fails the guard test
    R = lambda v, s, e='answer', f='answer': dict(design='x', febio_verdict=v, settled=s, ext_state=e, fle_state=f)
    full = [W('extension', 0.30, 0.29)] * MIN_ANSWERED + [W('flexion', 0.50, 0.48)] * MIN_ANSWERED; few = full[:-1]
    V = lambda rows, wins, a, b: verdict(rows, wins, a, b)[0]
    assert V([R('pass', True), R('fail', False)], full, 3000, 1000) == '通過' and V([R('pass', True), R('fail', False)], full, 2000, 1000) == '不通過'
    assert V([R('pass', True), R('grey', True)], full, 9e9, 1) == '不通過'                                                # unsafe settle comes first
    assert V([R('pass', True)], full + [W('flexion', 0.9, 0.7)], 9e9, 1) == '不通過'                                      # guard exceeded, even with a full yield
    assert V([R('pass', True), R('grey', False, 'not run')], full + [W('extension', 0.5, 0.3)], 9e9, 1) == '不通過'       # guard exceeded comes before 'not run'
    assert V([R('pass', True), R('grey', False, 'not run')], full, 9e9, 1) == '算不出' and V([R('pass', True), R('open', True, 'not run')], full, 3000, 1000) == '通過'
    assert V([R('pass', True)], few, 9e9, 1) == '無法判定' and V([R('pass', True), R('pass', False, 'not run')], few, 9e9, 1) == '算不出'
    assert V([R('pass', True)], full + [W('flexion', None, 0.2)] + [W('extension', 0.9, None, 'no answer')], 3000, 1000) == '通過'  # windows without a pair are not tested
    assert breaker(['answer', 'no answer', 'no snapshot', 'no answer']) and not breaker(['no answer', 'no snapshot', 'answer']) and not breaker(['no answer', 'no snapshot'])
    assert not breaker(['no answer', 'no snapshot', 'acknowledged']) and not breaker(['no answer', 'acknowledged', 'no answer', 'no snapshot'])
    assert not breaker(['no answer', 'machine stop', 'no answer', 'no snapshot']) and breaker(['machine stop', 'no answer', 'no snapshot', 'not started'])
    win = lambda st, ev: dict(set=st, eval_point=ev); des = lambda e, f: dict(windows=dict(extension=e, flexion=f))
    sp = dict(groups=dict(t=['p9', 'p5', 'p7', 'p3', 'p1', 'p8']), designs=dict(
        p1=des(win('pilot_g56Gr', 'ROM'), win('pilot_g56Grdt', '1.5Nm')), p3=des(win('pilot_mu03Grdt', 'ROM'), win('pilot_mu03Gr', '1.5Nm')), p5=des(None, win('pilot_mu03GrN', '1.5Nm')),
        p7=des(win('physio_relG', 'ROM'), win('physio_relGr', None)), p8=des(win('pilot_g56Gr', 'ROM'), win('pilot_g56Gr', '1.5Nm')), p9=des(win('pilot_mu03Gr', None), win('pilot_mu03Gr', None))))
    assert [family(sp['designs'][p]) for p in ('p1', 'p3', 'p5', 'p7')] == ['g56', 'mu03', 'mu03N', 'physio']
    assert run_windows(sp['designs']['p5']) == ['flexion'] and run_windows(sp['designs']['p7']) == ['extension'] and run_windows(sp['designs']['p9']) == []
    assert order(sp, 't') == ['p1', 'p3', 'p5', 'p7', 'p8'] and order(sp, 't', only=['p8', 'p3']) == ['p8', 'p3']
    return True
