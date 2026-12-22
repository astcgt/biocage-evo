<!-- translation of results/gpufe_verify/v2/GPUFE_V5E_CONCLUSION_AUDIT.md; source sha256 d883e088af3ef0f15846e53dba07f97d33d5b8c1f5a05d2f97c07feca0fa1973 -->
# GPUFE_V5E conclusion audit

**Audit time**: 2026-12-23 00:22 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V5E_PREREGISTRATION.md
**Verdict**: cannot be computed (算不出)

## Conclusion sentence

The verdict of GPUFE_V5E (is the tangent the derivative of the residual, third registration) is "cannot be computed (算不出)": 8 of the 9 states of group A passed, and the 9th (the extension window of the tied model p011) did not reach the probe time, because gpufe with the as-shipped settings diverged in the rotation step at t = 3.35 and still did not converge after 6 cuts; this is the solver failing to reach it, not a wrong measurement of the tangent. Following the rule fixed in advance, if one state cannot be computed, the whole registration is "cannot be computed", and V5 stays DEV.
The gate of the method of measurement (the three checks in the program) passed. The 8 states that reached the probe point, 24 sets of seeds: `all, frozen` at most 5.7e-16 (threshold 1e-8), `contact, frozen` at most 5.8e-14, all 24 sets of the control with a planted 1e-6 read 1.0000e-6; all three contact states stick, slip and frictionless are covered, and all 3 states that are dynamic with friction passed.

## 1. Method

- Physical quantity measured by the instrument: d = |K v + J v| ÷ |K v|: the difference between the force of the tangent times the direction (N) and the derivative of the residual along the same direction (N), divided by the size of the former (dimensionless).
- Physical quantity of the truth / comparison object: if the tangent is the derivative of the residual, the theoretical value of d is 0 (dimensionless); the threshold 1e-8 was set by me, and item 73 (c) of the project lead agreed that it can stand side by side with the Taylor order.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each seed of each state is one deterministic computation, compared with thresholds fixed in advance; there is no sampling distribution; the denominator |K v| is of the order of thousands to millions, the smallest |K_c v| is about 14, neither comes close to 0 (the values of each state are in the report files).

- Sample size: n = 8 model states that reached the probe point × 3 seeds (31, 32, 33) = 24 sets; in addition 2 small example states of the gate × 3 seeds. Each of the 13 registered names was run once: 11 have exit code 0, `v05e_reg_p011tied` and `v05e_reg_p011sym` have exit code 1.
- Coverage: slave surface nodes, stick at most 778 (`v05e_reg_p125win`), slip at most 1116 (`v05e_reg_p117rel`), frictionless at most 16 (`v05e_reg_fl`) and 15 (`v05e_reg_p110win`); 3 states are dynamic with friction contact (load windows of p105, p125, p110). The tied model has 0 states (p011 did not reach the probe point), so the tangent of the tied contact was **not measured** this time.
- Shape of the distribution of the denominator / null: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v05e_reg_readout.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: pending. The plan says Taylor order 1.9–2.1; the threshold 1e-8 of this method of measurement was set by me, and the project lead has agreed to use it side by side; the verdict of this one is "cannot be computed", so there is no new verdict on V5.
  - results/gpufe_verify/v2/GPUFE_V5_CONCLUSION_AUDIT.md: consistent. The verdict of the first registration (Taylor) was "cannot be judged", with frozen order 2.00 in 7 states; in this one the frozen read-outs of 8 states are below 1e-15, the direction agrees.
  - results/gpufe_verify/v2/GPUFE_V5D_CONCLUSION_AUDIT.md: consistent. That one is void (the third check of the method of measurement used a guessed range); it observed frozen at most 5.8e-16 in 9 states, and the maximum in the 8 states of this one is 5.7e-16. Its tied model p007 reaches t 3.8 with the as-shipped settings; p011 of this one does not reach it; the two designs are different, so there is no contradiction.
  - results/gpufe_verify/v2/v05c_regsym_readout.json: consistent. For the symmetrized tangent the Taylor test read 1.5e-3 to 3.3e-3 (small example); the direct subtraction in the gate of this one gives p = 1.42e-3 to 1.83e-3 (denominator of the full model), the same order of magnitude.

## 4. Logic

