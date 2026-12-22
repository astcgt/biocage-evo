<!-- translation of results/gpufe_verify/v2/GPUFE_V5D_CONCLUSION_AUDIT.md; source sha256 a5d4ca57f7b144c7b3db451d0e2cec11267774f3d5204dccdbb232ad3c6b20c6 -->
# GPUFE_V5D conclusion audit

**Audit time**: 2026-12-22 06:22 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V5D_PREREGISTRATION.md
**Verdict**: cannot be judged (無法判定)

## Conclusion sentence

This registration GPUFE_V5D (tangent check that needs no step size) is **void**: of the three "checks of the method of measurement itself" fixed in advance, the third did not pass. `contact, frozen` of the symmetrized small example `v05d_reg_flsym` reads 6.00e-3, 5.00e-3 and 1.034e-2 for the three seeds; the band that I wrote is 1e-3 to 1e-2, and the worst seed exceeds the upper edge by 3.4 %. The registration says "if they are not reproduced, the whole registration is void", so this registration has no verdict (the verdict field is written "cannot be judged (無法判定)", following the convention of this project for void registrations), and V5 stays DEV.
Measured numbers (observations only, not a registered "pass"): 9 states of group A with 3 seeds each, `all, frozen` (the denominator is |K v| of the full model) at most 5.8e-16; `contact, frozen` (the denominator is |K_c v| of the contact part) at most 5.8e-14 in the friction models and 3.7e-12 in the tied model; all 27 sets of the control with a planted 1e-6 read 1.00e-6.

## 1. Method

- Physical quantity measured by the instrument: d = |K v + J v| ÷ |K v|: the difference between the force of the tangent times the direction (N) and the derivative of the residual along the same direction (N), divided by the size of the former (dimensionless).
- Physical quantity of the truth / comparison object: if the tangent is the derivative of the residual, the theoretical value of d is 0 (dimensionless); the threshold 1e-8 was set by me (it is not the threshold of the plan).
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each seed of each state is one deterministic computation, compared with thresholds and bands fixed in advance; there is no sampling distribution; the denominator |K v| is 1.8e3 to 8.5e5 and |K_c v| is 94 to 1.9e4, neither comes close to 0.

- Sample size: n = 11 model states (9 in group A, 2 in group S) × 3 seeds (21, 22, 23); each of the 13 registered names was run once, and all exit codes are 0.
- Coverage: the probe points of all 11 states were reached. Slave surface nodes in group A: stick at most 819 (`v05d_reg_p086win`), slip at most 1091 (`v05d_reg_p093rel`), frictionless at most 94 (`v05d_reg_p086win`); 3 states are dynamic with friction contact (load windows of p079, p026, p086). The tied model p007 has only 1 to 2 frictionless nodes in contact at the probe point.
- Shape of the distribution of the denominator / null: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v05d_reg_readout.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: pending. The plan says Taylor order 1.9–2.1; this method of measurement has no "order", the threshold 1e-8 was set by me, and it is a deviation from the plan; and this registration is void, so there is no new verdict on plan item V5.
  - results/gpufe_verify/v2/GPUFE_V5_CONCLUSION_AUDIT.md: consistent. The verdict of the first registration (Taylor) was "cannot be judged" and V5 stays DEV; this one is void, so the status does not change.
  - results/gpufe_verify/v2/v05c_reg_readout.json: consistent. For the state that the Taylor test did not resolve (extension window of p079), `all, frozen` reads 5.6e-16 to 5.8e-16 this time; this is an observed number, and because this registration is void it is not a registered conclusion.
  - results/gpufe_verify/v2/v05c_regsym_readout.json: consistent. The Taylor test measured a first-order term of 1.5e-3 (all terms) to 3.3e-3 (only frictionless contact kept) on the symmetrized small example; this method gives `all, frozen` 1.0e-3 to 2.5e-3 and `contact, frozen` 5.0e-3 to 1.03e-2. The orders of magnitude are the same; the denominators and the directions v differ, so the numbers cannot be compared one by one.
  - results/gpufe_verify/v2/v05d_dev_readout.json: consistent. In development (seeds 0, 5) `contact, frozen` was 3.0e-3 and 3.5e-3, and the band was set from these two numbers; the three registered seeds are spread more widely than these two.
  - results/gpufe_verify/v2/v05d_devsym_readout.json: consistent. Same as above.

