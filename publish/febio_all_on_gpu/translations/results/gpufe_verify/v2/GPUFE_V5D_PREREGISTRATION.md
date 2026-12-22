<!-- translation of results/gpufe_verify/v2/GPUFE_V5D_PREREGISTRATION.md; source sha256 d0ae15d1610b0341192cb19c97e9a268f1a4bdbbfde28de32cd9023a5700dbf9 -->
# Pre-registration of GPUFE_V5D

Written: 2026-12-22 05:40 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
The verdict of the registration GPUFE_V5 (Taylor remainder) was "cannot be judged (無法判定)": 7 of the 8 states of group A passed, and for the load window of the production friction model (`v05c_reg_p079win`) 2 of the 3 seeds were "not resolved": the order was still climbing toward 2 (1.81, 1.89, 1.93) when it met the rounding noise floor. The cause is structural: the stick range is only nanometres, and the range of step sizes that the Taylor test can use is too narrow. Tuning the step size rules again would only fit the rules to that state, so they are not tuned.
This time we switch to a method of measurement that needs no step size and ask the same question: **is the tangent K the derivative of the residual**.
Intuitive picture: the Taylor test is "walk a small step according to the map and look at the height difference"; this time we measure the same slope directly with another, independent ruler (automatic differentiation) and subtract the two rulers term by term. No step is walked, so the problem "with a step too large you see the bend in the road, with a step too small you see noise" does not exist.
The two rulers are two program paths: the contact part of K comes from `contact.pair_forces*` (`newton._entries`), and the element part comes from the element tangent program; automatic differentiation goes along the path on which the solver computes the residual (`solver.residual`: element internal forces, springs, pressure, `contact.sliding_fn`/`tied_fn`, inertia of dynamic steps).

## Data and construction (fixed in advance)
Program `gpufe/verify/v05d_tangent_ad.py` (the constants `TOL=1e-8`, `CTL=1e-6`, `CTL_BAND=0.1`, `MIN_COVER=10` are written in the program).
For each state and each seed (direction v random, maximum node step size 1) compute:
- `all, frozen`: d = |K v + J v| ÷ |K v|, where J v is the forward automatic derivative of the residual with respect to x along v, with the vertex normals fixed at their values at x (approximation 1 removed). **This is the number used for the verdict.**
- `all, exact`: the same, but the normals are computed as shipped (the size of approximation 1, the denominator is |K v| of the full model).
- `contact, frozen/exact`: the contact part only, the denominator is |K_c v| of the contact part.
- `control`: multiply K by (1 + 1e-6) and compare again; the read-out must be 1e-6 (±10 %).
All nodes are inside, and no contact pair is excluded (the derivative is taken on the branch on which the state x lies).
Seeds: 21, 22, 23. Development used only 0 and 5.
Registered states:
| Name | Input | Probe t / iteration | Options | Group |
|---|---|---|---|---|
| `v05d_reg_slip035` | `results/gpufe_verify/v2/runs/v15_reg_s035/case.feb` | 0.9/2 | default | A |
| `v05d_reg_stick650` | `runs/v15_reg_E650_r05/theta0/case.feb` | 0.75/1 | default | A |
| `v05d_reg_rot650` | `runs/v15_reg_E650_r09/theta10/case.feb` | 0.75/1 | default | A |
| `v05d_reg_fl` | `runs/v05c_reg_fl/case.feb` (μ = 0) | 0.9/1 | `matrix="general"` | A |
| `v05d_reg_flsym` | same as above | 0.9/1 | default (symmetrized) | S |
| `v05d_reg_p093rel` | platform `human_study/al_v2/pilot_mu03rN/p093/w_extension/case.feb` (release step) | 2.6/3 | default | A |
| `v05d_reg_p079win` | platform `pilot_mu03rN/p079/w_extension/case.feb` (extension window, dynamic; this is the state that the Taylor test did not resolve) | 3.8/2 | default | A |
| `v05d_reg_p026win` | platform `pilot_mu03rN/p026/w_extension/case.feb` (extension window, dynamic) | 3.8/2 | default | A |
| `v05d_reg_p086win` | platform `pilot_mu03rN/p086/w_flexion/case.feb` (flexion window, dynamic) | 3.9/2 | default | A |
| `v05d_reg_p007tied` | platform `tied_cov_split/p007_gpu5/w_extension/case.feb` (tied model, extension window) | 3.8/2 | `matrix="general"` | A |
| `v05d_reg_p007sym` | same as above | 3.8/2 | default (symmetrized) | S |
In development this program was run only on `v15_dev_s03`, `v15_dev_E10_r05`, `v15_dev_E10_r09`, the μ = 0 development small example, p014 (t 2.35) and p121 (t 3.75): frozen at most 5.7e-16, and exact agrees with the sizes measured by the Taylor test (slip small example 1.09e-3 against 1.1e-3; p014 3.5e-5 against 3.3e-5). The production models p093, p026, p086 and p007 in the table above were probed by neither method; t 3.8 of p079 was measured by the Taylor test (not resolved) and not by this program.
Execution: `gpufe/verify/regrun.sh`, GPU 0, `OMP_NUM_THREADS=2`, each name is run once; at the end `v05d_reg_read` (`read v05d_reg` plus the 9 labels of group A) and `v05d_reg_readsym` (`read v05d_regsym reg_flsym reg_p007sym`).

