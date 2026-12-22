<!-- translation of results/gpufe_verify/v2/GPUFE_V5E_PREREGISTRATION.md; source sha256 01476169771181ddc3b90d9bc6d90ba6c50a9032e99fdacdba371ca6e78e3d1e -->
# Pre-registration of GPUFE_V5E

Written: 2026-12-22 23:25 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
The question is the same as in GPUFE_V5D: **is the tangent K the derivative of the residual** (plan item V5). The verdict of GPUFE_V5 (Taylor remainder) was "cannot be judged (無法判定)"; GPUFE_V5D (automatic differentiation, no step size needed) is **void**: for the third check of the method of measurement itself, I wrote a guessed range (1e-3 to 1e-2), and the worst seed exceeded the upper edge by 3.4 %; moreover, I saw the main result first and checked the check afterwards.
The answer of the project lead on 2026-12-22 to platform pending item 73 (overall answer "follow all the recommendations"): (a) open a new registration, with new names, new seeds and designs that have not been probed, and change the third check so that no range has to be guessed; (b) after the new registration passes, V5 is recorded as "pass (通過), with provisos"; (c) the method of measurement that needs no step size can serve as a criterion side by side with the Taylor order; (d) the defaults are not changed.
Intuitive picture: last time it was "look at the score first, and then find that one box of the ruler's calibration sheet did not pass". This time the calibration is made into a gate inside the program: if the gate does not pass, the program that measures the main result does not start, so it is impossible to see the score first.

## Data and construction (fixed in advance)
Program `gpufe/verify/v05e_tangent_gate.py` (the method of measurement and the verdict functions reuse `v05d_tangent_ad.py`; the constants `TOL=1e-8`, `CTL=1e-6`, `CTL_BAND=0.1`, `MIN_COVER=10` are unchanged; new constants `G1=1e-12`, `G3=1e-8`, `G3_MIN=1e-6`).
For each state and each seed (direction v random, maximum node step size 1): `all, frozen` = |K v + J v| ÷ |K v| (vertex normals fixed at x, **used for the verdict**); `all, exact`, `contact, frozen/exact`, `control` are the same as in GPUFE_V5D.
Seeds: 31, 32, 33 (V5D used 21–23, development used 0 and 5).
**Gate of the method of measurement (name `v05e_reg_gate`, run first)**:
- Check 1: slip small example `results/gpufe_verify/v2/runs/v15_reg_s035/case.feb` (t 0.9 / iteration 2), `all, frozen` of every seed < 1e-12.
- Check 2: same state, plant a relative error of 1e-6, the read-out is 1e-6 (±10 %).
- Check 3: frictionless small example `runs/v05c_reg_fl/case.feb` (t 0.9 / iteration 1), same state and same direction, compute the as-shipped symmetrized tangent K_s and the full tangent K_g. The read-out d_s = |K_s v + J v| ÷ |K_s v| must equal the difference computed directly from the two tangents, p = |K_s v − K_g v| ÷ |K_s v|, with |d_s − p| ≤ 1e-8; p < 1e-6 counts as nothing to read, and the gate does not pass. This expression holds for any direction, so no range has to be guessed.
- The result of the gate is written in `v05e_reg_gate.json` (`pass`). The `run` and `read` modes of the program refuse directly (exit code 4) when this file does not exist or `pass` is not true, and produce no main result.
Registered states (run only after the gate has passed):
| Name | Input | Probe t / iteration | Options | Group |
|---|---|---|---|---|
| `v05e_reg_slip02` | `runs/v15_reg_s02/case.feb` | 0.9/2 | default | A |
| `v05e_reg_stick10` | `runs/v15_reg_E10_r05/theta0/case.feb` | 0.75/1 | default | A |
| `v05e_reg_rot10` | `runs/v15_reg_E10_r09/theta10/case.feb` | 0.75/1 | default | A |
| `v05e_reg_fl` | `runs/v05c_reg_fl/case.feb` (μ = 0) | 0.9/1 | `matrix="general"` | A |
| `v05e_reg_p117rel` | platform `human_study/al_v2/pilot_mu03rN/p117/w_extension/case.feb` (release step, static) | 2.6/3 | default | A |
| `v05e_reg_p105win` | platform `pilot_mu03rN/p105/w_flexion/case.feb` (flexion window, dynamic) | 3.8/2 | default | A |
| `v05e_reg_p125win` | platform `pilot_mu03rN/p125/w_extension/case.feb` (extension window, dynamic) | 3.8/2 | default | A |
| `v05e_reg_p110win` | platform `pilot_mu03rN/p110/w_extension/case.feb` (extension window, dynamic) | 3.9/2 | default | A |
| `v05e_reg_p011tied` | platform `tied_cov_split/p011_gpu5/w_extension/case.feb` (tied model, extension window) | 3.8/2 | `matrix="general"` | A |
| `v05e_reg_p011sym` | same as above | 3.8/2 | default (symmetrized) | S |
Origin of the designs: p105, p110, p117, p125 (friction) and p011 (tied) were never solved by gpufe and never probed by either method of measurement (they appear only in the lists of the file reading audit and the stage switching test, and those tests do not solve). The small examples are partly the same as in V5D (s035 and fl serve as the gate of the method of measurement), and the small examples of group A are changed to two that were not used, s02 and E10.
**Effect on V6 (stated first)**: p105, p110, p117 and p125 are also in the list of hold-out designs of V6. This registration computes them up to the probe time with the as-shipped stopping conditions, reads only the tangent, reads no slip and compares no tolerances. A later registration of V6 must state that these four designs have been computed by this registration with the as-shipped settings.
In development this program was run only for: the gate (`v15_dev_s03`, `v05c_dev5_fl`, seeds 0 and 5: check 1 reads 3.4e-16, check 2 reads 1.000e-6, |d_s − p| of check 3 is below 1e-16, p = 1.1e-3); and once for "refuses when there is no gate report". None of the registered states was run.
Execution: `gpufe/verify/regrun.sh`, GPU 0, `OMP_NUM_THREADS=2`, each name is run once, in this sequence: `v05e_reg_gate`, the ten states, `v05e_reg_read` (`read reg v05e_reg` plus the 9 labels of group A), `v05e_reg_readsym` (`read reg v05e_regsym reg_p011sym`). If the exit code of the gate is not 0, the whole run stops.

