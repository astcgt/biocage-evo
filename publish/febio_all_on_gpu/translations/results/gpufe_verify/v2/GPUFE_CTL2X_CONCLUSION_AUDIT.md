<!-- translation of results/gpufe_verify/v2/GPUFE_CTL2X_CONCLUSION_AUDIT.md; source sha256 4317956c61919d67b2f0966f3a6e3f7be45adc0b843c5f4b2d7a8afe71ab6195 -->
# GPUFE_CTL2X conclusion audit

**Audit time**: 2026-12-13 18:45 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_CTL2X_PREREGISTRATION.md
**Verdict**: pass (通過)

## Conclusion sentence

The three read-outs V3, V4 and V5b can all tell apart errors on the two sides of the threshold: when an error of 2 times the threshold is injected, all 49 rows are caught; when an error of half the threshold is injected, none of the 49 rows raises a false alarm; without injection, all five cases reproduce the original registered values.
V4 (threshold 1e-8): 14 rows read 2.000e-8, and 14 rows read 5.000e-9. V5b (threshold 1 %): 23 rows read 2.000 %, and 23 rows read 0.500 %. V3 (threshold 1e-6): 12 rows read 2.0000e-6 to 2.0002e-6, and 12 rows read 5.0000e-7 to 5.0019e-7.
This fills in the control required by item 4 of section 2 of the verification plan (injected amount = 2 times the threshold). The number of passed plan items does not change.

## 1. Method

- Physical quantity measured by the instrument: the read-out of the original registered program (relative difference of force or stress, dimensionless), taken after a defect of known size has been added to the output of the program under test.
- Physical quantity of the truth / comparison object: the threshold of the same kind of relative difference (V4 1e-8, V5b 1 %, V3 1e-6), and the injected amounts computed in advance from the thresholds (2 times and 0.5 times the threshold).
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each row's read-out is compared with a threshold fixed in advance, and the injected amounts are computed in advance from the threshold. The denominators are the same as in the original registration (internal force norm of each group, largest normal force, largest stress of that time step with a floor), and none of them can degenerate.

- Sample size: n = 5 commands, with 49 rows injected at 2 times and 49 rows injected at 0.5 times (V4: 2 input files × 7 rows; V5b: 23 rows; V3: 7 + 5 material blocks). V5b also has 7 rows that cannot be injected (no contact force, or stick and sliding do not both occur).
- Coverage: for V4, every element group, the springs, the net force and the net moment; for V5b, the three rounding widths; for V3, all 12 material blocks of the two states. Each read-out is injected with only one kind of defect.

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - `docs/GPUFE_VERIFICATION_PLAN.md`: consistent. Item 4 of section 2 requires the injected amount to be 2 times the threshold; this one does so, and the thresholds are unchanged.
  - `results/gpufe_verify/v2/GPUFE_STAGE1A_CONCLUSION_AUDIT.md`: consistent. The erratum has already withdrawn "the control proves discrimination". This one fills that gap, and the original verdict is not judged again. The worst V4 values without injection, 7.58e-13 and 9.23e-13, are the same as the original values.
  - `results/gpufe_verify/v2/GPUFE_V3_CONCLUSION_AUDIT.md`: consistent. The worst value of each material without injection is the same as in the original registration (largest 1.52e-8 and 1.02e-8).
  - `results/gpufe_verify/v2/v_ctl2x_v4_dev_p014.json`: consistent. The development result (tuning file) is the same: caught at 2.0e-8, no false alarm at 5.0e-9.
  - `results/gpufe_verify/v2/v_ctl2x_v3_dev_p014.json`: consistent. The development result is 2.000e-6 to 2.003e-6 and 5.000e-7 to 5.03e-7. The deviations this time are smaller (2.0002e-6, 5.0019e-7).
  - `results/gpufe_verify/v2/v_ctl2x_v5b_dev.json`: consistent. V5b has no input file, and the registered run and the development run are the same computation with the same numbers. This item can count only as a record, not as a blind test.
  - `human_study/DECISIONS.md`: consistent. Restriction R04 stays. The result of this one does not lift R04.

## 4. Logic

