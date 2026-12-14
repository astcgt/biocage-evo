<!-- translation of results/gpufe_verify/v2/GPUFE_V19_CONCLUSION_AUDIT.md; source sha256 c3a64aebf20ad5dec7aa898b0407612e56e1f8aebcdbe458f43d4f325f04947b -->
# GPUFE_V19 conclusion audit

**Audit time**: 2026-12-14 02:29 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V19_PREREGISTRATION.md
**Verdict**: fail (不通過)

## Conclusion sentence

V19 (writing the gpufe results as a FEBio plot file and giving them to the same verdict programs) has the overall verdict "fail" according to the registration. Of the three parts, A and B all pass, and the "can be read" part of C also passes. But the "two computations with output on and off must be identical" part of C failed in both cases (tied p063: largest difference 1.2e-4 mm; friction p038 extension: largest difference 0.003 mm, iteration count 2165 against 2116).
A (the criterion written in the plan): when FEBio's data goes through the file writer and is read back, all three cases are bit-for-bit identical, the outputs of the verdict programs (four for the tied case, three for the friction cases) are exactly the same, and all three kinds of controls were caught. B: for the stress and strain computed by the output program on the FEBio displacement field, the number of flagged verdict numbers is 0 in all three cases, and the worst one is 0.64 times its bound.
The reason why the on / off check failed can only be stated this far: this check cannot separate "the difference caused by the output" from "the difference that a rerun of the same input already has". It did not prove that the output does not affect the computation, and it did not prove that the output does affect the computation. The number of passed plan items does not change (3).

## 1. Method

- Physical quantity measured by the instrument: A and B are every number in the verdict program output (friction demand, force, moment, displacement, strain, interface stress), and the plot-file arrays themselves. C is whether the verdict programs can compute numbers, the cage displacement of e04 (mm), and the iteration counts of the two computations and the C3, cage and C4 displacements (mm, rad).
- Physical quantity of the truth / comparison target: for A and B, the same number obtained by the same verdict program reading the original FEBio file. The displacement control of C is the slip with the same definition in the computation report. The on / off output comparison is another computation of the same input.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: case by case, number by number, compared with the bounds fixed in advance. The bound of B is max(1 % × FEBio value, 3 × storage precision noise). When the value is near 0, the measured noise takes over, so there is no denominator that can degenerate. A and on / off output are "same or different" and have no denominator.

- Sample size: n = 3 FEBio cases (T tied p063, six directions, 261 states; F1 friction p038 extension, 47 states; F2 friction p093 flexion, 118 states). The 14 registered commands were each run once, all at commit 882ee0e, exit code 0. Number of verdict numbers (non-zero): T has e03 24, e04 116, e05 21, e07 3391; F1 has 35, 9, 328; F2 has 36, 9, 1532. gpufe computations: 4 (T and F1, each once with output on and once with output off).
- Coverage: one full tied run (moment control), two friction windows (extension, flexion), three different designs. The development cases p014 and p062 are not in the registration. e03 runs only on tied cases (it refuses friction cases). Tied cases with rotation control or driven by a joint are not covered.
- Shape of the denominator / null distribution: not applicable (see the non-statistical conclusion above). The stress and strain differences of B block by block are 0.78 to 1.43 times the measured noise (the domains of results/gpufe_verify/v2/v19_recompute_v19b_T.json, v19_recompute_v19b_F1.json, v19_recompute_v19b_F2.json).

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. The criterion that the plan writes for V19 (feeding FEBio data must give the same result as the original) is A, and all three of A pass. The overall verdict "fail" comes from C, which I added in the registration. The registration states that V19 is still recorded as "fail" when all of A pass and C fails, and this is written as stated.
  - results/gpufe_verify/v2/GPUFE_V19_PREREGISTRATION.md: contradicting. The prediction made in advance gave 85 % for C to pass, and both failed. The V4 reachability paragraph of the registration says "the difference of two runs of the same input is of order 1e-12". That holds only in the short development window (continuing 30 increments from t 3), and does not hold for the whole computation. Handling: the verdict is written as "fail" as registered, and the thresholds do not move; a new registration will be made that directly checks "the solver state is bit-for-bit identical before and after the output call".
  - results/gpufe_verify/v2/v19_onoff_dev_p014.json: consistent. The two computations of the short development window differ by 1.8e-12. This does not conflict with the result of the whole computation, because the range is different.
  - results/gpufe_verify/v2/GPUFE_V3_CONCLUSION_AUDIT.md: consistent. V3 verified the material stress on a single element. B is on the whole model, through the output program, and the differences all fall within the single-precision storage noise.
  - results/gpufe_verify/v2/GPUFE_V22_CONCLUSION_AUDIT.md: open. The p063 of V22 is the same input at the level of 940 iterations. This time the displacement differences of reruns of the same input are 2.5e-6 to 4.8e-4 mm (development diagnosis, four runs with output off plus one run with output on). This is far below the 5 % tolerance of V22, so the verdict of V22 is not affected. But "reproducible" (plan V7, proposed threshold 1e-6) must be handled separately.
  - human_study/DECISIONS.md: consistent. Restriction R04 stays. This time no restriction was lifted, and the number of passed items does not change.

## 4. Logic

