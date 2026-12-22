"""V6, unit test of the cycle detection (newton.CycleWatch, option cycle_accept). Deterministic; CPU.
Sequences of iterates are pushed as the Newton loop does (one push before the first step, then one per step):
  accept expected      a two-state cycle of amplitude 1e-5 mm with limit 3.1e-5 (and: accepted at the 3rd step = the 4th iterate,
                       the first time the iterate was back at the one of two steps ago twice in a row; not before)
  no accept expected   the same cycle with amplitude 1e-4 (above the limit; the pattern is reported)
                       iterates that do not move (zero step)
                       monotone creep (the same small step in every iteration)
                       a converging sequence (steps shrink by 0.5)
                       a two-state cycle made of strongly cut line steps (a below ls_conv_min)
                       a three-state cycle (not covered by the rule: it would still stall; reported)
                       a cycle whose amplitude grows from below to above the limit
PASS: every sequence gives the expected outcome.
usage: python v06c_cycle_unit.py"""
# preflight-env: /opt/tljh/user/bin/python3
import sys
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import torch
from prov import provenance, save
from newton import CycleWatch
LIMIT = 3.1e-5; N = 50; torch.manual_seed(0); X = torch.randn(N, 3, dtype=torch.float64); e = torch.zeros(N, 3, dtype=torch.float64); e[7, 0] = 1.0   # node 7 moves along x


def run(seq, a=1.0):
    cw = CycleWatch(LIMIT, 0.1); cw.push(seq[0], 1.0); out = []
    for x in seq[1:]: out.append(cw.push(x, a))
    first = next((i + 1 for i, o in enumerate(out) if o[0]), None)
    return dict(accepted=first is not None, first_accept_step=first, pattern_seen=any(o[1] for o in out), last_amplitude=out[-1][2])


two = lambda amp, n=8: [X + (amp * e if k % 2 else 0 * e) for k in range(n)]
CASES = dict(
    cycle_below_limit=(run(two(1e-5)), True),
    cycle_above_limit=(run(two(1e-4)), False),
    zero_step=(run([X.clone() for _ in range(8)]), False),
    monotone_creep=(run([X + k * 1e-6 * e for k in range(8)]), False),
    converging=(run([X + (1 - 0.5 ** k) * 1e-5 * e for k in range(12)]), False),
    cycle_of_cut_line_steps=(run(two(1e-5), a=0.05), False),
    three_state_cycle=(run([X + (k % 3) * 1e-5 * e for k in range(12)]), False),
    growing_cycle=(run([X + ((1e-5 * 1.6 ** (k // 2)) * e if k % 2 else 0 * e) for k in range(8)]), False),
)
rows = {k: dict(r, expected_accept=w, ok=r['accepted'] == w) for k, (r, w) in CASES.items()}
rows['cycle_below_limit']['ok'] = rows['cycle_below_limit']['ok'] and rows['cycle_below_limit']['first_accept_step'] == 3
rows['cycle_above_limit']['ok'] = rows['cycle_above_limit']['ok'] and rows['cycle_above_limit']['pattern_seen']
rep = dict(prov=provenance(), limit_mm=LIMIT, rows=rows); rep['pass'] = all(r['ok'] for r in rows.values())
for k, r in rows.items(): print(k, r)
print(save('v06c_cycle_unit', rep)); print('PASS' if rep['pass'] else 'FAILED')
