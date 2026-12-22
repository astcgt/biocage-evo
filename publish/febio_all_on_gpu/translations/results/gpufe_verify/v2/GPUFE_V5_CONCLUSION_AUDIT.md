<!-- translation of results/gpufe_verify/v2/GPUFE_V5_CONCLUSION_AUDIT.md; source sha256 36751d43ededc1b7a01e3184f22713f95f6de233c1784a6078ac413f8255ea62 -->
# GPUFE_V5 conclusion audit

**Audit time**: 2026-12-22 05:41 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V5_PREREGISTRATION.md
**Verdict**: cannot be judged (無法判定)

## Conclusion sentence

The verdict of this registration of V5 (is the tangent the derivative of the residual) is "cannot be judged (無法判定)": 7 of the 8 states of group A pass (after the vertex normals are fixed, the Taylor order is 1.996 to 2.004), and for the 8th (the extension load window of the production friction model p079, dynamic step) 2 of the 3 seeds are "not resolved": the order is still climbing toward 2 (the smallest three pairs 1.81, 1.89, 1.93) when it meets the rounding noise floor. This state shows no plateau of a first-order term, but order 2 was not measured either; so for this kind of state, "dynamic load window with friction", this registration has no conclusion.
Measured facts (not a verdict): the tangent has two deliberate approximations. One, the vertex normals are treated as constants: the order of the as-shipped form is 1. Two, when no friction is active the tangent of the frictionless contact takes the symmetric part: for the same small example, changing only the `matrix` option changes the order from 2.0 to 1.0; the default of the production tied model (p005) is this form.

## 1. Method

- Physical quantity measured by the instrument: the logarithmic slope (order, dimensionless) of the Taylor remainder R(e) = |r(x + e v) − r(x) + e K v| (force, N) between two neighbouring step sizes, and the relative size R ÷ (e |K v|) (dimensionless) of the first-order term.
- Physical quantity of the truth / comparison object: if the tangent is the derivative of the residual, the theoretical value of the order is 2 (dimensionless); the band of the plan is 1.9 to 2.1.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each seed of each state is one deterministic computation, compared with a band fixed in advance (1.9–2.1); there is no sampling distribution; the denominator |K v| is the norm of the tangent times the direction and does not come close to 0.

- Sample size: n = 10 model states (8 in group A, 2 in group S) × 3 seeds (11, 12, 13); each of the 13 registered names was run once, and all exit codes are 0.
- Coverage: the probe points of all 10 states were reached; the control (tangent multiplied by 1.001) responded in all 30 sets; the second control (multiplied by 1.0001) responded in all 8 states of group A. Slave surface nodes that the group A states with a pass kept in the all-terms test: stick at most 251 (p038), slip at most 1340 (p038), frictionless at most 293 (p005); the not resolved p079 has stick 701, slip 5, frictionless 9. The reduced tests of the production models (A reduced) are all not computable in group A (there are node switches at every step size).
- Shape of the distribution of the denominator / null: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v05c_reg_readout.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. The plan says "convergence order 1.9–2.1; deliberate approximations must be stated". The order of the as-shipped form is 1, so the literal threshold is not met; this registration measures the two approximations separately. The status of V5 stays DEV, following the mapping fixed in the registration.
  - results/gpufe_verify/v2/v05_tangent_w_extension.json: consistent. The element tangent differs from automatic differentiation by 5e-15; this time the E tests without contact are order 2.0 in all 10 states.
  - results/gpufe_verify/v2/v05_taylor_dev_prod_t2.35.json: consistent. The old program read 1.1–1.5 on the production model, which is the result of not excluding switching pairs and not fixing the normals; this time the production state of the release step (p038) gives 1.997–2.004 after the normals are fixed.
  - results/gpufe_verify/v2/v05c_devF_readout.json: consistent. All 7 development states pass; among them the load window state used in development (p014 t 3.9) passes, and the load window state used in the registration (p079 t 3.8) is not resolved. The development one cannot replace the registered one.
  - results/gpufe_verify/v2/v05c_devFsym_readout.json: consistent. The symmetrized small example read order 1.0 and size 1.8e-3 in development; the registered small example (different press and drag amounts) reads 1.5e-3 (all terms) to 3.3e-3 (only frictionless contact kept).
  - results/gpufe_verify/v2/GPUFE_V15_CONCLUSION_AUDIT.md: consistent. The state with the whole example rotated by 10 degrees (`reg_rot650`) is at the same level as the one not rotated (1.997–2.001 against 1.999–2.002).

## 4. Logic