## Read-out (fixed in advance)
A state of group A passes = `all, frozen` of every seed ≤ 1e-8, and the control read-out is 1e-6 (±10 %). `all, frozen` > 1e-8 → fail. The control cannot be read (while `all, frozen` ≤ 1e-8) or the probe point is not reached → not computable.
Coverage: each of the three contact states stick, slip and frictionless must have at least 10 slave surface nodes in some state with a pass; in addition at least one state that is "a dynamic step with friction contact" must pass.
**Verdict of the whole registration (`v05e_reg_readout.json`)**: `pass` → "pass (通過)"; any `fail` → "fail (不通過)"; `not computable` → "not computable (算不出)"; `not covered` → "cannot be judged (無法判定)". Gate does not pass → the whole registration is void, there is no verdict, write "not computable" and state that it is the gate of the method of measurement.
Reported only, not judged: `all, exact`, `contact, exact` (simplification 1: size of treating the contact surface normals as constants); `all, frozen`, `contact, frozen` of group S and p in the gate (simplification 2: size of the symmetrization).
The threshold 1e-8 was set by me, not by the plan; the project lead has agreed that it can stand side by side with the Taylor order (item 73 (c)).
**Mapping to the status of plan item V5 (fixed now; following item 73 (b) of the project lead)**:
- "pass" → V5 is recorded as `PASSED`, with the provisos stated: the as-shipped form has two stated simplifications (sizes written as measured by this registration and GPUFE_V5); the Taylor order of the as-shipped form is 1; the verdict of the first registration (Taylor) was "cannot be judged" and the second was void; the threshold 1e-8 was set by me.
- "fail" → V5 is recorded as `FAILED`. All others → stays `DEV`.

