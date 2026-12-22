<!-- translation of results/gpufe_verify/v2/GPUFE_V2A_CONCLUSION_AUDIT.md; source sha256 1f41836c38d54d97030fb16f026ef0000940a9dea9bd1dcacafa24a5def366ce -->
# GPUFE_V2A conclusion audit

**Audit time**: 2026-12-23 05:15 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V2A_PREREGISTRATION.md
**Verdict**: passed (通過)

## Conclusion sentence

The verdict of GPUFE_V2A (the same deformed state, element stress computed by each side) is "passed (通過)": for two designs that were not used in the development of V2a, p066 and p146 (p066 was used in the development of the V1d stage-switch check, and both were read by the V1 reader checks; those checks do not touch stress), the FEBio states at t 1.0, 1.5 and 1.995 were taken, and the node positions that FEBio printed were put into gpufe; of the 51 judged "element block × state" entries, the largest relative difference between the element stress of gpufe and of FEBio is 1.41e-5 (p066) and 1.25e-5 (p146), against the threshold 1e-4. The control of each material (one stiffness number changed by 0.1 %) reads 3.5e-4 to 1.0e-3 in its own block at the last state (the registered control gate), so the instrument can tell such a difference.
This verdict covers only the element stress (material law plus kinematics). The assembly of the nodal internal forces was not compared independently; the resultant on the driven rigid bodies is only listed and does not enter the verdict. 3 cage blocks of p146 at t 1.5 were not judged because the noise floor is above the rule.

## 1. Method

- Physical quantity measured by the instrument: rel = the largest |Cauchy stress component of gpufe − Cauchy stress component of FEBio| in one element block ÷ the largest absolute FEBio stress component of that block; stress ÷ stress, dimensionless. Both sides are the mean over the integration points of an element.
- Physical quantity of the truth / comparison object: the element stress that the FEBio log file prints (12 significant digits), for the same set of node positions and the same time; if the two sides have the same material law and the same kinematics, the theoretical value of rel is 0. Threshold 1e-4.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: deterministic computations against a threshold fixed in advance, with no sampling distribution; the denominator is the FEBio stress scale of each block, and the rule already keeps blocks with a scale of 0 or a noise floor above 3e-5 out of the verdict and lists them.

- Sample size: n = 2 designs × 3 states × 9 element blocks = 54 rows; 51 rows judged (all 27 rows of p066, 24 rows of p146). Controls: 2 designs × 7 materials (3, 4, 5, 29, 30, 31, 32), with only one parameter changed per material: E1 of the cortical bone, E of the trabecular bone and of material 5, G of the four cage mixtures. Noise floor: 3 seeds per row.
- Coverage: materials: cortical bone, trabecular bone, material 5 (the block of the disc or the facet joints), the four mixture ratios of the cage (0.25, 0.5, 0.75, 1.0). Time: only up to t 2 (end of the insertion stage), without the release stage and the load windows. The three states are not three independent load states: the stress scale of the C3 cortical bone is 4.09 MPa in all three states (p066); the stress of the cage blocks at t 1.0 and 1.5 is only 1.4e-4 to 0.15 MPa, and only the last state is loaded (0.98 to 3.05 MPa). So for the cage material there is only one "really loaded" state per design.
- The 3 rows not judged (allowed by the rule; not required blocks): cage_mix_0.25, 0.5, 0.75 of p146 at t 1.5, rel 5.8e-5, 4.9e-5, 3.9e-5, noise floor 4.3e-5, 3.2e-5, 3.2e-5, stress scale 1.4e-4 to 2.2e-3 MPa. The readings are 1.2 to 1.5 times the noise floor, and also below the threshold.
- Shape of the distribution of the denominator / null: not applicable (results/gpufe_verify/v2/v02a_reg_readout.json lists the stress scale and the noise floor row by row).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - results/gpufe_verify/v2/v02a_dev_p014_all.json: consistent. The development design (p014, static steps, three kinds of cage block) has rel 2.8e-7 to 1.7e-5 and controls 3.4e-4 to 1.0e-3; this one (dynamic steps, four kinds of cage block) has rel 3.0e-8 to 1.4e-5 in the judged rows and controls 3.5e-4 to 1.0e-3. The same order of magnitude.
  - results/gpufe_verify/v2/GPUFE_V3_CONCLUSION_AUDIT.md: consistent. V3 checked the same material laws on a single element against the analytical solution (difference 1.5e-8); this one is the whole model against FEBio, the difference is three orders of magnitude larger, but still below the threshold. The source of the difference was not investigated.
  - docs/GPUFE_VERIFICATION_PLAN.md: pending. The plan row says "compare element stress and internal force", and this one judges only the element stress; by the mapping fixed in the registration the status is recorded as PASSED with a proviso, and the internal-force part was not done.

