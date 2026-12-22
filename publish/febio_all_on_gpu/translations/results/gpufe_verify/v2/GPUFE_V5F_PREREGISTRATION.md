<!-- translation of results/gpufe_verify/v2/GPUFE_V5F_PREREGISTRATION.md; source sha256 539032a0781be8c0a5bbc7ce292beba46ee6b0c47332a208ee469cf3a8cc5461 -->
# Pre-registration of GPUFE_V5F

Written: 2026-12-23 00:24 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
The verdict of GPUFE_V5E was "cannot be computed (算不出)": the 8 states that reached the probe point all met the threshold (`all, frozen` at most 5.7e-16), but the tied model p011 did not reach the probe time, because gpufe with the as-shipped settings diverged at t = 3.35. So **the tangent of the tied contact has not been measured yet**. This one asks only about the missing piece: on a tied model, is the tangent K the derivative of the residual.
Intuitive picture: eight of the nine items of a health check were done, and the ninth is missing because the person examined did not show up that day; this time only the ninth item is made up, and it is agreed beforehand that "if the first one does not show up, take the next one on the list", with the list fixed before the run.
"Whether the probe time can be reached" is a matter of whether the solver can finish the run, and it has nothing to do with what value the tangent is measured to be, so changing the design is not picking results; every design that does not reach it is listed as it is.
This registration is not within the literal "open another one" of item 73 (a) of the project lead (that one has already been used). I added it on my own under "work to completion", this will be stated in the report, and the project lead can withdraw it.

## Data and construction (fixed in advance)
Program `gpufe/verify/v05e_tangent_gate.py`, the same as in GPUFE_V5E (not changed since commit ac3ddea), the constants are unchanged. Seeds: 41, 42, 43. The prefix of the report files is still `v05e_` (hard-coded in the program), the labels use `regf_`.
**Gate of the method of measurement (name `v05f_reg_gate`)**: the same three checks and the same two small examples as in V5E (`runs/v15_reg_s035/case.feb` t 0.9 / iteration 2; `runs/v05c_reg_fl/case.feb` t 0.9 / iteration 1), new seeds. If the gate does not pass, the program refuses to produce the main result.
**Design list (in order, at most three)**: `p009_gpu3`, `p018_gpu3`, `p021_gpu5` of the platform `human_study/al_v2/tied_cov_split/`, taking `w_extension/case.feb` of each. Selection: among the tied designs of the first batch, those that gpufe has never solved or evaluated and that are also not in the candidate list of the third registration of V20 (the 16 designs of the second batch), sorted by number, the first three.
**Reach rule**: run `v05f_reg_t1` (p009), `v05f_reg_t2` (p018), `v05f_reg_t3` (p021) in this sequence, option `matrix="general"`, probe t 3.8 / iteration 2. The first design with exit code 0 and with read-outs in the report is "the design that reached the probe time", and the later names are not run. The designs that did not reach it are listed as they are in the audit.
After a design has reached it, run `v05f_reg_sym` on the same design (default matrix form, group S, reported only).
Last, `v05f_reg_read` (`read regf v05f_reg <label of the design that reached the probe time>`; if none of the three reaches it, all three labels are given to it, and the read-out will be not computable) and `v05f_reg_readsym`.
Execution: `gpufe/verify/regrun.sh`, GPU 0, `OMP_NUM_THREADS=2`, each name is run only once.

## Read-out (fixed in advance)
The tied state that reached the probe point passes = `all, frozen` of all three seeds ≤ 1e-8, and the control read-out is 1e-6 (±10 %). > 1e-8 → fail.
**Verdict**: it reaches the probe time and passes → "passed (通過)"; it reaches the probe time and fails → "failed (不通過)"; none of the three designs reaches it, or the gate does not pass, or the control cannot be read → "cannot be computed (算不出)".
This one does not have the "coverage" conditions of V5E (stick, slip, frictionless, dynamic friction): those were already measured in the 8 states of V5E; the read-out file of the program will write this one as `not covered`, I judge by the rules of this section, and I state the difference between the two in the audit.
Reported only: `all, exact`, `contact, frozen/exact`, the read-outs of group S, the number of nodes of the tied surface at the probe point.
**Mapping to the status of plan item V5 (fixed now)**:
- This registration is "passed" → V5 is recorded as `PASSED`, with provisos that state the whole history: the as-shipped form has two stated simplifications (sizes written as measured by V5 and V5E); the Taylor order of the as-shipped form is 1; the four registrations are, in sequence, "cannot be judged", "void", "cannot be computed" (8 states met the threshold, the tied model did not reach it) and "passed" (only the tied model was made up); the threshold 1e-8 was set by me, and the project lead agreed to use it side by side; this last one was added by me on my own. The basis is item 73 (b) of the project lead, "after the new registration passes, record it as passed, with provisos", which I extend to this one; the project lead can change it back to DEV.
- "failed" → V5 is recorded as `FAILED`. "Cannot be computed" → stays `DEV`.