1. Registration commit ac3ddea (template time 23:25, commit 23:26:30), and the runs came only after it; each of the 13 names was run once from 23:27 to 00:21, and the records of `regrun.sh` are all there; `dirty_gpufe` in the provenance record is true, because of `gpufe/verify/v17g_hold_restart.py` of another work line, and this program does not read it (evidence: results/gpufe_verify/v2/GPUFE_V5E_PREREGISTRATION.md)
2. The gate of the method of measurement passed, and the program ran it first and wrote the file first: `all, frozen` of check 1 is 3.9e-16 to 4.4e-16 (required below 1e-12); the control of check 2 reads 1.0000e-6; p of check 3 is 1.42e-3, 1.47e-3, 1.83e-3, |d_s − p| is at most 2.1e-17 (required within 1e-8, p not less than 1e-6) (evidence: results/gpufe_verify/v2/v05e_reg_gate.json)
3. The 8 group A states that reached the probe point pass for every seed: `all, frozen` small examples 3.6e-16 to 4.6e-16, production friction models 5.6e-16 to 5.7e-16; `contact, frozen` (the denominator is |K_c v|) small examples 2.4e-15 to 5.8e-14, production friction models 2.0e-14 to 4.9e-14; all 24 control sets are 1.0000e-6 (evidence: results/gpufe_verify/v2/v05e_reg_readout.json)
4. The tied model p011 did not reach the probe point in both runs: `matrix="general"` and the default (symmetrized) both stopped at t = 3.35078 (a dynamic rotation step; 60 iterations, residual 1.0e7 and 1.6e7 N, 6 cuts); a residual this large is divergence, not being stuck at the edge of the tolerance (evidence: results/gpufe_verify/v2/logs/v05e_reg_p011tied.log)
5. Following the registered rules: probe point not reached → that state is not computable → the whole registration is "cannot be computed"; in addition, "all 13 names must have exit code 0" was also not met. The two rules give the same result, and no rule was changed afterwards (evidence: results/gpufe_verify/v2/GPUFE_V5E_PREREGISTRATION.md)
6. Size of simplification 1 (normals treated as constants), reported only: `all, exact` small examples 7.3e-5 to 9.8e-4, release step 3.8e-5, the three load windows 2.0e-6 to 5.0e-6; `contact, exact` small examples 2.0e-3 to 8.0e-3, release step 4.5e-3, load windows 1.1e-4 to 3.5e-4. Simplification 2 (symmetrization): only p of the small example in the gate = 1.4e-3 to 1.8e-3; there are no data for p011 of group S (evidence: results/gpufe_verify/v2/v05e_regsym_readout.json)
7. Predictions right or wrong: 1 is right (all three checks of the gate pass, p is between 3e-4 and 5e-3, |d_s − p| is below 1e-12). 2 is wrong: the whole verdict is not "passed"; the 8 states that reached the probe point are indeed all below 1e-12, but I did not expect that p011 would fail to reach it. 3 is partly wrong: `all, exact` are all within the predicted range; `contact, exact` in the three load windows is 1.1e-4 to 3.5e-4, below the predicted lower edge of 1e-3. 4 has no data. 5 is right on the control, right on the coverage, right on the 3 dynamic states with friction passing (evidence: results/gpufe_verify/v2/v05e_reg_readout.json)

## 5. Scale

- This effect: the read-out of the method of measurement for an error of known size. A planted relative error of 1e-6 reads 1.0000e-6 in all 24 sets; for the real symmetrization term of 1.4e-3 to 1.8e-3, the read-out differs from the direct subtraction of the two tangents by 2e-17.
- Known detectable effect in the same data: the planted 1e-6 (100 times larger than the threshold 1e-8).
- Ratio: 1.00 (control read-out ÷ planted value). So the method of measurement can resolve an error of 1e-6; the largest read-out of the 8 states that reached the probe point is 5.7e-16, 7 orders of magnitude below the threshold 1e-8. The verdict "cannot be computed" comes entirely from the one missing state, not from any measured number.

## 6. What cannot be claimed

- Do not say "V5 passes": the verdict of this registration is "cannot be computed"; the verdict of the first was "cannot be judged" and the second was void. V5 stays DEV.
- Do not state the numbers of the 8 states as "the whole registration passed"; what can be said is "the 8 states that reached the probe point all meet the threshold, and the tied model was not measured".
- Do not say the tangent of the tied contact has a problem or has no problem: it was not measured this time. The 5.6e-16 that the void GPUFE_V5D observed on p007 is only an observation.
- Do not describe the divergence of p011 as a problem of the tangent or as having a known cause: the cause was not investigated. The fact that can be stated is: gpufe with the as-shipped settings cannot compute up to t 3.5 on the extension input file of the tied design p011, and it is the same for both matrix forms. This matter is related to V20 (the tied window) and is recorded separately.
- Do not say the tangent has "no simplification": the as-shipped form has two stated simplifications, for their sizes see point 6 of section 4.
- Do not say this method of measurement is independent of automatic differentiation; do not extend to things not tested (the step that reduces to rigid body and joint degrees of freedom, integration point contact, the inertia terms of the rigid bodies themselves).
- Do not infer the convergence speed or the accuracy of the answer from the size of the simplifications.
- Do not lift restriction R04 or change the capability labels; neither the defaults nor the thresholds were changed.
