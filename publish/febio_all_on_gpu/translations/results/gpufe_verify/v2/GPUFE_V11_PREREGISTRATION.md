<!-- translation of results/gpufe_verify/v2/GPUFE_V11_PREREGISTRATION.md; source sha256 43607c4bfa9e030ac96216d1f6b1c47109e1f38556dcd8258fa71d2fe9f2b2a0 -->
# Pre-registration of GPUFE_V11

Written: 2026-12-14 17:54 (+0800). **This file was finished and committed before any computation that produces a conclusion was run.**

## Question and why we ask
Plan item V11: when a block is dragged in sliding, is the tangential force / normal force equal to the friction coefficient mu (Coulomb law). We use the Newton solver and the node algorithm (friction exists only in the node algorithm).
The status column of the plan says "not passed: mu 0.2 stops at t 0.04". That was the state in November; today's development trial runs (mu 0.2, 0.3, 0.5) all run to the end, with a difference of 0.5 %. So we test it formally once.
This item is the closest to the verdict on "does it slip out": the verdict compares exactly the tangential force against the normal force.

## Data and construction (fixed in advance)
Program `gpufe/verify/v11_sliding_ratio.py` (threshold `TOL=0.02` and sliding segment `T_SLIDE=0.85` are written in the program).
The deck is the two blocks of gate 1c (`write` in `gpufe/gate1c_friction.py`): the bottom face of the lower block is fixed; the top face of the upper block is first pressed down by `press` (to t 0.5), then dragged 0.3 mm along x (to t 1).
Material neo-Hookean E 400 MPa; sliding-elastic, automatic penalty, one pass; static step with 40 steps. FEBio 4 and gpufe use the same input file.
Eight decks (during development gpufe did not run these indentation amounts; gate 1c used 0.02 and 5e-4):
- `reg_a` mu 0.2, `reg_b` mu 0.3, `reg_c` mu 0.35, `reg_d` mu 0.5, indentation 0.01 mm (normal force about 7 N)
- `reg_e` mu 0.2, `reg_f` mu 0.3, `reg_g` mu 0.35, `reg_h` mu 0.5, indentation 0.04 mm (normal force about 28 N)
Two gpufe legs: `shipped` (all shipped defaults: static rounding 0.005 mm, absolute residual floor 0.05 N); `narrow` (`res_abs='deck'`, `contact_delta=1e-5`).
Execution: `gpufe/verify/regrun.sh`, GPU 0, `OMP_NUM_THREADS=2`; names `v11_reg_a` to `v11_reg_h` (each runs once), and finally `v11_read`
(`v11_sliding_ratio.py read reg reg_a reg_b reg_c reg_d reg_e reg_f reg_g reg_h`).

## Read-outs (fixed in advance)
`err` = the maximum over every increment with t >= 0.85 of |Fx / Fz - mu| / mu. Fx and Fz are the resultant reaction forces of the top face (the nodes with prescribed displacement).
A leg "passes" on a deck = it converges to t = 1, no contact node is in the stick state in the sliding segment, and `err <= 0.02`. If it does not converge, record "not computable (算不出)".
Leg verdict = pass only if all eight decks pass; if one is not computable, the result is not computable.
Verdict of the whole registration = the `shipped` leg. `narrow` is listed separately.

## Yardstick check (seven gates)
**V1 Dimension**: a ratio of force to force, against a dimensionless coefficient. The same kind of quantity.
**V2 Null non-degenerate**: there is no null distribution. The read-out is not always 0: the err of FEBio on these eight decks is 0.5 % to 15 % (fact table).
**V3 Null shape**: not applicable. The denominator Fz is 7 N and 28 N, not near zero.
**V4 Reachability**: reachable. On the development deck (indentation 0.02 mm) the err of gpufe is 0.5 %. The threshold 2 % already exists in the plan.
**V5 Comparability**: the comparison object is the Coulomb law (analytic), not FEBio. The FEBio numbers are only listed and do not enter the verdict.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: effect known to be detectable: on the deck with mu 0.5 and indentation 0.04, FEBio reads 0.45 (10 % to 15 % low). A difference smaller than 0.2 % (one tenth of the threshold) is not interpreted.

## Gates and criteria (if the control fails, the result is void: end early and do not look at the main result)
- All nine names must have exit code 0.
- "The sliding segment really slides": the fraction of stuck nodes in the sliding segment must be 0; otherwise that leg fails on that deck (written in the criteria).
- Control (can this program see a wrong ratio?): the own err of FEBio exceeds 2 % on 6 decks in the fact table (`results/gpufe_verify/v2/v11_facts_*.json`); in the registered computation the FEBio err must reproduce these numbers (to within 0.001); otherwise there is a problem with the read-out program and the whole registration is void.
- Why FEBio is not used as the gate: FEBio 4 itself deviates from the Coulomb law on these decks. Inferred cause (not tested): without the stick-memory option, it takes a new anchor at every time step, so the slip of one step is too small to reach the friction limit. The truth is the Coulomb law, and FEBio is not needed.

## Background consistency (what this prediction must agree with)
- docs/GPUFE_VERIFICATION_PLAN.md: contradicting. The status column of the plan says "mu 0.2 stops at t 0.04"; today's development trial runs to the end. Handling: the registered result prevails, and the status column of the plan is the old state.
- results/gpufe_verify/gate1c/gate1c_report.json: consistent. Gate 1c used another solver (relaxation method) on the same kind of deck and got within 0.5 %.
- results/gpufe_verify/v2/v11_dev_mu03.json: consistent. The Newton solver gets an err of 0.5 % at indentation 0.02 and mu 0.3.
- results/gpufe_verify/v2/GPUFE_V8V9_CONCLUSION_AUDIT.md: consistent. There the wide rounding makes the normal force 20 % larger; here we compare a ratio, and we predict that the ratio is not affected.

## Predictions in advance (record right and wrong)
1. Whole-registration verdict: pass. Both legs pass on all eight decks, with err between 0.3 % and 1 %.
2. The err of `shipped` and `narrow` differs by less than 0.1 percentage point (the ratio is not affected by rounding).
3. On the decks with indentation 0.01, the normal force of `shipped` is higher than that of `narrow` (wide rounding), by 5 % or more; on the decks with indentation 0.04, the difference is within 2 %.
4. The FEBio err reproduces the fact table (6 decks above 2 %).

## What cannot be claimed
- We cannot say "friction has been fully verified": this is only one kind of deck (flat, static step, displacement control). Stick holding (V12), local sliding (V13) and torsion (V14) have not yet been tested.
- We cannot state "FEBio computes friction wrongly" as a conclusion about the platform: these are small decks without the stick-memory option; the formal decks have it. List it as it is to the PI.
- We cannot say the tangential force on the formal decks is accurate: the formal decks are dynamic steps, curved, and moment-driven.
- We cannot change the defaults or the thresholds. Restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v11_reg_a.json` to `v11_reg_h.json`, `results/gpufe_verify/v2/v11_reg_readout.json`
- Log files `results/gpufe_verify/v2/logs/v11_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md`
