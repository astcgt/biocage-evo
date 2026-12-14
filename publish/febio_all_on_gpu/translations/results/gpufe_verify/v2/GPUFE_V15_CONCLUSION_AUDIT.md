<!-- translation of results/gpufe_verify/v2/GPUFE_V15_CONCLUSION_AUDIT.md; source sha256 1458893ace1563b5a7536c4e321944b226479f63bdf4f573f8b934561bdd009e -->
# GPUFE_V15 conclusion audit

**Audit time**: 2026-12-14 20:05 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V15_PREREGISTRATION.md
**Verdict**: pass (通過)

## Conclusion sentence

V15 (coordinate invariance, balanced energy account) is registered as "pass" (looking at the shipped default). When the whole deck is rotated by 10 degrees and computed again, the rigid plate displacement rotated back differs from the original by at most 7e-12 mm (threshold 0.001 mm); the contact force under rotation plus translation differs by a relative 2.9e-13 at most; the worst energy balance is 0.76 % (threshold 1 %); the lowest account value of dissipation is −0.45 % of the external work (tolerance −1 %); the dissipation during sliding is within 0.19 % of mu x normal force x travel.
The leg with the option `friction_anchor='return_map'` switched on also passes.

## 1. Method

- Physical quantity measured by the instrument: A is a displacement difference (mm); B is the ratio of the contact force difference to the largest contact force; C1, C2, C3 are ratios of an energy difference to an energy (external work, strain energy, penalty spring energy, dissipation, unit N·mm).
- Physical quantity of the truth / comparison object: the exact answer of A is 0 mm (the coordinates are rotated, and the answer just rotates with them); the exact answer of B is 0 (the force rotates with them); the exact answer of C1 is 0 (energy conservation); the exact answer of C2 is that dissipation is not smaller than 0; the exact answer of C3 is the Coulomb dissipation mu x normal force x slip travel.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each read-out is one definite number against a line fixed in advance; there is no sampling distribution; the denominators (maximum external work, final value of D, maximum contact force) are not near 0 on any report (the smallest external work is 0.0385 N·mm).

- Sample size: n = 6 reports (4 block, 2 slide) x 2 legs = 12 verdict cells; each block cell is two computations (rotated and unrotated, 160 increments each), each slide cell is one computation (40 increments), 20 gpufe computations in all. The 7 registered names each ran once, all exit codes are 0.
- Coverage: all 20 computations converged to t = 1; the read-out controls fired in all 12 cells. Block: stiffness 10 and 650 MPa, tangential force 0.5 and 0.9 times the limit, normal force 8 N. Slide: mu 0.35 (press 0.04 mm) and mu 0.2 (press 0.01 mm). gpufe had not run any of the six parameter sets before.
- Denominator / null distribution shape: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v15_reg_readout.json).

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. V15 is a new test listed by the plan, and the thresholds follow the plan (slip 0.001 mm, energy 1 %).
  - results/gpufe_verify/v2/GPUFE_V12_CONCLUSION_AUDIT.md: consistent. V12 judged that the default algorithm drifts on the soft block at 0.9 times. The same is seen this time (plate displacement of `reg_E10_r09`, default 0.534 mm, option 0.226 mm); the drift is a positive dissipation in energy (0.71 of the external work of 1.98 N·mm), so it does not violate the energy check. That V15 passes does not mean that the V12 problem does not exist.
  - results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md: consistent. V11 confirmed that the force ratio during sliding is mu; here, on the same kind of deck, the dissipation also matches mu x normal force x travel.
  - results/gpufe_verify/v2/v15_dev160_E650_r05.json: consistent. In development, the final value of D on the fully stuck hard block is −0.5 % of the external work; this time it is −0.3 % to −0.4 % (`reg_E650_r05`), with the lowest point −0.45 %. When stuck the law is elastic and D should be 0. Found out afterwards (development, 2026-12-14 20:15, `results/gpufe_verify/v2/v15_dev_b0_E650_r05_n20.json`, `v15_dev_b0_E650_r05_n160.json`): this is caused by the starting point of the accounting of this test program. When the two faces just touch (gap 0), the centred rounded penalty already has a contact force of 3.2 N and the matching spring energy; the registered account starts from "force 0, energy 0". With the same parameters, when the starting point is changed to the actual contact state, the lowest value of C2 goes from -2.77 % (20 increments) and -0.445 % (160 increments) to -0.0007 % and -0.00013 %. The registered numbers are kept as they are and were not rerun; the verdict does not change.

## 4. Logic

