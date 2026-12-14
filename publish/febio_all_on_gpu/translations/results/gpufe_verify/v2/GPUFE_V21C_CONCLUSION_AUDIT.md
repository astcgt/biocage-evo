<!-- translation of results/gpufe_verify/v2/GPUFE_V21C_CONCLUSION_AUDIT.md; source sha256 205199cd013e18dd48b6ee98d0c874411528cf3f32990a2d52e18284917d0c27 -->
# GPUFE_V21C conclusion audit

**Audit time**: 2026-12-13 16:33 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V21C_PREREGISTRATION.md
**Verdict**: cannot be judged (無法判定)

## Conclusion sentence

V21C is void according to gate 4 of the registration, and the verdict word is "cannot be judged": arm B had one increment that did not converge and was cut into two halves (the FEBio step 3.14711 → 3.16028, where gpufe stepped on one more point, 3.153695), so arm B did not step exactly on the FEBio time points (46 of the 47 intervals are the same).
Void does not mean no numbers. The numbers are listed as they are: with default increments (arm A) the slip vector at t 3.5 differs from FEBio by 0.0228 mm; stepping on the FEBio time points (arm B, with one extra point) it differs by 0.0036 mm, which is 16 % of arm A and 0.36 times the tolerance of 0.010 mm. Both the direction and the size point to "different time points", but according to the registration it must not be written as "explained".

## 1. Method

- Physical quantity measured by the instrument: the slip vector s(t) computed by gpufe (mean displacement of all cage nodes minus mean displacement of the C4 endplate nodes, mm), at the end of the follower-load step (t 3.5).
- Physical quantity of the truth / comparison target: the same slip vector computed from the displacements of the same set of nodes written by FEBio for the same input file (mm). FEBio is the comparison target, not the truth.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: one input file, each arm computed once, and two displacement differences (mm) are compared with the tolerance 0.010 mm fixed in advance; the denominators of the ratios are the tolerance and the difference of arm A, 0.0228 mm, and neither is degenerate (the difference of arm A is larger than the tolerance, so gate 3 holds).