1. Each of the 13 registered names was run once, exit code 0; program commit 20e41dd, registration commit 536bcd1, the sequence is proven by the commit sequence; `dirty_gpufe` in the provenance record is true, because of `gpufe/verify/v17g_hold_restart.py` of another work line (evidence: results/gpufe_verify/v2/v05c_reg_readout.json, results/gpufe_verify/v2/GPUFE_V5_PREREGISTRATION.md)
2. The gates pass: the controls of the 3 seeds of each state all respond (order 1.0, size 1.0e-3); P1 without contact passes in every state (evidence: results/gpufe_verify/v2/v05c_reg_readout.json, results/gpufe_verify/v2/v05c_regsym_readout.json)
3. 7 states of group A pass: judged order with fixed normals, small examples 1.996–2.002 (`reg_slip035`, `reg_slip02`, `reg_stick650`, `reg_rot650`, `reg_fl`), production release step `reg_p038rel` 1.997–2.004, production tied model `reg_p005tied` 2.000 (evidence: results/gpufe_verify/v2/v05c_reg_readout.json)
4. The 8th state of group A, `reg_p079win`: seed 11 passes (all terms 1.943–1.984); the all-terms tests of seeds 12 and 13 are 1.813–1.932 and 1.841–1.943, and the orders of the smallest pair are 1.93 and 1.94 (not below 1.5), so it is "not resolved" and not "fail". Read-out `not resolved` → verdict "cannot be judged" (evidence: results/gpufe_verify/v2/v05c_reg_p079win.json, results/gpufe_verify/v2/v05c_reg_readout.json)
5. On the not resolved state, R ÷ (e |K v|) of the fixed-normal tests at the smallest countable step size: all-terms test 8.5e-6, test that keeps only friction contact and moves only slave surface nodes 4.3e-5. This is the upper bound of "there is no first-order term larger than this", not a measured first-order term (evidence: results/gpufe_verify/v2/v05c_reg_p079win.json)
6. Size of approximation one (normals treated as constants), each with the test name and the denominator: all-terms node test (the denominator is |K v| of the full model), small examples 3.2e-5 to 7.2e-4, production release step 4.4e-5; test that keeps only friction contact and moves slave plus master surface nodes (the denominator is |K v| of that test), small examples 4.6e-5 to 1.2e-3, production release step 1.3e-4; test of the load window that keeps only frictionless contact (facet joints, 9 nodes) 1.4e-2, while the all-terms test of the same state resolved no first-order term. For tests that move only slave surface nodes, exact and frozen are the same (evidence: results/gpufe_verify/v2/v05c_reg_slip035.json, results/gpufe_verify/v2/v05c_reg_p038rel.json, results/gpufe_verify/v2/v05c_reg_p079win.json)
7. Approximation two (symmetrization), group S, reported only: the small example `reg_flsym` is still order 1.0 with fixed normals, first-order term 1.5e-3 (all terms) to 3.3e-3 (only frictionless contact kept); the same example with `matrix="general"` (`reg_fl`) is order 2.0. Production tied model `reg_p005sym`: the test that keeps only frictionless contact and moves only slave surface nodes is order 1.0 with first-order term 1.4e-3; the all-terms test reads 1.8e-6 (the denominator is the full model). The frictionless contact of that model is one face of the cage (296 nodes), not the facet joints (0 nodes) (evidence: results/gpufe_verify/v2/v05c_regsym_readout.json, results/gpufe_verify/v2/v05c_reg_p005sym.json, results/gpufe_verify/v2/v05c_reg_fl.json)
8. Predictions right or wrong: 1 went to the 30 % branch that I wrote (the load window of p079 was not resolved → cannot be judged); 2, 3, 5, 6 right; the premise of 4 was wrong (I thought that what would be symmetrized in the tied model was the facet joints, but it is actually the frictionless face of the cage, so `reg_p005sym` fails); 7 is mostly right, but the reduced test of seed 11 of `reg_p005sym` is computable (evidence: results/gpufe_verify/v2/GPUFE_V5_PREREGISTRATION.md, results/gpufe_verify/v2/v05c_regsym_readout.json)

## 5. Scale

- This effect: on the not resolved state, the upper bound of the first-order term is 4.3e-5 (relative size).
- Known detectable effect in the same data: a planted error of 1e-4 (second control) is seen in the same state; a planted 1e-3 is certainly seen.
- Ratio: 0.43 (4.3e-5 ÷ 1e-4). The upper bound is smaller than the smallest planted amount that can be seen, but the order did not enter the band, so we can only say "not seen", not "does not exist".

## 6. What cannot be claimed

- Do not say "V5 passes": the verdict of this registration is cannot be judged; and the order of the as-shipped form is 1, so the literal threshold of the plan is not met. V5 stays DEV.
- Do not say "the tangent has been verified on the dynamic load window with friction": among the registered states only one is of this kind, and it is the not resolved one. In development the load window of another design passed, but that is development data and cannot replace it.
- Do not say "the normals and the symmetrization are the only missing terms": say only that on the 7 passed states no other first-order term larger than 3.0e-5 was seen (for the upper bound of each state see the read-out file).
- Do not state 1.4e-2 as "the size of approximation one is 1.4 %": it is the sub-test that keeps only the 9 nodes of the facet joints, and the denominator is |K v| of that sub-test itself; under the full-model denominator nothing was resolved.
- Do not infer the convergence speed or the accuracy of the answer from the size of the approximations: the residual is computed exactly, and the iteration count was not measured here.
- Do not extend to things not tested: integration point contact (off by default), the switching points themselves, the excluded switching pairs, the reduced degrees of freedom of the production models when there is contact.
- The rules (the 3 pairs with the smallest steps, 1/4 decade, the "not resolved" category) were set only after seeing the results of the development state p014; the states and seeds used in the registration are new.
- Do not lift restriction R04 or change the capability labels; neither the defaults nor the thresholds were changed. Whether to change the default of `matrix` is for the project lead to decide.