## Ruler checks (seven gates)
**V1 Dimension**: d is force ÷ force, dimensionless; the question asks "is K the derivative of the residual", and d is the relative size of the difference between the two. The same kind of quantity.
**V2 Null non-degeneracy**: the read-out is not always 0: `exact` read 1e-3 in development, d_s of check 3 read 1.1e-3, and the control reads 1e-6.
**V3 Null shape**: not applicable (this is not a statistical test; the development values of the denominator |K v| are 1.7e3 or more, and it does not come close to 0).
**V4 Reachability**: it can be reached. In development and in V5D (void, taken only as observation) frozen is at most 5.8e-16, 7 orders of magnitude from the threshold.
**V5 Comparability**: K v and J v use the same x and the same v; frozen and exact differ only in whether the normals are fixed; group A and group S differ only in the `matrix` option; K_s and K_g of check 3 differ only in the `matrix` option.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: known detectable effect: a planted 1e-6 must read 1e-6 (±10 %); the real symmetrization term of 1e-3 must read the same as the direct subtraction (within 1e-8). A difference smaller than 1e-8 is not interpreted.

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- The gate of the method of measurement (three checks) is executed by the program; if it does not pass, there will be no main result. This item is guaranteed by the program and does not rely on the sequence in which I do things.
- All 13 names (1 gate, 10 states, 2 read-outs) must have exit code 0.
- `dirty_gpufe` in the provenance record will be true: `gpufe/verify/v17g_hold_restart.py` has uncommitted changes from another work line, and this program does not read it.
- During the registered computation no file in gpufe/ is changed, and none of my other work is put on GPU 0.

## Background consistency (whom this prediction must agree with)
- docs/GPUFE_VERIFICATION_PLAN.md: pending. The plan says Taylor order 1.9–2.1; this registration uses a method of measurement that needs no step size, and the threshold was set by me; item 73 (c) of the project lead has agreed to use them side by side.
- results/gpufe_verify/v2/v05c_reg_readout.json: consistent. The Taylor test gives frozen order 2.00 in 7 states; this method is expected to read below 1e-12 on states of the same kind.
- results/gpufe_verify/v2/v05d_reg_readout.json: consistent (that registration is void, it is taken only as observation). In 9 states frozen is at most 5.8e-16; this registration expects the same order of magnitude.
- results/gpufe_verify/v2/v05c_regsym_readout.json: consistent. For the symmetrized tangent the Taylor test read 3.3e-3 (small example, denominator of the contact part) and 1.4e-3 (tied model); group S of this registration and p in the gate are expected to be of the same order of magnitude or smaller (denominator of the full model).

## Predictions made in advance (right or wrong, both recorded)
1. Gate: all three checks pass; p of check 3 is between 3e-4 and 5e-3, and |d_s − p| is below 1e-12.
2. Whole verdict: pass. `all, frozen` of the 9 states of group A are all below 1e-12; all three window states pass.
3. `all, exact`: small examples 5e-5 to 2e-3; production models 1e-6 to 1e-4. `contact, exact`: 1e-3 to 1e-2.
4. Group S `v05e_reg_p011sym`: if frictionless contact is active in the model, `all, frozen` 1e-7 to 5e-3; otherwise below 1e-12 like `v05e_reg_p011tied` (I do not know in advance whether p011 has it).
5. All controls read 1.0e-6. Coverage: stick, slip and frictionless are all present; 3 dynamic states with friction pass.

## What must not be said
- Do not say the tangent has "no simplification": the as-shipped form has two stated simplifications, and the Taylor order is 1; the meaning of a pass is "apart from these two simplifications, K is the derivative of the residual (to 1e-8)".
- Do not say this method of measurement is independent of automatic differentiation: the contact part of K is itself built from `pair_forces*` with automatic differentiation; what is compared here is two program paths. The evidence that does not rely on automatic differentiation is the Taylor test of the first registration (7 states).
- Do not extend to things not tested: the step that reduces to rigid body and joint degrees of freedom (`_assemble`), integration point contact (off by default), the inertia terms of the rigid bodies themselves.
- Do not infer the convergence speed or the accuracy of the answer from the size of the simplifications (that is V6).
- Do not say gpufe is verified or can be used for ranking and verdicts; do not change the defaults and do not move the thresholds. Restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v05e_reg_gate.json`, `v05e_reg_gateslide.json`, `v05e_reg_*.json` (10 states), `v05e_reg_readout.json`, `v05e_regsym_readout.json`
- Log files `results/gpufe_verify/v2/logs/v05e_reg_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V5E_CONCLUSION_AUDIT.md`