## 4. Logic

1. Registration commit 4295325 (template time 04:00, commit 04:01:16), and the runs came only after it (FEBio from 04:21, read-out at 05:12); the three registered names `v02a_reg_p066`, `v02a_reg_p146`, `v02a_reg_read` all have exit code 0; before and after each run only `gpufe/verify/v17g_hold_restart.py` of another work line differs from HEAD inside `gpufe/`, which is why `dirty_gpufe` is true in the reports (evidence: results/gpufe_verify/v2/logs/v02a_reg_p066.before.txt)
2. The copy of the input file, with the added output requests removed, is byte-identical to the source file, true for both designs → FEBio computed the original model (evidence: results/gpufe_verify/v2/runs/v02a_reg_p066/v2a_deck.json)
3. The read-out program does not check "reaches t 2 within 45 minutes", so I checked by hand: p066 04:21:08 to 04:45:52 (1484 s), p146 04:47:32 to 05:10:35 (1383 s), both less than 2700 s; the last records are at t 2.1345 and 2.2374, both past t 2 → this condition for "cannot be computed" does not hold (evidence: results/gpufe_verify/v2/runs/v02a_reg_p146/stopped_at)
4. The read-out program does not check for non-finite numbers, so I checked by hand: rel and the noise floor of all 54 rows are finite numbers (evidence: results/gpufe_verify/v2/v02a_reg_readout.json)
5. All required blocks are judged (cortical and trabecular bone in three states; all 9 blocks in the last state); the controls of the 7 materials all read > 1e-4 in their own block at the last state (smallest 3.53e-4, C4 cortical bone of p146; over all three states it is 2.78e-4 to 1.00e-3) → it is not "cannot be computed" (evidence: results/gpufe_verify/v2/v02a_reg_readout.json)
6. rel of all 51 judged rows is ≤ 1e-4 (largest 1.41e-5, cage_mix_0.25 of p066 at t 1.0) → by the registered rule this is "passed"; the read-out program also prints VERDICT pass (evidence: results/gpufe_verify/v2/v02a_reg_readout.json)
7. The few largest rel values all fall in cage blocks with very small stress at t 1.0 and 1.5, at 1.2 to 1.6 times the noise floor, so it cannot be told whether they are real differences. The blocks of bone and of material 5 have rel 4.3e-7 to 6.0e-6, which is 1.8 to 11 times the noise floor; the loaded cage blocks of the last state have rel 3.0e-8 to 6.8e-7, which is 1.8 to 13 times the noise floor. This means there is a small repeatable difference between the two sides (at most 6e-6), and its cause was not investigated (evidence: results/gpufe_verify/v2/v02a_reg_p066.json)
8. Only listed, not in the verdict: the relative difference of the resultant force and the resultant moment on the driven rigid bodies is 4.5e-8 to 5.9e-7 and 1.4e-7 to 4.9e-7 (evidence: results/gpufe_verify/v2/v02a_reg_p146.json)
9. Predictions right or wrong: 1 is right (24.7 and 23.1 minutes). 2 is right. 3 is half right: bone ≤ 6.0e-6, judged cage blocks ≤ 1.4e-5, verdict passed; but the not-judged cage_mix_0.25 of p146 reads 5.8e-5 at t 1.5, above the 5e-5 that I wrote. 4 did not happen: the new mixture ratios and the dynamic steps did not make the judged cage blocks read a large rel. 5 is right (≤ 6e-7) (evidence: results/gpufe_verify/v2/GPUFE_V2A_PREREGISTRATION.md)
10. Deviations and usage, recorded as they are: what I ran is the copy with the added output requests, and the copy itself has no h24 record (the source case is valid today); the placeholder `hold_v02a_reg` in the shared scheduler was admitted only at 04:31:33 while FEBio started at 04:21:08, so for about 10 minutes the ledger was short by 4 threads. Usage: FEBio run time 0.80 hours registered plus 0.19 hours development, 0.99 hours in total (bound 2 hours; about 4.3 when converted to core-hours); the two registered GPU comparisons took about 101 seconds in total (bound 0.5 hours; the development comparisons were not timed one by one) (evidence: results/gpufe_verify/v2/logs/v02a_reg_p146.before.txt)
11. Deviation in the wording of the proviso (words added only after the results, recorded as they are): the third clause of the proviso fixed in the registration is "the rigid resultant has only a development number of one static design". The registered runs also printed the rigid-body resultant of these two dynamic designs (step 8; only listed, and it contains an inertia term that was not checked). Each record writes the registered clause as it is, and then marks this set of numbers separately as "also listed by the registered runs"; it does not change the verdict, and it is not the registered proviso (evidence: results/gpufe_verify/v2/GPUFE_V2A_PREREGISTRATION.md)

