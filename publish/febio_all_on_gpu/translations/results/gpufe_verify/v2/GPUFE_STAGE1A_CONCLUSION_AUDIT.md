<!-- translation of results/gpufe_verify/v2/GPUFE_STAGE1A_CONCLUSION_AUDIT.md; source sha256 9b58b8ecc8ced0c5058e0eac13299517f163dfb46e054a3a37c078888d6887d2 -->
# GPUFE_STAGE1A conclusion audit

**Audit time**: 2026-12-13 17:54 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_STAGE1A_PREREGISTRATION.md
**Verdict**: pass (通過)

## Conclusion sentence

V4 (objectivity) and V5b (normal force continuous at the stick-slip switch) of stage 1 pass.
V4: for every element group, spring, and the net force and net moment of the whole, in both input files, the difference before and after rotation is at most 9.23e-13 (threshold 1e-8). The control row (reference force not rotated) is at least 0.389, which shows that the read-out can see a rotation error.
V5b: over 30 rows at the three rounding widths, the normal force difference between stick and sliding at the same penetration is 0 (threshold 1 %). The jump of the tangential force on the two sides of the Coulomb limit is 1.0e-6 (threshold 2e-6). The control of the old formulation differs by 0.917, which shows that this test catches the original defect.

## 1. Method

- Physical quantity measured by the instrument: the internal force vector (V4) and the contact normal force (V5b) computed by gpufe, taken as a relative difference between two states (dimensionless).
- Physical quantity of the truth / comparison object: the same kind of force computed by the same program in an equivalent state: for V4 "compute the force first, then rotate", for V5b the stick state at the same penetration. The truth is a mathematical identity, not FEBio.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: identity check, with the relative difference compared row by row against a threshold fixed in advance. The denominators are the internal force norm of each group (0.263 to 3.78e+04, none zero) and the largest normal force (rows with zero normal force are not given a relative difference).

- Sample size: n = 2 input files (V4: production friction file p131 extension, full segment file ar_pos_z; in total 8 element group rows, 2 spring rows, 2 whole-model rows) and 30 rows (V5b: 3 rounding widths × 10 penetrations).
- Coverage: V4 covers five materials (orthotropic, neo-Hookean tetrahedra and hexahedra, fibre, pre-strained Gent) and springs. It does not include contact. V5b has only one node on a plane.

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - `docs/GPUFE_VERIFICATION_PLAN.md` V4, V5b: consistent. The thresholds follow the plan. The "known defect" of V5b disappeared after the contact law was rewritten on 12-13, and the old formulation is kept as a control.
  - `results/gpufe_verify/v2/v04_objectivity_dev_fsu_intact.json`: consistent. The development result is 9.2e-13. The numbers of the full segment file this time are the same as it, because the reference files of the two directions are the same model (they differ only in the load, and this test does not use the load). So "not used during development" holds for this one only in the file name. The production file p131 is the model that was really not used.
  - `results/gpufe_verify/v2/v05b_stick_slip_normal_dev2.json`: consistent. The development result is the same (difference 0, control 0.92). This is a pure formulation test, and there is no reserved input to speak of.
  - `results/gpufe_verify/gate1c/gate1c_report.json`: consistent. The 209 % difference of the normal force from FEBio at wide rounding is another matter, and V5b does not cover it.
  - `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04: consistent. The result of this one does not lift R04.

## 4. Logic

1. V4 production file p131: four element groups 1.71e-13, 1.92e-13, 4.01e-13, 7.58e-13, spring 1.84e-14, whole-model net force 7.29e-18 and net moment 1.05e-18, all ≤ 1e-8. The control rows are 0.449 to 0.564, all > 1e-3 (evidence: results/gpufe_verify/v2/v04_objectivity_stage1a_prod.json)
2. V4 full segment file: four element groups 4.09e-13, 6.12e-13, 9.23e-13, 8.90e-13, spring 2.09e-14, whole 3.49e-18 and 3.41e-18, all ≤ 1e-8. The control rows are 0.389 to 0.509 (evidence: results/gpufe_verify/v2/v04_objectivity_stage1a_fsu.json)
3. V5b: the largest relative normal force difference over the 30 rows is 0; the largest tangential force jump is 1.0000012e-06 ≤ 2e-6; the largest difference between F_t / F_n and μ during sliding is 5.6e-17 ≤ 1e-9; 23 rows really go from stick to sliding; the control (old formulation, rounding 0.005 mm, penetration 5.4e-5 mm) is 0.917 > 1 % → V5b passes (evidence: results/gpufe_verify/v2/v05b_stick_slip_normal_stage1a.json)
4. Both questions pass → by the registration the overall verdict is "pass" (evidence: results/gpufe_verify/v2/GPUFE_STAGE1A_PREREGISTRATION.md)
5. Program version: at run time HEAD was c7620ff (the registered commit), and `gpufe/` has no difference from 9cfb721 to c7620ff. The only uncommitted items are two files not used this time (evidence: results/gpufe_verify/v2/logs/stage1a_git.txt)

Predictions right or wrong: V4 both pass (predicted 97 %) → right. V5b passes (predicted 97 %) → right.

## 5. Scale

- This effect: the largest V4 relative difference is 9.23e-13; the V5b normal force relative difference is 0.
- Known detectable effect in the same data: the floor of double-precision rounding, measured on another production file during development as 6.86e-13 (`v04_objectivity_dev2_prod.json`). The threshold 1e-8 is four orders of magnitude above it. The control rows 0.389–0.917 are more than five orders of magnitude above the threshold.
- Ratio: 1.35 (the largest V4 difference this time, 9.23e-13, ÷ the rounding floor of development, 6.86e-13). It means the result lies on the rounding error, and there is no identifiable systematic difference. It is still about ten thousand times away from the threshold 1e-8.

## 6. What cannot be claimed

- Do not say the contact force and the friction force are objective: V4 covers only the element internal forces and the springs. Coordinate invariance of contact is V15 of the plan, which has not been done yet.
- Do not say V5b covers all geometries: only one node on a plane was tested, and edges and vertices were not.
- Do not say the normal force at wide rounding (0.005 mm) is right: V5b says only that stick and sliding use the same normal force.
- Do not say gpufe is "verified" or can be used for ranking or verdicts: R04 stays. Of the 23 items, the three that pass are V22, V4 and V5b.
- The full segment file cannot count as evidence on a new model: it is the same model that ran during development.

## Erratum (2026-12-13 18:26, after the independent audit; the verdict does not change)

- The conclusion sentence says the control row "shows that the read-out can see a rotation error" and "shows that this test catches the original defect". These two sentences go too far:
  - The control of V4 (compare directly without rotating the reference force) is always 0.4–0.6 whenever the rotation is not zero. It cannot fail, so it cannot prove anything. The main read-out of V4 itself can fail (if the formulation is not objective, the difference will not be 1e-13).
  - The control of V5b computes the difference of two formulations (k·g against k·smooth_pos(g)) directly in the script, without passing through the contact program under test, and the old formulation is not kept in the program. With the current formulation, stick and sliding use the same normal force function, so the main read-out of V5b is structurally always 0. It is a regression check that prevents a return to the old formulation. It is not a test that has a chance to fail.
- Neither of these two controls follows the practice "inject an error of 2 times the threshold" of section 2.4 of the verification plan. The verdict (the main read-outs of both questions are within the threshold) is not affected, but "the control proves discrimination" cannot be claimed.
- V5b is a deterministic formulation check, and the registered result and the development result are the same row by row. "Register first, then run" has no meaning of a blind test here.