1. A: file_same is true in all three cases, the output of every program is identical, every program has numbers, the controls that move the stress, the strain and the displacement by one single-precision step are all caught, and every program reacts to at least one control → all three of A pass (evidence: results/gpufe_verify/v2/v19_roundtrip_v19a_T.json)
2. The two friction cases of A are the same as above → pass (evidence: results/gpufe_verify/v2/v19_roundtrip_v19a_F1.json)
3. The third case of A is the same as above → pass (evidence: results/gpufe_verify/v2/v19_roundtrip_v19a_F2.json)
4. B: T has 0 flagged and 0 structural differences; the worst number is 0.64 times its bound (an interface stress percentile of e07, with the bound set by noise); the stress × 1.02 control flags 1854 extra (e04, e07), and × 1.005 flags 0 extra; the strain × 1.02 flags 8 extra (e05), and × 1.005 flags 0 extra → pass (evidence: results/gpufe_verify/v2/v19_recompute_v19b_T.json)
5. B: F1 has 0 flagged, worst 0.16 times, the four controls as expected → pass (evidence: results/gpufe_verify/v2/v19_recompute_v19b_F1.json)
6. B: F2 has 0 flagged, worst 0.12 times, the four controls as expected → pass (evidence: results/gpufe_verify/v2/v19_recompute_v19b_F2.json)
7. C can be read: the gpufe computation folder of T, all four programs compute numbers (38, 174, 21, 4431), and the cage displacement of e04 and the slip of the computation report differ by at most 1.1e-14 mm (six directions) → pass (evidence: results/gpufe_verify/v2/v19_gpufe_v19c_T.json)
8. C can be read: F1, three programs compute numbers (35, 9, 1686), displacement difference 2.3e-13 mm → pass (evidence: results/gpufe_verify/v2/v19_gpufe_v19c_F1.json)
9. C output on / off: T has 340 increments and 940 iterations in both runs, but the iteration counts of the two increments t 1.98 and 1.99 are 3, 8 against 4, 7, and the largest difference is 1.2e-4 mm, above 1e-9 → fail (evidence: results/gpufe_verify/v2/v19_onoff_v19c_T.json)
10. C output on / off: F1 has 240 increments in both runs, iteration counts 2165 against 2116, largest difference 0.003 mm → fail (evidence: results/gpufe_verify/v2/v19_onoff_v19c_F1.json)
11. Registered overall verdict: pass only if A, B and C all pass; C has a fail → V19 is "fail", and the problem is in the path of the real computation (C), not in the file writing (A) or the stress and strain of the output program (B) (evidence: results/gpufe_verify/v2/GPUFE_V19_PREREGISTRATION.md)
12. Diagnosis after the run (a development run, does not change the verdict): T was run twice more with output off. They differ from the registered output-off run by 4.8e-4 mm, and from each other by 2.5e-6 mm. So the differences among computations with output off are not smaller than the difference between on and off → this check cannot separate the two sources (evidence: results/gpufe_verify/v2/v20_window_dev_v19_T_noplot2.json)
13. The first branch point is at t 1.98–1.99: both computations were accepted only by the absolute floor of 0.05 N, but stopped at different iterations (residual 0.022 against 0.042 N); this difference was fixed when the contact stuck at t 2.0 (evidence: results/gpufe_verify/v2/v20_window_v19c_T_noplot.json)

## 5. Scale

- This effect: the largest difference of the verdict numbers in B, in units of the bound of that number: T 0.64, F1 0.16, F2 0.12. The difference of C output on / off: T 1.2e-4 mm, F1 0.003 mm, which is more than a hundred thousand times the threshold 1e-9.
- Known detectable effect in the same data: the control of B injects 2 % (2 times the threshold 1 %), and it is flagged in all three cases; injecting 0.5 % flags no extra number in any of the three cases. For output on / off there is no known detectable effect to compare with: the difference of reruns of the same input with output off (2.5e-6 to 4.8e-4 mm) already exceeds the threshold.
- Ratio: 0.64 (the worst number of B ÷ its bound, case T). It means that the differences caused by the output program are all within the bound, and the one closest to the bound is an interface stress percentile under the noise bound. This ratio describes only B. The overall verdict "fail" is decided by C output on / off; the difference and the threshold of that check are not of the same order of magnitude, so it is not described by a ratio.

## 6. What cannot be claimed

- Do not say V19 passes, and do not count it in the number of passed items: the overall verdict according to the registration is "fail".
- Do not say "the output does not affect the computation": the on / off check cannot separate the sources, and it did not prove this. Wait for the directly checking new registration (the solver state is bit-for-bit identical before and after the output call, plus a control that does not restore the state).
- Do not say "the difference is caused by the scatter of reruns" as a proven cause: the five computations of T fall into two groups (differences within a group 2.5e-6 and 1.2e-4 mm, difference between groups 4.8e-4 mm), and F1 has no rerun with output off.
- Do not say that the gpufe verdict numbers agree with FEBio: C only proves that the files can be read. The numbers side by side in the report (for example the friction demand mu_scaled of T differs by −4.3 % to +1.5 %) are only a record, and that is the question of V20 and V21.
- Do not say gpufe is reproducible: reruns of the same input differ by up to 0.003 mm (friction window), and plan V7 has not been done.
- Do not say the output covers all content of the FEBio plot file, and do not say e03 works for tied cases with rotation control (gpufe has no joint and does not write drive.txt).
- Do not say gpufe is "verified": R04 stays.