1. V4 production file p131: the worst value without injection is 7.58e-13, equal to the original registered value. The 7 rows injected at 2 times all read 2.000e-8 (> 1e-8, caught), and the 7 rows injected at 0.5 times all read 5.000e-9 (≤ 1e-8, no false alarm) (evidence: results/gpufe_verify/v2/v_ctl2x_v4_ctl2x_prod.json)
2. V4 full segment file (including the fibre material group): the worst value without injection is 9.23e-13, equal to the original registered value. 7 rows at 2.000e-8 are caught, and 7 rows at 5.000e-9 raise no false alarm (evidence: results/gpufe_verify/v2/v_ctl2x_v4_ctl2x_fsu.json)
3. V5b: the worst value without injection is 0, equal to the original registered value. The 23 rows injected at 2 times read 0.0200 (> 0.01, caught), and the 23 rows injected at 0.5 times read 0.0050 (≤ 0.01, no false alarm). 7 rows cannot be injected (evidence: results/gpufe_verify/v2/v_ctl2x_v5b_ctl2x.json)
4. V3 p105 extension state: the values of the 7 material blocks without injection are the same as in the original registration. Injected at 2 times they read 2.0000e-6 to 2.0002e-6 (caught), and injected at 0.5 times they read 5.0000e-7 to 5.0019e-7 (no false alarm). FEBio was not run, and the reference stress is the file left by the original registered run (evidence: results/gpufe_verify/v2/v_ctl2x_v3_ctl2x_p105_ext.json)
5. V3 p093 flexion state: for the 5 material blocks, injected at 2 times they all read 2.0000e-6, and injected at 0.5 times they all read 5.0000e-7 (evidence: results/gpufe_verify/v2/v_ctl2x_v3_ctl2x_p093_flex.json)
6. All five commands pass and the gate (reproducing the original values without injection) passes in all of them → by the registration the overall verdict is "pass" (evidence: results/gpufe_verify/v2/GPUFE_CTL2X_PREREGISTRATION.md)
7. Program version: HEAD was 870170f (the registered commit) both before and after the run. `gpufe/` has no difference from 6a10f6d to 870170f. The only uncommitted file is `gpufe/verify/v17g_hold_restart.py`, which is not used this time (evidence: results/gpufe_verify/v2/logs/ctl2x_git_before.txt)

Predictions right or wrong: all five commands pass (predicted 95 %) → right. The two places predicted as the most likely to go wrong (the fibre material group, the cortical bone) did not go wrong.

## 5. Scale

- This effect: the read-out when 2 times the threshold is injected, in units of the injected amount: V4 1.0000, V5b 1.0000, V3 1.0000 to 1.0001 (cortical bone, because its error without injection, 1.5e-8, is added on top of 2e-6).
- Known detectable effect in the same data: the injected amount itself (2 times the threshold). The floor without injection is 1e-12 to 1.5e-8, more than two orders of magnitude smaller than the injected amount.
- Ratio: 1.00 (read-out ÷ injected amount; the largest deviation is 1.0001). It means the read-out returns the injected error as it is, with no cover by rounding error and no amplification.

## 6. What cannot be claimed

- Do not say the programs under test of V3, V4 and V5b are therefore free of errors: this one proves only that the read-outs can tell apart errors on the two sides of the threshold.
- Do not say the read-outs catch all kinds of errors: each read-out was injected with only one kind of defect (V4: a gain error of the x component in the fixed coordinate system and one net-force defect; V5b: a proportional error of the normal force of the sliding branch; V3: a proportional error of the whole set of moduli).
- Do not say the main read-out of V5b has testing power: the normal force of the new formulation is computed before the stick-slip branch, so by its construction the main read-out is always 0, and V5b is still a regression check. This control of V5b is also not a blind test (there is no input file, and it is the same as the development run).
- Do not count this as a new passed item: of the 23 numbered items, 3 still pass in full (V22, V3, V4), plus the sub-item V5b.
- Do not say gpufe is "verified" or can be used for ranking or verdicts: R04 stays.
- This result is almost inevitable in double precision (the differences to be told apart are more than four orders of magnitude larger than the rounding error). Its value is to complete the record the plan requires. It is not a new finding.
