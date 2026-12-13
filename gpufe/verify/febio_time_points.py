"""FEBio's converged time points inside the dynamic steps of a deck, read from one or more FEBio logs (the log of the
parent run for the steps before the window, the log of the restart run for the window). Prints a JSON list for the
solver option time_points (verify/v20_window.py ... "time_points=$(python febio_time_points.py deck log ...)").
The logs print 6 significant digits. No solver run.
usage: python febio_time_points.py <case.feb> <log> [<log> ...]"""
# preflight-env: /opt/tljh/user/bin/python3
import re, sys, json
from prov import GPUFE
if __name__ != '__main__': raise SystemExit(0)
import feb
m = feb.read(sys.argv[1]); t = 0.0; spans = []
for st in m['steps']:
    c = st['control']; t1 = t + c['time_steps'] * c['step_size']
    if c.get('analysis', 'static') == 'dynamic': spans.append((t, t1))
    t = t1
ts = set()
for p in sys.argv[2:]:
    for v in re.findall(r'converged at time : ([0-9.eE+-]+)', open(p, errors='replace').read()):
        v = float(v)
        if any(a + 1e-6 < v < b - 1e-6 for a, b in spans): ts.add(v)
print(json.dumps(sorted(ts)))