## Read-out (fixed in advance)
A state of group A passes = `all, frozen` of every seed ≤ 1e-8, and the control read-out is 1e-6 (±10 %). `all, frozen` > 1e-8 → fail. The control does not read 1e-6 (while `all, frozen` ≤ 1e-8) or the probe point is not reached → not computable.
Coverage: each of the three contact states stick, slip and frictionless must have at least 10 slave surface nodes in some state with a pass; in addition at least one state that is "a dynamic step with friction contact" must pass (this is what the previous registration lacked).
**Verdict of the whole registration (`v05d_reg_readout.json`)**: `pass` → "pass (通過)"; any `fail` → "fail (不通過)"; `not computable` → "not computable (算不出)"; `not covered` → "cannot be judged (無法判定)".
Reported only, not judged: `all, exact` and `contact, exact` (size of approximation 1, both denominators written); `all, frozen` and `contact, frozen` of group S (size of approximation 2).
The threshold 1e-8 was set by me, not by the plan: the threshold of the plan is a Taylor order of 1.9–2.1, and this method of measurement has no "order". 1e-8 lies between rounding (at most 5e-14 in development) and the smallest real term that has been measured (2e-6). This is a deviation from the plan and is listed separately as a pending item.
**Mapping to the status of plan item V5 (fixed now)**:
- This registration "passes" → V5 is recorded as "partly passed" (`FAILED_PART`): apart from the two stated approximations, the tangent is the derivative of the residual (to 1e-8); the Taylor order of the as-shipped form is 1 and the literal threshold of the plan is not met; the verdict "cannot be judged" of the first registration (Taylor) is written in the note as it is. The two matters "whether a stated approximation counts as a pass" and "replacing the Taylor order with a method that needs no step size" are handed to the project lead; until the answer, it is not counted among the passed items.
- This registration "fails" → V5 is recorded as `FAILED`. All others → stays `DEV`.

