"""Fingerprint of the whole state of a solver object (helper of the plot-output check of plan item V19).
fingerprint(s) walks every attribute that can be reached from the solver: tensors (torch, cupy, numpy, sparse matrices),
numbers, strings, containers, and objects of the gpufe modules. Each leaf gets a short code that changes when one bit
of the leaf changes. Two fingerprints are the same only if every leaf is the same.
Not covered (listed in the result under 'skipped', by type name): objects of other libraries that are no arrays (the
factorisation handle of the linear solver), functions and modules. The random-number states of torch and numpy are added
as leaves, so a call that draws a random number is seen."""
import hashlib
import numpy as np, torch

_M = (1 << 63) - 1
_OWN = None


def _own():
    """names of the modules in gpufe/ (objects of these classes are walked)"""
    global _OWN
    if _OWN is None:
        import os
        g = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        _OWN = {f[:-3] for f in os.listdir(g) if f.endswith('.py')} | {'__main__'}
    return _OWN


def _tensor(t):
    """bit-exact code of a tensor, computed where the tensor is (no copy to the host for large tensors)"""
    t = t.detach(); head = f'{t.dtype}{tuple(t.shape)}'
    if t.numel() == 0: return head
    if t.is_sparse or t.layout != torch.strided: t = t.coalesce().values() if t.is_sparse else t.values()
    v = t.contiguous().reshape(-1)
    if v.dtype == torch.float64: v = v.view(torch.int64)
    elif v.dtype == torch.float32: v = v.view(torch.int32).to(torch.int64)
    elif v.dtype in (torch.complex64, torch.complex128): v = torch.view_as_real(v).reshape(-1).double().view(torch.int64)
    else: v = v.to(torch.int64)
    a = 0; b = 0; n = v.numel(); step = 1 << 22
    for i in range(0, n, step):                                      # position-weighted second sum: a swap of two values is seen
        c = v[i:i + step]; w = torch.arange(i + 1, i + 1 + c.numel(), device=c.device, dtype=torch.int64)
        a = (a + int(c.sum())) & _M; b = (b + int((c * w).sum())) & _M
    return f'{head}:{a:x}:{b:x}'


def _array(o):
    o = np.ascontiguousarray(o)
    return f'{o.dtype}{o.shape}:' + hashlib.sha1(o.tobytes()).hexdigest()[:16]


def fingerprint(s, extra=(), first=('groups', 'passes', 'rb')):
    """dict(leaves={path: code}, skipped=[type names]); extra: (name, object) pairs added to the walk; an object that is
    reached by two paths is walked under the first one (attributes named in 'first' are walked before the others)"""
    leaves = {}; skipped = set(); seen = set()
    try: import cupy
    except Exception: cupy = None

    def walk(o, p):
        if o is None or isinstance(o, (bool, int, float, complex, str, bytes)): leaves[p] = repr(o); return
        if torch.is_tensor(o): leaves[p] = _tensor(o); return
        if isinstance(o, np.ndarray): leaves[p] = _array(o) if o.dtype != object else repr(o.tolist()); return
        if isinstance(o, np.generic): leaves[p] = repr(o.item()); return
        if cupy is not None and isinstance(o, cupy.ndarray): leaves[p] = _tensor(torch.as_tensor(o)) if o.size else f'{o.dtype}{o.shape}'; return
        if hasattr(o, 'indptr') and hasattr(o, 'indices') and hasattr(o, 'data'):                 # sparse matrix (scipy or cupyx)
            for n in ('data', 'indices', 'indptr'): walk(getattr(o, n), f'{p}.{n}')
            leaves[p + '.shape'] = repr(tuple(o.shape)); return
        if id(o) in seen: leaves[p] = 'shared'; return
        if isinstance(o, dict):
            seen.add(id(o))
            for k in o: walk(o[k], f'{p}[{k!r}]')
            leaves[p + '.keys'] = repr(list(o)); return
        if isinstance(o, (list, tuple, set, frozenset)):
            seen.add(id(o)); q = sorted(o, key=repr) if isinstance(o, (set, frozenset)) else o
            if len(q) > 64 and all(isinstance(x, (bool, int, float)) for x in q): leaves[p] = _array(np.asarray(q, dtype=np.float64)); return
            for i, x in enumerate(q): walk(x, f'{p}[{i}]')
            leaves[p + '.len'] = repr(len(q)); return
        mod = type(o).__module__.split('.')[0]
        if mod in _own() and hasattr(o, '__dict__'):
            seen.add(id(o)); d = vars(o)
            for k in sorted(d, key=lambda k: (k not in first, 0)): walk(d[k], f'{p}.{k}')      # 'first' names give the path of a shared object
            return
        if mod == 'types' and hasattr(o, '__dict__') and type(o).__name__ == 'SimpleNamespace':
            seen.add(id(o))
            for k, x in vars(o).items(): walk(x, f'{p}.{k}')
            return
        skipped.add(f'{type(o).__module__}.{type(o).__name__}')

    walk(s, 's')
    for n, o in extra: walk(o, n)
    leaves['rng.torch'] = _tensor(torch.get_rng_state())
    if torch.cuda.is_available(): leaves['rng.torch.cuda'] = _tensor(torch.cuda.get_rng_state())
    leaves['rng.numpy'] = hashlib.sha1(repr(np.random.get_state()[1].tolist()).encode() + repr(np.random.get_state()[2:]).encode()).hexdigest()[:16]
    return dict(leaves=leaves, skipped=sorted(skipped))


def diff(a, b):
    """paths of the leaves that differ between two fingerprints (missing on one side counts)"""
    A, B = a['leaves'], b['leaves']
    return sorted(k for k in set(A) | set(B) if A.get(k) != B.get(k))
