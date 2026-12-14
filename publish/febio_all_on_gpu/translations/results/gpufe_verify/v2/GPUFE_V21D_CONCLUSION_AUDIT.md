<!-- translation of results/gpufe_verify/v2/GPUFE_V21D_CONCLUSION_AUDIT.md; source sha256 d7a45fabdb8dfcc3a633a0021aad87e5a593301944cbca8e92626f685d19dfdb -->
# GPUFE_V21D conclusion audit

**Audit time**: 2026-12-13 17:41 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V21D_PREREGISTRATION.md
**Verdict**: fail (不通過)

## Conclusion sentence

V21D (the second attempt of V21a: gpufe steps on the FEBio time points in the dynamic steps, three new held-out windows) fails.
All three reached t 4.0. p105 extension is met: the end difference is 0.005 mm (0.6 % of the FEBio end slip), the largest difference inside the window is 0.008 mm, and the tolerance is 0.041 mm. p093 flexion is not met: the end difference is 0.128 mm (10.5 %), and the tolerance is 0.061 mm. p110 flexion is on the threshold: the end difference is 0.0235 mm, the tolerance is 0.0204 mm, and it exceeds it by only 0.003 mm.
The difference of p093 does not accumulate slowly: up to t 3.95 the largest difference is 0.053 mm (within the tolerance); at t 3.976 (moment about 2700 N·mm, already above the target moment of 1500 N·mm) gpufe computes a sudden rebound (within one increment the cage slip goes back by 0.034 mm, and the contact normal force falls from 207 to 172 N), and FEBio does not have this rebound.

## 1. Method

- Physical quantity measured by the instrument: the slip vector s(t) computed by gpufe (mean displacement of all cage nodes minus mean displacement of the C4 endplate nodes, mm), linearly interpolated to the FEBio output times.
- Physical quantity of the truth / comparison target: the same slip vector computed from the displacements of the same set of nodes written by FEBio for the same input file (mm). FEBio is the comparison target, not the truth.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: there are only three held-out inputs, and for each the displacement difference (mm) is compared with the tolerance fixed in advance; the denominators of the percentages are the FEBio end slips 1.223, 0.829 and 0.408 mm, all larger than 0.4 mm, so they are not degenerate (the 0.408 mm of p110 is just on the line, so it is also reported in mm).