## 4. Logic

1. Each of the 13 registered names was run once, exit code 0 (05:41 to 06:20); program commit 1e37a55, registration commit 7f4d221, report commit 832abde, the sequence is proven by the commit sequence; `dirty_gpufe` in the provenance record is true, because of `gpufe/verify/v17g_hold_restart.py` of another work line (evidence: results/gpufe_verify/v2/GPUFE_V5D_PREREGISTRATION.md, results/gpufe_verify/v2/v05d_reg_readout.json)
2. Gates one and two pass: `all, frozen` of `v05d_reg_slip035` is 3.2e-16 to 3.8e-16 (required below 1e-12); all 27 control sets of group A read 1.00e-6 (required ±10 %) (evidence: results/gpufe_verify/v2/v05d_reg_slip035.json, results/gpufe_verify/v2/v05d_reg_readout.json)
3. Gate three fails: `contact, frozen` of `v05d_reg_flsym` for seeds 21, 22, 23 is 5.999e-3, 5.000e-3, 1.0344e-2; the band is 1e-3 to 1e-2. The registration did not write which seed to use, and I take the worst seed following the rule used elsewhere in V5; 1.0344e-2 exceeds the upper edge. Changing to "two of the three" or taking the median after seeing the data would be moving the threshold, so it is not changed → the whole registration is void (evidence: results/gpufe_verify/v2/v05d_reg_flsym.json, results/gpufe_verify/v2/v05d_regsym_readout.json, results/gpufe_verify/v2/GPUFE_V5D_PREREGISTRATION.md)
4. Why the band was too narrow (inference): the band was set from the two development seeds (3.0e-3, 3.5e-3), leaving less than half an order of magnitude above and below; this read-out changes with the direction v, and the three registered seeds are spread from 5.0e-3 to 1.03e-2. No anomaly was seen in the method of measurement itself: the same example without symmetrization (`v05d_reg_fl`) has `contact, frozen` of 1.2e-15 to 1.7e-15 (evidence: results/gpufe_verify/v2/v05d_dev_flsym.json, results/gpufe_verify/v2/v05d_reg_fl.json)
5. Departure from the procedure: the registration says "if the control fails, end early and do not look at the main result". At 06:05 I first read the numbers of the 9 states that had finished, and only afterwards checked gate three; the lane script also ran the remaining names to the end as it was. So the main result was seen before the result of the gate was known (evidence: results/gpufe_verify/v2/v05d_reg_readout.json)
6. Observed numbers (not a verdict), 9 states of group A: `all, frozen` small examples 3.0e-16 to 4.6e-16, production friction models 5.6e-16 to 5.8e-16, tied model 5.6e-16 (the denominator is |K v| of the full model, about 8e5 for the production models, dominated by the elements). `contact, frozen` (the denominator is |K_c v|) small examples 6.7e-16 to 1.7e-15, production friction models 1.5e-14 to 5.8e-14, tied model `v05d_reg_p007tied` 3.2e-12 to 3.7e-12. The last one is higher than the "rounding is below 1e-13" written in the registration; the inferred cause is that the contact part is computed as "the whole K v minus the K v without contact", so two numbers of 8e5 subtract to leave 1e2 and the relative rounding is amplified; this cause was not tested separately (evidence: results/gpufe_verify/v2/v05d_reg_readout.json, results/gpufe_verify/v2/v05d_reg_p007tied.json)
7. Size of approximation one (normals treated as constants), reported only, each with its denominator. `all, exact` (denominator |K v| of the full model): small examples 2.8e-5 to 1.5e-3, production release step 3.1e-5 to 3.4e-5, the three load windows 1.3e-6 to 3.6e-6, tied model 3.3e-9 to 2.0e-8. `contact, exact` (denominator |K_c v|): small examples 5.5e-5 to 5.5e-3, production release step 4.4e-3 to 4.8e-3, the three load windows 6.5e-5 to 1.6e-4, tied model 2.8e-5 to 1.6e-4 (evidence: results/gpufe_verify/v2/v05d_reg_readout.json, results/gpufe_verify/v2/v05d_reg_p093rel.json, results/gpufe_verify/v2/v05d_reg_p086win.json)
8. Approximation two (symmetrization), group S, reported only: `all, frozen` of the small example `v05d_reg_flsym` 1.0e-3 to 2.5e-3, `contact, frozen` 5.0e-3 to 1.03e-2. `all, frozen` of the production tied model `v05d_reg_p007sym` 1.6e-8 to 3.0e-8, `contact, frozen` 1.4e-4 to 2.4e-4; this state has only 1 frictionless node in contact, so it hardly tests the symmetrization at all. `v05d_reg_p007tied` and `v05d_reg_p007sym` are also not the same state (2 nodes in contact against 1; the `matrix` option of the two computations differs, so the path to the probe point differs) (evidence: results/gpufe_verify/v2/v05d_regsym_readout.json, results/gpufe_verify/v2/v05d_reg_p007sym.json, results/gpufe_verify/v2/v05d_reg_p007tied.json)
9. Predictions right or wrong: 1 did not come about (the numbers are all below 1e-12, but the registration is void and there is no "pass"). 2 is wrong in several places: `all, exact` is below 5e-5 in `stick650` and `rot650` and below 1e-6 in the tied model; `contact, exact` is below 1e-3 in `stick650`, `rot650`, the three load windows and the tied model. The first half of 3 is right (`all, frozen` of `flsym` is within 5e-4 to 3e-3); the second half is wrong (`p007sym` reads 1.6e-8 to 3.0e-8, neither of the two branches). 4 is right for group A and `p007sym`; wrong for `flsym`: there the real term is larger than the planted one, and the control reads the real term (1.0e-3 to 2.5e-3), which I should have excluded in advance. The numbers of 5 are right (all three contact states are present, 3 dynamic states with friction), but the registration is void (evidence: results/gpufe_verify/v2/GPUFE_V5D_PREREGISTRATION.md, results/gpufe_verify/v2/v05d_reg_readout.json, results/gpufe_verify/v2/v05d_regsym_readout.json)

