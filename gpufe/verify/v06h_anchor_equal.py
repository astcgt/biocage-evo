"""Development check (no verdict): is the solver option friction_anchor='return_map_law' the same rule as the development hook
v06g_anchor_law_hook.py (the hook produced the evidence 'cause found', the option is the candidate)?

What: runs a production deck with the option from a stored state at a step start. At every start of an increment, for every
      friction pass, the anchors are computed twice from the same pass state: by the option (contact.Pass.set_anchor) and by the
      hook (set_anchor_law). Compared: anchor triangle, anchor coordinates in the triangle, anchor flag. The run goes on with
      the anchors of the option.
usage: v06h_anchor_equal.py <case.feb> <state at a step start .pt> <tag> t_to=<t> [solver options]
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json
if __name__ != '__main__': raise SystemExit(0)
HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.dirname(HERE); sys.path[:0] = [G, HERE]
import torch
import feb, model as mdl, newton, contact
from prov import provenance, save
import v06g_anchor_law_hook as hook
path, snap, tag = sys.argv[1:4]; O = dict(verbose=False, log_every=0)
for a in sys.argv[4:]:
    k, v = a.split('=', 1)
    try: O[k] = json.loads(v)
    except ValueError: O[k] = v
T_TO = float(O.pop('t_to')); O['friction_anchor'] = 'return_map_law'
s = newton.NewtonSolver(mdl.build(feb.read(path)), O); rows = []; ORIG = contact.Pass.set_anchor


def both(self, x):
    if not self.rmap_law or self.pt: return ORIG(self, x)
    st = (self.anchor_tri.clone(), self.anchor_L.clone(), self.anchor_ok.clone())
    ORIG(self, x); A = (self.anchor_tri.clone(), self.anchor_L.clone(), self.anchor_ok.clone())
    self.anchor_tri, self.anchor_L, self.anchor_ok = (q.clone() for q in st); self.rmap, self.rmap_law = True, False
    try: hook.set_anchor_law(self, x)
    finally: self.rmap, self.rmap_law = False, True
    B = (self.anchor_tri, self.anchor_L, self.anchor_ok)
    rows.append(dict(t=float(s.t), nodes=int(A[2].numel()), anchored=int(A[2].sum()), in_contact=int((self.force_n > 0).sum()), tri_differ=int((A[0] != B[0]).any(-1).sum()),
                     L_max_abs_diff=float((A[1] - B[1]).abs().max()), L_bitwise_equal=bool(torch.equal(A[1], B[1])), ok_differ=int((A[2] != B[2]).sum())))
    self.anchor_tri, self.anchor_L, self.anchor_ok = A


contact.Pass.set_anchor = both
incs = []
try: s.run(t_stop=T_TO, resume=torch.load(snap, map_location=s.dev), on_increment=lambda sol, r: incs.append(dict(t=float(sol.t), iters=int(r['iters']), converged=bool(r['converged'])))); stop = 'finished'
except Exception as e: stop = type(e).__name__ + ': ' + str(e)[:200]
rep = dict(prov=provenance([path]), case=path, state=snap, options=O, stop=stop, increments=incs, calls=rows,
           summary=dict(calls=len(rows), tri_differ=sum(r['tri_differ'] for r in rows), ok_differ=sum(r['ok_differ'] for r in rows), L_max_abs_diff=max((r['L_max_abs_diff'] for r in rows), default=None),
                        all_bitwise_equal=all(r['L_bitwise_equal'] for r in rows) if rows else None), note='development, no verdict')
print(json.dumps(rep['summary']), stop, len(incs)); print('saved', save('v06h_anchor_equal_' + tag, rep))