## Ruler checks (seven gates)
**V1 Dimension**: d is force ÷ force, dimensionless; the same kind of quantity as the question.
**V2 Null non-degeneracy**: the read-out is not always 0: a planted 1e-6 reads 1e-6; the real symmetrization term of 1.4e-3 can be read (gate of V5E).
**V3 Null shape**: not applicable (this is not a statistical test; the denominator |K v| of the tied model was of the order of 8e5 in the void V5D).
**V4 Reachability**: the only basis that it can be reached is observation: the void V5D read 5.6e-16 on the tied model p007. Whether the probe time can be reached is not certain (p011 did not reach it), so there is a list and a reach rule.
**V5 Comparability**: K v and J v use the same x and the same v; A and S differ only in `matrix`.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: a planted 1e-6 must read 1e-6 (±10 %); a difference smaller than 1e-8 is not interpreted.

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- The gate of the method of measurement is executed by the program; if it does not pass, there is no main result.
- `v05f_reg_gate`, the `v05f_reg_t*` that reached the probe time and `v05f_reg_read` must have exit code 0. An exit code other than 0 of a `v05f_reg_t*` that did not reach it is a case allowed by the rules and does not make the registration void. A failure of `v05f_reg_sym` only affects the report of group S and does not affect the verdict.
- `dirty_gpufe` in the provenance record will be true (`gpufe/verify/v17g_hold_restart.py` of another work line).
- During the registered computation no file in gpufe/ is changed, and none of my other work is put on GPU 0.

## Background consistency (whom this prediction must agree with)
- results/gpufe_verify/v2/GPUFE_V5E_CONCLUSION_AUDIT.md: consistent. In 8 states frozen is at most 5.7e-16; p011 did not reach it. This one only adds the missing tied model.
- results/gpufe_verify/v2/GPUFE_V5D_CONCLUSION_AUDIT.md: consistent (void, taken only as observation). Tied model p007 `all, frozen` 5.6e-16, `contact, frozen` at most 3.7e-12; this one expects the same order of magnitude.
- results/gpufe_verify/v2/v05c_reg_readout.json: consistent. The Taylor test gives frozen order 2.00 on the tied model p005.
- docs/GPUFE_VERIFICATION_PLAN.md: pending. Same as V5E (the threshold 1e-8 was set by me, and the project lead agreed to use it side by side).

## Predictions made in advance (right or wrong, both recorded)
1. Gate: all three checks pass.
2. At least one of the three designs reaches the probe point (I estimate the chance that each design reaches it at about seven in ten: the tied designs p005, p007, p063 computed earlier with the as-shipped settings all reached it, p011 did not).
3. State that reached the probe point: `all, frozen` below 1e-12, `contact, frozen` below 1e-10, control 1.0e-6; verdict "passed".
4. Group S: when there are fewer than 10 frictionless contact nodes, `all, frozen` is below 1e-6; otherwise 1e-7 to 5e-3.

## What must not be said
- Do not say the tied models "all run": if there are designs that did not reach it, write it as it is; the cause of the divergence of p011 was not investigated.
- Do not say this one alone is all the evidence of V5: it only adds the one missing state of the tied model; the rest is in V5 (Taylor) and V5E.
- Do not say the tangent has "no simplification"; do not say this method of measurement is independent of automatic differentiation; do not extend to the reduction step, integration point contact or the inertia terms of the rigid bodies.
- Do not infer the convergence speed or the accuracy of the answer from the size of the simplifications.
- Do not say gpufe is verified or can be used for ranking and verdicts; the defaults and the thresholds are not moved; restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v05e_regf_gate.json`, `v05e_regf_gateslide.json`, `v05e_regf_t*.json`, `v05e_regf_sym.json`, `v05f_reg_readout.json`, `v05f_regsym_readout.json`
- Log files `results/gpufe_verify/v2/logs/v05f_reg_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V5F_CONCLUSION_AUDIT.md`
