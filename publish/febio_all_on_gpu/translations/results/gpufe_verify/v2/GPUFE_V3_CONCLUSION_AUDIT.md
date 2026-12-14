<!-- translation of results/gpufe_verify/v2/GPUFE_V3_CONCLUSION_AUDIT.md; source sha256 b8d16547aff39d557ef507833fe423e78b8f3da9a7351a8cb2041542a7d0e2e8 -->
# GPUFE_V3 conclusion audit

**Audit time**: 2026-12-13 18:01 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V3_PREREGISTRATION.md
**Verdict**: pass (通過)

## Conclusion sentence

V3 (for each material, over the production strain range, the stress equals that of FEBio) passes.
For the two reserved states there are 12 materials in total (7 in p105 extension, 5 in p093 flexion), with 200 deformation gradients each. The largest relative stress difference from the FEBio single-element model is 1.52e-08 (threshold 1e-6). On samples with real stress the relative difference is of the order of 1e-12. The control of each material (stiffness raised by one part in ten thousand) differs by 2.03e-05 or more, which shows that this read-out catches a wrong material constant.

## 1. Method

- Physical quantity measured by the instrument: the six components of the Cauchy stress (MPa) that gpufe computes for one uniformly deformed single element, as a relative difference after dividing by the stress scale.
- Physical quantity of the truth / comparison object: the Cauchy stress (MPa, 12 significant digits) that FEBio computes for the same material settings and the same set of node displacements. The material formulation follows FEBio (the source of truth of V3 in the plan is F).
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: for each material, the largest relative difference is compared with a threshold fixed in advance. The denominator is max(the largest stress of that sample, 1e-6 × the largest stress of that material). The floor is written in the registration and handles the degenerate denominator of undeformed samples (stress 1e-12 MPa).

- Sample size: n = 12 materials × 200 deformation gradients = 2400 samples (two input files).
- Coverage: cortical bone (orthotropic tetrahedra), cancellous bone (neo-Hookean tetrahedra), cartilage endplate (neo-Hookean hexahedra), and the cage materials of the two designs, 6 parameter sets in total (pre-strained Gent hexahedra). The strain measure |C − I| reaches up to 0.94 (the cage soft material of p093 flexion). The fibre material of the full segment is not included.

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - `docs/GPUFE_VERIFICATION_PLAN.md` V3: consistent. The threshold follows the plan; the deformation gradients are now taken from the solved states of gpufe, and the reason is written in the registration.
  - `results/gpufe_verify/v2/v03_materials_dev_p014.json`: consistent. The development result on the tuning file was at worst 2.57e-08. This time 1.52e-08 and 1.02e-08 are of the same order, and both are decided by the few undeformed samples on the floor denominator.
  - `results/gpufe_verify/gate1/gate1_report.json`: consistent. Gate 1 had one deformation state per material, difference < 5e-12. This time the samples with real stress are also of the order of 1e-12.
  - `results/gpufe_verify/v2/GPUFE_V21D_CONCLUSION_AUDIT.md`: consistent. The material stress of the p093 flexion state agrees with FEBio, so the difference of V21D on p093 is not caused by the material formulation. The cause is still unknown.
  - `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04: consistent. The result of this one does not lift R04.

## 4. Logic

1. p105 extension state: the largest relative differences of the 7 materials are 1.52e-08, 4.25e-09, 2.54e-11, 2.64e-12, 1.86e-12, 2.14e-12, 2.47e-12, all ≤ 1e-6. The controls are 2.03e-05 to 2.03e-04, all > 1e-6. The FEBio single-element computations all ended normally (evidence: results/gpufe_verify/v2/v03_materials_v3_p105_ext.json)
2. p093 flexion state: the 5 materials are 1.02e-08, 3.03e-09, 4.31e-12, 4.02e-12, 3.16e-12, all ≤ 1e-6. The controls are 1.00e-04 to 1.81e-04. FEBio ended normally in all cases (evidence: results/gpufe_verify/v2/v03_materials_v3_p093_flex.json)
3. Both meet the registered pass condition → verdict "pass" (evidence: results/gpufe_verify/v2/GPUFE_V3_PREREGISTRATION.md)
4. The worst numbers appear in the bone materials. The cause is the denominator floor: those samples are undeformed elements, the absolute difference is about 1e-12 MPa (rounding error of the prescribed displacement), and dividing by the floor (one millionth of the largest stress) gives 1e-8. It is not a difference of the material formulation (evidence: per_step in results/gpufe_verify/v2/v03_materials_dev_p014.json)
5. Program version: at run time HEAD was 2e188b6 (the registered commit), and `gpufe/` has no difference from the program commit b05337d to 2e188b6. The only uncommitted file is `verify/v17g_hold_restart.py`, which is not used this time (evidence: results/gpufe_verify/v2/logs/v3_git.txt)

Predictions right or wrong: every material of both passes (predicted 90 %) → right.

## 5. Scale

- This effect: the largest relative difference is 1.52e-08 (p105) and 1.02e-08 (p093).
- Known detectable effect in the same data: control rows of 2.03e-05 or more (stiffness difference of one part in ten thousand); the development result of the same read-out on the tuning file, 2.57e-08.
- Ratio: 0.59 (the largest difference this time, 1.52e-08, ÷ the development result on the tuning file, 2.57e-08). It means the result on the reserved states is the same as on the tuning state and lies on the floor of numerical rounding. It is 66 times smaller than the threshold 1e-6, and about 1300 times smaller than the smallest control row.

## 6. What cannot be claimed

- Do not say the fibre material of the full segment is verified: the production friction files have no fibre material (it was verified only in one deformation state in gate 1).
- Do not say it covers the material parameters of all designs: there are only the two designs p105 and p093, plus the development result of the tuning design p014.
- Do not say element integration, assembly or contact is right: each sample is a single element under uniform deformation.
- Do not say the cause of the flexion difference of V21D has been found: this one only ruled out the material formulation.
- Do not say gpufe is "verified" or can be used for ranking or verdicts: R04 stays. Of the 23 items, the four that pass are V22, V3, V4 and V5b.

## Erratum (2026-12-13 18:26, after the independent audit; the verdict does not change)

- "12 materials" must be read as 12 material blocks with 9 different parameter sets: 3 sets of bone and cartilage endplate are the same in the two designs and also the same as in the tuning design p014. The ones not used during development are the 6 cage parameter sets.
- "On samples with real stress the relative difference is of the order of 1e-12" must be said separately: cage materials 2e-12 to 4e-12; among the bone materials, for samples whose stress is above the denominator floor, the worst is 3.35e-10 (p105 cortical bone); the worst above the floor in the p093 state is 8.2e-12. All are far below 1e-6.
- The control changes only the first stiffness parameter (E1, E or G) of each material, and its size is 20 to 200 times the threshold. It is not the "2 times the threshold" that section 2.4 of the verification plan prescribes. The Gent Jm, the bulk modulus, the pre-strain F0 and the other orthotropic constants have no controls of their own. So the control shows only that "a difference of one part in ten thousand in the first stiffness can be seen". The main read-out (the difference from FEBio) itself covers all parameters.
