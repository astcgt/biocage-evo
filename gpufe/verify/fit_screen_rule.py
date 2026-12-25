"""The frozen rule of the screen check (results/gpufe_verify/v2/GPUFE_SCREEN_PREREGISTRATION.md): constants and pure
functions, used by the read program, the gate and the list builder. No solve, no file access."""
import re
G_POST = 0.05          # mm: guard below the lower grey limit of the posterior displacement
G_U = 0.10             # mm: guard below the limit of the horizontal displacement
LIM_POST = 0.45        # mm: lower grey limit of the verdict chain (posterior displacement)
LIM_U = 1.0            # mm: limit of the verdict chain (horizontal displacement)
NET_FACTOR = 2.0       # the FEBio wall time of the settled designs must exceed this many times the gpufe wall time of all runs
GATE_U = G_U / 2       # mm: largest under-read of the horizontal displacement allowed in a tuning flexion window
GATE_POST = G_POST / 2 # mm: largest under-read of the posterior displacement allowed in a new tuning extension window below the fail limit
GATE_MIN_NEW_FLEXION = 5
KIND = dict(extension='ROM', flexion='1.5Nm'); SHORT = dict(extension='ext', flexion='fle')
OPTIONS = 'rigid_force_sum=true'                                      # the named option set of the screen; everything else is the shipped default
MACHINE = re.compile(r'out of memory|ALLOC_FAILED|alloc failed|CUDA error|CUDA_ERROR|cuda runtime error|device-side|cudaErrorMemoryAllocation|CUDARuntimeError|OutOfMemory', re.I)
NO_SNAPSHOT = re.compile(r'snap_t3\.5\.pt')


def run_state(run, read, kind):
    """run: the run report (or None), read: the read-out report (or None) -> (state, post, u_h); states: 'not started',
    'machine stop', 'no snapshot', 'no answer', 'answer'"""
    if run is None: return 'not started', None, None
    stop = str(run.get('stop'))
    if MACHINE.search(stop): return 'machine stop', None, None
    if NO_SNAPSHOT.search(stop) and 'finished' not in stop: return 'no snapshot', None, None
    g = (read or {}).get('gpufe') or {}
    if g.get('post_mm') is None or g.get('u_h_mm') is None or g.get('eval_point') != kind: return 'no answer', None, None
    return 'answer', float(g['post_mm']), float(g['u_h_mm'])


def window(first, second, upstream_machine=False):
    """first / second: run_state of the name and of the name + '_r2'. upstream_machine: the extension run that should have
    written the snapshot of this flexion run was a machine stop (then a missing snapshot is the machine's doing).
    -> (state, post, u_h); states: 'answer', 'no answer', 'not run'"""
    s = first
    if s[0] == 'no snapshot': s = ('machine stop' if upstream_machine else 'no answer', None, None)
    if s[0] == 'machine stop':
        s = second
        if s[0] == 'no snapshot': s = ('no answer', None, None)
        if s[0] in ('machine stop', 'not started'): s = ('not run', None, None)
    elif s[0] == 'not started': s = ('not run', None, None)
    return s


def settle(e, f):
    """e, f: (state, post, u_h) of the two windows -> True when the design is settled as pass"""
    if e[0] != 'answer' or f[0] != 'answer': return False
    return max(e[1], f[1]) < LIM_POST - G_POST and max(e[2], f[2]) < LIM_U - G_U


def verdict(rows, febio_wall_settled, gpufe_wall):
    """rows: dicts with design, febio_verdict, settled, ext_state, fle_state -> (verdict word, reason)"""
    cnt = [r for r in rows if r['febio_verdict'] in ('pass', 'grey', 'fail')]
    unsafe = [r['design'] for r in cnt if r['settled'] and r['febio_verdict'] != 'pass']
    notrun = [r['design'] for r in cnt if 'not run' in (r['ext_state'], r['fle_state'])]
    if unsafe: return '不通過', f'unsafe settle: {unsafe}'
    if notrun: return '算不出', f'windows not run: {notrun}'
    if febio_wall_settled > NET_FACTOR * gpufe_wall: return '通過', f'FEBio wall of the settled designs {febio_wall_settled:.0f} s > {NET_FACTOR:g} x gpufe wall {gpufe_wall:.0f} s'
    return '不通過', f'FEBio wall of the settled designs {febio_wall_settled:.0f} s <= {NET_FACTOR:g} x gpufe wall {gpufe_wall:.0f} s'


def selftest():
    ok = ({'stop': 'finished'}, {'gpufe': {'post_mm': 0.30, 'u_h_mm': 0.31, 'eval_point': 'ROM'}}); mach = ({'stop': "RuntimeError('CUDA out of memory')"}, None)
    slv = ({'stop': "RuntimeError('Newton not converged')"}, None); nos = ({'stop': "FileNotFoundError(2, 'No such file') runs/scr_p001_ext/snap_t3.5.pt"}, None)
    S = lambda pair, kind='ROM': run_state(pair[0], pair[1], kind); none = ('not started', None, None)
    assert S(ok)[0] == 'answer' and S(ok, '1.5Nm')[0] == 'no answer' and S(slv)[0] == 'no answer' and S(mach)[0] == 'machine stop' and S(nos)[0] == 'no snapshot' and S((None, None))[0] == 'not started'
    assert window(S(ok), none)[0] == 'answer' and window(S(slv), none)[0] == 'no answer' and window(S(mach), none)[0] == 'not run' and window(S(mach), S(mach))[0] == 'not run'
    assert window(S(mach), S(ok))[0] == 'answer' and window(S(mach), S(slv))[0] == 'no answer' and window(none, none)[0] == 'not run'
    assert window(S(nos), none)[0] == 'no answer' and window(S(nos), none, True)[0] == 'not run' and window(S(nos), S(ok), True)[0] == 'answer' and window(S(nos), S(ok), False)[0] == 'no answer'
    A = lambda post, uh: ('answer', post, uh)
    assert settle(A(0.39, 0.39), A(-0.2, 0.2)) and not settle(A(0.40, 0.40), A(-0.2, 0.2)) and not settle(A(0.30, 0.30), A(-0.9, 0.90)) and settle(A(0.30, 0.30), A(-0.89, 0.89)) and not settle(A(0.3, 0.3), ('no answer', None, None))
    R = lambda v, s, e='answer', f='answer': dict(design='x', febio_verdict=v, settled=s, ext_state=e, fle_state=f)
    assert verdict([R('pass', True), R('grey', True)], 9e9, 1)[0] == '不通過' and verdict([R('pass', True), R('grey', False, 'not run')], 9e9, 1)[0] == '算不出'
    assert verdict([R('pass', True), R('fail', False)], 3000, 1000)[0] == '通過' and verdict([R('pass', True), R('fail', False)], 2000, 1000)[0] == '不通過'
    assert verdict([R('pass', True), R('open', True, 'not run')], 3000, 1000)[0] == '通過' and verdict([R('grey', True), R('pass', False, 'not run')], 1, 1)[0] == '不通過'
    return True