## 5. Scale

- This effect: largest relative difference of the judged rows 1.41e-5 (p066), 1.25e-5 (p146); in the loaded state (the last one) at most 3.7e-6 and 6.0e-6.
- Known detectable effect in the same batch of data: the controls (one stiffness number of one material multiplied by 1.001) read 3.53e-4 to 1.00e-3 in their own block at the last state.
- Ratio: 3.5 (smallest control reading 3.53e-4 ÷ threshold 1e-4). This means: a change of 0.1 % in the one tested parameter of each material (E1, E or G) reads at least 3.5 times the threshold at the last state and would be judged not passed; no control was made for the other parameters (E2, E3 and the shear moduli of the cortical bone, the Poisson ratios). This ratio is "control ÷ threshold" (following the precedent of the V7 audit); "this effect ÷ smallest control" is 0.04. the largest reading of this run is 0.14 times the threshold and 0.04 times the smallest control, and it sits close to the noise floor (1.2 to 1.6 times).

## 6. What cannot be claimed

- Do not say "the internal forces are the same": only the element stress was compared; the assembly of the nodal internal forces and the rigid-body resultant are not in the verdict. The status of plan item V2a is PASSED with a proviso, not a row that is done in full.
- Do not extend this to contact force, friction, convergence or time integration: this one does not touch them at all. Plan item V2 as a whole is still partly not passed (the node algorithm of V2b did not pass against FEBio).
- Do not extend this to states after t 2 (release stage and load windows), nor to material parameter ranges outside these two designs (the development design p014 is only a development observation, without a verdict).
- Do not say these two designs are designs that gpufe "has never seen": they were only not used in the development of V2a; p066 was used in the development of V1d, and both were read by the V1 reader checks.
- Do not say "the cage material was checked in all three states": the cage blocks are really loaded only in the last state; the three cage blocks of p146 at t 1.5 were not judged.
- Do not say that the stress of gpufe and of FEBio is "exactly the same": the bone blocks have a small difference above the noise floor (at most 6e-6), and its cause was not investigated.
- Do not say gpufe is verified or can be used for ranking and verdicts; restriction R04 and the capability labels do not change, and neither the defaults nor the thresholds were changed.