- Sample size: n = 1 input file (`physio_fric3/p014/case.feb`, friction coefficient 0.35), two arms; FEBio has 47 converged time points in this step.
- Coverage: one design (tuning design p014), one friction coefficient, and only the follower-load step. It is not a held-out input.

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - `results/gpufe_verify/v2/GPUFE_V21A_CONCLUSION_AUDIT.md`: consistent. The fail verdict of V21a does not change; this run produced no conclusion that could rewrite it.
  - `results/gpufe_verify/v2/v21a_window_start.json`: consistent. It shows that the gap appears in t 3.0–3.5; the two numbers of this run point in the same direction as "the gap comes from the time points of this step".
  - `results/gpufe_verify/v2/v20_window_dev_p014_inc2.json`: consistent. The suspect listed as open at registration (at increment 0.025 C3 bounces higher than FEBio) did not hinder arm B: the bounce height of arm B is x 0.287, z 0.889, and FEBio's is 0.269, 0.877.
  - `human_study/PI_PENDING_DECISIONS.md` pending item 14 (2026-11-22): consistent. There is precedent that the FEBio slip read-out is sensitive to the time step; this run added no FEBio measurement.
  - `docs/GPUFE_VERIFICATION_PLAN.md` V21: consistent. The cause still counts as "not quantified", and V21 stays not passed.
  - `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04: consistent. The result of this run does not lift R04.

## 4. Logic

1. Both arms reached t 3.5 (gate 2 holds); arm A had 10 increments and no halving; arm B had 48 increments and 1 halving (evidence: stop = finished and counts in results/gpufe_verify/v2/v20_window_v21c_A.json, results/gpufe_verify/v2/v20_window_v21c_B.json)
2. Arm A has D_A = 0.0228 mm > 0.010 mm → gate 3 holds: on this input file there is a gap to explain (evidence: arms.A.diff_end_mm in results/gpufe_verify/v2/v21c_matched_points.json)
3. Arm B did not converge in the FEBio step 3.14711 → 3.16028, and converged after being cut into two halves → the time points of arm B are one more than FEBio's → gate 4 of the registration, "void if there is a halving", holds → the verdict is void, and "explained" is not used (evidence: arms.B.cuts_in_step = 1, time_points_equal_febio = false and verdict in results/gpufe_verify/v2/v21c_matched_points.json)
4. Descriptive numbers (not a verdict): D_B = 0.0036 mm; the largest difference inside the step 0.0085 mm (t 3.147); C3 bounce height, arm A x 0.239, z 0.858, arm B x 0.287, z 0.889, FEBio x 0.269, z 0.877 mm (evidence: results/gpufe_verify/v2/v21c_matched_points.json)
5. Code version: the commits recorded in the two result files are e30eb06 and a981a29 (the commits of the registration file and the addendum); the `gpufe/` folder has no difference from b6cc2c6 to a981a29 (`git diff --name-only b6cc2c6 a981a29 -- gpufe` is empty), so the solver is the b6cc2c6 written in the registration. The dirty flag is true because of the two files that the registration already listed as not used in this run; the `git status` before and after the run are the same (evidence: results/gpufe_verify/v2/logs/v21c_git_before.txt, results/gpufe_verify/v2/logs/v21c_git_after.txt)
6. Gate 1: gate 1, 1b, 1c, 1d, 1e and the p062 regression (961 iterations) all passed at b6cc2c6 (evidence: results/gpufe_verify/gate1c/gate1c_report.json, results/gpufe_verify/gate1e/gate1e_report.json, results/gpufe_verify/v2/v22_speed_regress2_p062_tied.json)
7. One sentence in the addendum of the registration (16:23, before the read-outs) was wrong, and it is corrected here: it said "the three FEBio references of V21a (`pilot_mu03rN`) have the static friction memory on". In fact only the **window** has it on; the restart file of the parent run that the window continues from is bit-for-bit identical (same sha256) to the restart files of `pilot_mu03/p014_gpu1`, `p038_gpu1` and `p026_gpu0`, and the log file of that batch of parent runs does not have the line for the static friction memory. So the FEBio parent runs of V21a and of this run both use the stock stick rule, and gpufe uses the rule with memory in both; this difference was also missed in the V21a registration (evidence: results/gpufe_verify/v2/GPUFE_V21C_PREREGISTRATION.md)

Right or wrong of the predictions made in advance: arm A has D_A > 0.010 mm (predicted 85 %) → right. Arm B has no halving (predicted 70 %) → wrong, there was one halving, at the position near t 3.16 that the prediction mentioned. Arm B has D_B ≤ 0.010 mm (predicted 50 %) → yes in the numbers, but not counted because the run is void.

## 5. Scale

- This effect: D_B = 0.0036 mm (arm B, t 3.5); D_A = 0.0228 mm (arm A).
- Known detectable effect in the same data: 0.010 mm (the registered tolerance, above the 0.004 mm that the two sides differ by at the end of the static steps).
- Ratio: 0.36 (D_B ÷ tolerance 0.010 mm). Another ratio, D_B ÷ D_A = 0.16. D_B is the same size as the floor left by the static steps (0.004 mm), which means that on this input, after stepping on the same time points, the remaining difference can no longer be traced to a source.

## 6. What cannot be claimed

- Do not say "the gap of V21a is explained": this run is void according to the registration. We can only say "a descriptive result on one tuning design points to the time points".
- Do not say that V21a or any sub-item of V21 passes; R04 stays, and gpufe must not be used for ranking or verdicts.
- Do not say "the FEBio slip also changes with the increment" was measured in this run: this run did not run FEBio with a second increment.
- Do not extrapolate the numbers of this one (tuning design, friction coefficient 0.35) to held-out inputs or to the inside of the window.
- Do not say that the two stick rules (FEBio stock, gpufe with memory) have no difference in this step: we saw only that the combined difference is 0.0036 mm, and the two were not measured separately.
- Do not say which side is more accurate: on this step neither side has converged with respect to the time increment (with gpufe increment 0.0025 the C3 bounce height is 2.4 times that at increment 0.05).
- Arm B must not be rerun to "make up for" this gate: each arm is run only once. To answer formally, write a separate registration and write in advance how to compute when a halving occurs.

## Erratum (2026-12-13 18:26, after an independent audit; verdict unchanged)

- The last point of "What cannot be claimed" and the "C3 bounce height is 2.4 times" written in the registration: the 2.4 times is the x peak of C3 (0.248 → 0.598 mm). In the vertical direction (z peak) it is 0.862 → 1.119 mm, 1.3 times. The run with increment 0.0025 stopped at t 3.16, so its peak is only a lower bound.
- The registration says "the reports of both computations must record b6cc2c6", which literally does not hold (the reports record e30eb06 and a981a29, because the commits of the registration and the addendum moved HEAD); the substantive condition (the `gpufe/` folder has no difference from b6cc2c6) holds, see step 5 of the logic.
- The gate runs of gate 1 and the p062 regression were run on "the working directory that was later committed as b6cc2c6" (16:15–16:19, committed at 16:19), and the reports themselves do not record a commit.