## 5. Scale

- This effect: the read-out of gate three exceeds the upper edge of the band by 3.4 % (1.0344e-2 against 1e-2).
- Known detectable effect in the same data: this read-out already differs by a factor of 2.1 among the three seeds (5.0e-3 to 1.03e-2); the control with a planted 1e-6 reads 1.00e-6.
- Ratio: 1.03 (1.0344e-2 ÷ 1e-2). The excess is much smaller than the spread among the seeds: this is what a band set too narrow looks like, not what a broken method of measurement looks like; but the band was fixed in advance and cannot be widened afterwards.

## 6. What cannot be claimed

- Do not say "V5 passes" or "V5 partly passes": this registration is void and has no verdict; the verdict of the first registration was "cannot be judged"; the Taylor order of the as-shipped form is 1. V5 stays DEV.
- Do not state the numbers of group A as "the result of a registration that passed": they are numbers observed in a void registration. Whether to accept them, or to open a new registration (new names, new seeds, the way the gate is computed written clearly in advance), is for the project lead to decide; I did not rerun, and I did not open a new registration on my own.
- Do not say this method of measurement is independent of automatic differentiation: the contact part of K is itself built from `pair_forces*` with automatic differentiation; what is compared here is two program paths, not two mathematical methods.
- Do not use the 3e-8 of `v05d_reg_p007sym` to say "symmetrization is negligible in the tied model": that state has only 1 frictionless node in contact. The size of the symmetrization in the tied model is still given by the numbers of p005 of the first registration (Taylor test that keeps only frictionless contact and moves only slave surface nodes, 1.4e-3; all-terms test 1.8e-6, denominator of the full model).
- Do not report only `all, frozen`: the denominator of the production models is dominated by the elements (|K v| about 8e5, |K_c v| about 1e2 to 2e4), so `contact, frozen` must be written too, with its own denominator.
- Do not extend to things not tested: the step that reduces to rigid body and joint degrees of freedom, integration point contact (off by default), the inertia terms of the rigid bodies themselves.
- Do not infer the convergence speed or the accuracy of the answer from the size of the approximations.
- Do not lift restriction R04 or change the capability labels; neither the defaults nor the thresholds were changed.