- Sample size: n = 3 held-out inputs (p093 flexion, p105 extension, p110 flexion), with 112, 26 and 377 FEBio output times.
- Coverage: three designs, two load directions, one friction coefficient (0.3). Together with the three of V21a, six windows and five designs.

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - `results/gpufe_verify/v2/GPUFE_V21A_CONCLUSION_AUDIT.md`: consistent. V21a failed the first time; this run has a different condition (stepping on the FEBio time points), and the result is still fail. The ones that failed both times are flexion windows; of the extension windows, two of three are met and one is on the threshold.
  - `results/gpufe_verify/v2/GPUFE_V21C_CONCLUSION_AUDIT.md`: consistent. V21C is void; this run used the halving rule written in advance after it, the extra intermediate points are 6, 3, 0, and no FEBio time point was missed.
  - `results/gpufe_verify/v2/v20_window_dev_p014_mp.json`: consistent. The development result of the tuning file (extension) is very good (0.0028 / 0.0135 mm); in this run the extension one is also good, and flexion is not. Tuning was done only on an extension window, and this is the direction to expect.
  - `docs/GPUFE_VERIFICATION_PLAN.md` V21 and section 5: consistent. V21 stays not passed. V20 / V21 of the plan write about comparing the "verdict metric" (the read-out at the moment of the target moment), and the read-out registered this time is the whole window up to t 4.0, which is stricter than the plan; the exploratory read-out is in step 6 of the logic and does not change the verdict.
  - `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04: consistent. The result of this run does not lift R04.
  - `results/gpufe_verify/gate1c/gate1c_report.json`: open. The normal force of the block test is 3 % higher than FEBio, the cause is not quantified; its relation to the difference of the flexion windows was not checked.

## 4. Logic

1. All three reached t 4.0 (1008, 379, 2046 s, all within the time limit of 3000 s); all of the FEBio time points 189, 69, 415 were stepped on, and because of halving there were 6, 3, 0 extra intermediate points → no "not computable" (evidence: complete, missed_febio_points, extra_points in results/gpufe_verify/v2/v21d_readout.json)
2. Tolerance L = max(5 % × FEBio end slip, 0.02 mm) = 0.0611, 0.0414, 0.0204 mm; R1-end 0.1283, 0.0050, 0.0235 mm; R1-whole 0.1283, 0.0079, 0.0235 mm → p093 and p110 are not met → by the registered overall verdict it is "fail" (evidence: r1_end_mm, r1_max_mm, L_mm, verdict in results/gpufe_verify/v2/v21d_readout.json)
3. R2: the largest difference of the C3 x position is 8.7 %, 3.9 %, 7.6 %, and of the z position 18.2 %, 0.2 %, 1.5 % → only p105 is within 5 % (evidence: r2_x, r2_z in results/gpufe_verify/v2/v21d_readout.json)
4. Where the difference of p093 arises: at the start of the window the difference is 0.012 mm; up to t 3.95 the largest is 0.053 mm (t 3.711); the largest difference is at t 4.0. In the increment at t 3.976 gpufe used 43 iterations, and the slip went back by 0.034 mm in one step; the largest single-step backward move of FEBio in the whole window is only 0.0004 mm. The vertical reaction force of C3 left −100 N on both sides (FEBio up to −71.7 N, gpufe up to −83.0 N), which means that both sides have dynamic events in this part, but they go different ways (evidence: results/gpufe_verify/v2/v21d_history_explore.json)
5. The difference of p110 accumulates slowly: 0.008 mm at the start of the window, 0.023 mm at t 3.90, 0.0235 mm at the end; it exceeds the tolerance by 0.003 mm, smaller than the known detectable 0.01 mm → this is "on the threshold", and this one alone cannot tell pass from fail (evidence: results/gpufe_verify/v2/v21d_history_explore.json)
6. Exploratory read-out (computed after the results were out, not a verdict): the formal verdict program reads the state "at the moment the reaction moment reaches the target moment of 1500 N·mm". The difference of the slip vector of the two sides at that moment: p093 0.0217 mm (2.4 % of the FEBio 0.886 mm), p110 0.0099 mm (FEBio 0.158 mm, smaller than 0.4 mm, so no percentage); the moment of the two extension windows never reaches 1500 N·mm (p105 maximum 592 N·mm), and the verdict program uses the window end (evidence: results/gpufe_verify/v2/v21_target_moment_explore.json)
7. Gate 1 (file-reader audit with 0 defects) and gate 2 (the low-load control row of gate 1c, the negative controls of gate 1e, the p062 regression with 961 iterations) all hold → this run is valid (evidence: results/gpufe_verify/v2/v01_reader_audit_dev_holdout2.json, results/gpufe_verify/gate1c/gate1c_report.json, results/gpufe_verify/gate1e/gate1e_report.json, results/gpufe_verify/v2/v22_speed_regress2_p062_tied.json)
8. Code version: the commit recorded in the three result files is 777d853 (the commit of the registration); the `gpufe/` folder has no difference from a27e693 to 777d853; after the run there is one more untracked read-out program `gpufe/verify/v21_holdout_readout.py` (written during the run, not loaded by the solver). The reason for the dirty flag being true is the same as listed in the registration (evidence: results/gpufe_verify/v2/logs/v21d_git_before.txt, results/gpufe_verify/v2/logs/v21d_git_after.txt)
9. The file-reader audit did not print the column "FEBio static friction memory on" for the p093 window (the other two have it); the FEBio log file of the p093 window has the two lines of the static friction memory, so it is on. This is only a display gap of the audit program, and does not affect gate 1 (evidence: results/gpufe_verify/v2/v01_reader_audit_dev_holdout2.json)

Right or wrong of the predictions made in advance: all three finish (predicted 65 %) → right. R1 met for each (predicted 75 %) → only one of the three. At least one x of R2 exceeds 5 % (predicted 60 %) → right, two. Predicted overall verdict "grey zone" → actual "fail", worse than predicted. Together with V21a, I overestimated the degree of agreement of the flexion windows both times.

## 5. Scale

- This effect: R1-whole 0.128, 0.008, 0.0235 mm (10.5 %, 1.0 %, 5.8 % of the FEBio end slip).
- Known detectable effect in the same data: 0.01 mm (registration V7); the R1-whole of V21a with default increments is 0.036–0.092 mm.
- Ratio: 2.10 (the largest one, p093 flexion: 0.1283 mm ÷ tolerance 0.0611 mm; the other two are 0.19 and 1.15). p093 exceeds the tolerance by 0.067 mm, which is 6.7 times the known detectable effect, so the excess is real. p110 exceeds it by only 0.003 mm, on the threshold. The overall verdict "fail" is decided by p093.

## 6. What cannot be claimed

- Do not say gpufe is "verified" or can be used for ranking or verdicts: R04 stays, and V21 has not passed.
- Do not say "stepping on the FEBio time points gives agreement": this is so for the extension window, and not for the flexion windows.
- Do not say "at the moment of the target moment the difference is only 2.4 %, so it actually passed": that is a read-out chosen after the results were out, and it can only be the design basis of the next registration.
- Do not say that the rebound of p093 at t 3.976 is an error of gpufe or an error of FEBio: we know only that both sides have dynamic events in that part and go different ways, and the cause is not quantified.
- Do not say gpufe also agrees with FEBio with its own increments: V21a already measured a disagreement.
- Do not say the result has converged with respect to the time increment, and do not say which side is more accurate.
- Do not report a speed ratio: the time of FEBio is only the window, and the time of gpufe is the whole process.
- These three held-out inputs are used up; if the code is changed and compared again later, other held-out inputs must be chosen.

## Erratum (2026-12-13 18:26, after the independent audit `human_study/qa/audits/QA_AUDIT_2026-12-13_gpufe.md`; verdict unchanged)

- Extra intermediate points: p093 has 8, not 6. The read-out program originally counted only the rows after the first FEBio time point, and missed the two points produced by a halving at the start of the follower-load step (t 3.0125, 3.025). The program was changed to count from the start of the step, and `v21d_readout.json` was regenerated; the three are 8 (p093), 3 (p105), 0 (p110). All FEBio time points are still stepped on.
- "The ones that failed both times are flexion windows" is not accurate: by the registered rule (met only if ≤ L), the p038 extension of V21A is also not met (it exceeds by 0.0016 mm). "On the threshold" is a description added afterwards, and there is no threshold band in the registration; by the rule, p110 and p038 extension are both "not met".
- Step 4 of the logic mentions that the FEBio reaction force left −100 N. Source and range added: the force-residual read-out of the verdict program (rb_fres_max in `results/method/fric/pilot_mu03rN__*.e04.json`) is 34.1 N for p093 flexion; the other five of the six compared windows are 0.35–4.78 N. Windows in the same batch that were not compared also have large ones: p117 flexion 39.7, p086 flexion 29.5, p079 extension 20.1, p125 flexion 11.2 N. So p093 is not the only window with this situation; when choosing held-out windows later, look at this read-out first.
