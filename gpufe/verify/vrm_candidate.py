"""Development tool for platform pending item 63 (should friction_anchor='return_map' become the default?): run a check
program unchanged with return_map as the candidate default. Solver.__init__ is wrapped in this process only, so every
solver built without an explicit friction_anchor gets 'return_map'; no solver file is changed and the shipped default
stays 'projection'. The number of solvers that received the candidate default is printed at exit ('vrm_candidate: n');
0 means the program does not build a solver and the option cannot have had an effect.
usage: python vrm_candidate.py <script.py> [arguments of the script ...]"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, runpy, atexit
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.dirname(HERE)
sys.path.insert(0, G); sys.path.insert(0, HERE)
import solver
_init = solver.Solver.__init__; N = [0]


def init(self, model, opts=None):
    o = dict(friction_anchor='return_map'); o.update(opts or {}); N[0] += o['friction_anchor'] == 'return_map'; _init(self, model, o)


solver.Solver.__init__ = init
atexit.register(lambda: print('vrm_candidate:', N[0], flush=True))
script = os.path.abspath(sys.argv[1]); sys.argv = sys.argv[1:]; sys.path.insert(0, os.path.dirname(script))
runpy.run_path(script, run_name='__main__')