1. The 7 registered names each ran once with exit code 0; the program and the registration are in the same commit (d1e7684); the `dirty_gpufe` of the source record is true, because of `gpufe/verify/v17g_hold_restart.py` from another line of work, and the execution record shows that this is the only file of `gpufe/` that differs from HEAD (evidence: results/gpufe_verify/v2/v15_reg_readout.json, results/gpufe_verify/v2/GPUFE_V15_PREREGISTRATION.md)
2. The read-out controls fired in all 12 cells: A without rotating back 0.0015 to 0.104 mm (> 0.001); B without rotating back 0.115 to 0.129 (> 1e-6); C1 with the strain energy multiplied by 1.1 is 3.9 % to 7.2 % (> 1 %); C2 with the sign reversed is −0.52 to −1.11 (< −1 %); C3 with mu multiplied by 1.05 is 4.6 % (> 1 %) (evidence: results/gpufe_verify/v2/v15_reg_readout.json)
3. A: four block reports, two legs, maximum 7.0e-12 mm -> pass (evidence: results/gpufe_verify/v2/v15_reg_E650_r05.json, results/gpufe_verify/v2/v15_reg_E10_r09.json)
4. B: six reports, two legs, original and rotated deck, the largest relative force difference is 2.9e-13, the stick-slip flags are all the same, the largest gap difference is 7.5e-16 mm -> pass (evidence: results/gpufe_verify/v2/v15_reg_E650_r05.json, results/gpufe_verify/v2/v15_reg_s02.json)
5. C1: the four reports of `shipped` are 0.009 %, 0.76 %, 0.06 %, 0.28 %; the four reports of `rmap` are 0.009 %, 0.10 %, 0.06 %, 0.11 % -> pass (evidence: results/gpufe_verify/v2/v15_reg_E10_r09.json, results/gpufe_verify/v2/v15_reg_readout.json)
6. C2: block lowest −0.45 % (`reg_E650_r05`, the same for both legs), the rest −0.39 % to −0.004 %; slide lowest −0.25 % and −0.06 % -> pass (evidence: results/gpufe_verify/v2/v15_reg_E650_r05.json, results/gpufe_verify/v2/v15_reg_s02.json)
7. C3: two slide reports, two legs, 0.10 % to 0.19 %; no node is stuck in the sliding window -> pass (evidence: results/gpufe_verify/v2/v15_reg_s035.json, results/gpufe_verify/v2/v15_reg_s02.json)
8. Predictions right and wrong: the verdict is right; A, B, C3, the same verdict for `rmap`, convergence and controls are right; the hard-block C2 falls inside the predicted range. C1 was wrong: predicted <= 0.6 %, the actual maximum is 0.76 % (`shipped` of `reg_E10_r09`) (evidence: results/gpufe_verify/v2/GPUFE_V15_PREREGISTRATION.md, results/gpufe_verify/v2/v15_reg_E10_r09.json)

## 5. Scale

- This effect: the read-out closest to the threshold is C1 = 0.76 % (`reg_E10_r09`, `shipped`); next is C2 = −0.45 % (`reg_E650_r05`). A is 8 orders of magnitude from the threshold, and B is more than 3 orders of magnitude from the threshold.
- Effect known to be detectable in the same data: threshold 1 %; the control "strain energy 10 % too large" is 3.9 % on the same report.
- Ratio: 0.76 (0.76 % / 1 %). The two energy items are "pass, but less than 3 times from the threshold"; the two coordinate-invariance items pass by a wide margin.

## 6. What cannot be claimed

- We cannot say "the contact is also objective when it follows a large rigid-body rotation during the computation": A rotates the whole deck statically by one angle, and B rotates at one state. The stick point stores barycentric coordinates on the master triangle, which should be objective by structure; this is said from the program, not measured.
- We cannot read the registered C2 numbers (−0.45 % and so on) as the dissipation error of the solver: it is the error of the accounting starting point of this test program (see background item 4, found out afterwards in development, not a registered result). At registration I wrote it as "inferred to be account and convergence error", and the "convergence error" half of that is wrong.
- Recording V15 as pass carries three points that I set or did not test (C2 tolerance −1 %; the increment count 160 was chosen after seeing development results; rigid-body rotation during the run was not tested), listed as platform pending item 66.
- We cannot say "the drift of V12 is not a problem": the drift is legal in energy (positive dissipation), so this item cannot see it.
- We cannot extend this to the formal decks: small blocks, static steps, hexahedra, normal force 8 N; the formal decks are dynamic steps with tetrahedral bone.
- We cannot record the result of the `rmap` leg as an item verdict; we cannot lift restriction R04 or change the capability labels; neither the defaults nor the thresholds were changed. The 1e-9 of B and the −1 % of C2 were set by me; the plan only says "dissipation >= 0".