## Ruler checks (seven gates)
**V1 Dimension**: d is force ÷ force, dimensionless. The question asks "is K the derivative of the residual", and d is the relative size of the difference between the two. The same kind of quantity.
**V2 Null non-degeneracy**: the read-out is not always 0: `exact` read 3.5e-5 to 1.1e-3 in development, frozen of the symmetrized small example read 1.1e-3, and the control reads 1e-6.
**V3 Null shape**: not applicable (this is not a statistical test; the denominator |K v| is the norm of the full-model tangent times the direction, development values 1.7e3 to 7.5e5, and it does not come close to 0).
**V4 Reachability**: it can be reached. In the 6 development states of group A frozen is at most 5.7e-16, 7 orders of magnitude from the threshold. The threshold was set by me (see above).
**V5 Comparability**: K v and J v use the same x and the same v; frozen and exact differ only in whether the normals are fixed; group A and group S differ only in the `matrix` option. When contact is removed to compute K, the symmetric / non-symmetric form of the full model is kept.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: known detectable effect: a planted 1e-6 must read 1e-6 (±10 %); the real approximation terms are 2e-6 or more. A difference smaller than 1e-8 is not interpreted (rounding is below 1e-13).

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- All 13 names (11 states, 2 read-outs) must have exit code 0.
- Three known numbers must be reproduced on the small examples (a check of the method of measurement itself; if they are not reproduced, the whole registration is void): `all, frozen` of `v05d_reg_slip035` < 1e-12; control read-out 1e-6 (±10 %); `contact, frozen` of `v05d_reg_flsym` between 1e-3 and 1e-2 (the Taylor test measured 3.3e-3 on the same example, with a different denominator).
- `dirty_gpufe` in the provenance record will be true: `gpufe/verify/v17g_hold_restart.py` has uncommitted changes from another work line, and this program does not read it.
- During the registered computation no file in gpufe/ is changed, and none of my other work is put on GPU 0.

## Background consistency (whom this prediction must agree with)
- docs/GPUFE_VERIFICATION_PLAN.md: pending. The plan says Taylor order 1.9–2.1; this registration asks the same thing with a method of measurement that needs no step size, the threshold was set by me, it is a deviation, and it is handed to the project lead.
- results/gpufe_verify/v2/v05c_reg_readout.json: consistent. The Taylor test gives frozen order 2.00 in 7 states (within an upper bound of 3e-5), and the load window is not resolved but shows no plateau of a first-order term (upper bound 4.3e-5); this method is expected to read below 1e-13 on the same state.
- results/gpufe_verify/v2/v05c_regsym_readout.json: consistent. For the symmetrized tangent the Taylor test read order 1.0, size 3.3e-3 (small example) and 1.4e-3 (production tied model); this method expects frozen of group S to be of the same order of magnitude.
- results/gpufe_verify/v2/v05d_dev_readout.json: consistent. The predictions come directly from it.
- results/gpufe_verify/v2/v05_tangent_w_extension.json: consistent. Element tangent against automatic differentiation 5e-15.

## Predictions made in advance (right or wrong, both recorded)
1. Whole verdict: pass. `all, frozen` of the 9 states of group A are all below 1e-12; all three load window states pass.
2. `all, exact`: small examples 5e-5 to 2e-3; production models 1e-6 to 1e-4. `contact, exact`: 1e-3 to 1e-2.
3. Group S: `all, frozen` of `v05d_reg_flsym` 5e-4 to 3e-3; `v05d_reg_p007sym`: if frictionless contact is active in that model, `all, frozen` 1e-4 to 5e-3, otherwise below 1e-12 like `v05d_reg_p007tied` (I do not know in advance whether p007 has it; p005 has 296).
4. All controls read 1.0e-6.
5. Coverage: stick, slip and frictionless are all present; at least 3 dynamic states with friction pass.

## What must not be said
- Do not say "V5 passes": the Taylor order of the as-shipped form is 1; the verdict of the first registration is "cannot be judged"; V5 is at most recorded as partly passed, pending the decision of the project lead.
- Do not say this method of measurement is independent of automatic differentiation: the contact part of K is itself built from `pair_forces*` with automatic differentiation; what is compared here is two program paths (`pair_forces*` against `sliding_fn`), not two mathematical methods. The evidence that does not rely on automatic differentiation is the Taylor test of the first registration (7 states).
- Do not extend to things not tested: the step that reduces to rigid body and joint degrees of freedom (`_assemble`), integration point contact (off by default), and the inertia terms of the rigid bodies themselves are not in this method of measurement.
- Do not infer the convergence speed or the accuracy of the answer from the size of the approximations.
- Do not say gpufe is verified or can be used for ranking and verdicts; do not change the defaults and do not move the thresholds. Restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v05d_reg_*.json` (11 states), `v05d_reg_readout.json`, `v05d_regsym_readout.json`
- Log files `results/gpufe_verify/v2/logs/v05d_reg_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V5D_CONCLUSION_AUDIT.md`
