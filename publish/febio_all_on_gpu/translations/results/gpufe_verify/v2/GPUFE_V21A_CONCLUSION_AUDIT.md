<!-- translation of results/gpufe_verify/v2/GPUFE_V21A_CONCLUSION_AUDIT.md; source sha256 43ceeb6e0efc1dadf5cc4453d92682c1ac39f4efd995d80ff035896cefbf22b6 -->
# GPUFE_V21A conclusion audit

**Audit time**: 2026-12-13 15:40 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V21A_PREREGISTRATION.md
**Verdict**: fail (不通過)

## Conclusion sentence

V21a (comparison of the slip between gpufe and FEBio on real friction production input files) fails.
gpufe reached t 4.0 on all three held-out inputs. The slip vector at the end of the window differs from FEBio by 0.013, 0.028 and 0.036 mm (1.7 %, 2.1 % and 4.2 % of the FEBio end slip), all within the tolerance. But the largest difference inside the window is 0.041, 0.092 and 0.036 mm, and two of them exceed the tolerance (0.039 and 0.067 mm).
The difference already exists before the window starts: at the end of the follower-load step (t 3.5), the FEBio slip is about twice the gpufe slip (0.093 against 0.047 mm, 0.032 against 0.017 mm), and the cause is not yet quantified.

## 1. Method

- Physical quantity measured by the instrument: the slip vector s(t) computed by gpufe (mean displacement of all cage nodes minus mean displacement of the C4 endplate nodes, mm), linearly interpolated to the FEBio output times.
- Physical quantity of the truth / comparison target: the same slip vector computed from the displacements of the same set of nodes written by FEBio for the same input file (mm). FEBio is the comparison target, not the truth.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: there are only three held-out inputs, and for each the displacement difference (mm) is compared with the tolerance fixed in advance; the denominators of the percentages are the FEBio end slips 0.785, 1.331 and 0.864 mm, all larger than 0.4 mm, so they are not degenerate.

- Sample size: n = 3 held-out inputs (p038 extension, p038 flexion, p026 extension), with 41, 114 and 39 FEBio output times.
- Coverage: two designs, two load directions, one friction coefficient (0.3). The tuning file p014 is listed separately and does not count as evidence.

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - `docs/GPUFE_VERIFICATION_PLAN.md` V21: consistent. The 5 % threshold follows the plan; this run did only the "compare with FEBio" sub-item, the result is fail, and V21 stays not passed.
  - `results/gpufe_verify/v2/v20_window_dev_p014_full1.json`: consistent. On the tuning file the end difference is 0.54 % and the whole-window difference is 2.9 %; the held-out inputs are worse than it (end 1.7–4.2 %, whole 4.2–6.9 %), which is the direction to expect when the rule was set on the tuning file.
  - `results/gpufe_verify/gate1c/gate1c_report.json`: open. The normal force of the block test is 3 % higher than FEBio, the cause is not quantified; its relation to the difference of this run has not yet been checked.
  - `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04: consistent. The result of this run does not lift R04.
  - `results/gpufe_verify/v2/GPUFE_V22_CONCLUSION_AUDIT.md`: consistent. V22 measures the speed on a tied file, this run measures the slip on a friction file, and neither replaces the other.

## 4. Logic

1. All three held-out inputs reached t 4.0, with no skipped increment → no "not computable" (evidence: stop = finished, t_end = 4.0 in results/gpufe_verify/v2/v20_window_v21a_p038_ext.json, results/gpufe_verify/v2/v20_window_v21a_p038_flex.json, results/gpufe_verify/v2/v20_window_v21a_p026_ext.json)
2. Tolerance L = max(5 % × FEBio end slip, 0.02 mm) = 0.0393, 0.0666, 0.0432 mm; R1-end 0.0133, 0.0283, 0.0361 mm are all ≤ L; R1-whole 0.0409, 0.0916, 0.0361 mm, and the first two are > L → R1 is not met for two inputs → by the registered overall verdict it is "fail" (evidence: compare.cage_vs_c4_mm in results/gpufe_verify/v2/v20_window_v21a_p038_ext.json, results/gpufe_verify/v2/v20_window_v21a_p038_flex.json, results/gpufe_verify/v2/v20_window_v21a_p026_ext.json)
3. R2: the largest difference of the C3 x position is 14.5 %, 9.9 %, 14.0 % (> 5 %), and of the z position 0.5 %, 0.5 %, 0.8 % → even if all R1 were met, it would only be a "grey zone" (evidence: compare.c3 in results/gpufe_verify/v2/v20_window_v21a_p038_ext.json)
4. Slip vector at the end of each step: at t 1 identical (difference ≤ 0.0001 mm); at t 2 and t 3 the difference is 0.004 mm; at t 3.5 the difference is 0.047, 0.047, 0.016 mm, and FEBio is about twice gpufe → the difference arises mainly in the follower-load step (t 3.0–3.5), and the largest difference inside the window occurs at the start of the window (extension) or in the period of the fastest slip (flexion, where the gpufe slip curve is about 0.02 time units later than FEBio) (evidence: results/gpufe_verify/v2/v21a_window_start.json)
5. Gate 1 (file-reader audit with 0 defects) and gate 2 (the low-load control row of gate 1c, the negative controls of gate 1e) both hold → this run is valid (evidence: results/gpufe_verify/v2/v01_reader_audit_dev_holdout.json, results/gpufe_verify/gate1c/gate1c_report.json, results/gpufe_verify/gate1e/gate1e_report.json)
6. Code version: the solver files are the same as commit 64e776b. The dirty flag of the three result files is true, because of `gpufe/verify/v17g_hold_restart.py` (an uncommitted change from another work session) and the untracked `gpufe/verify/v03_materials.py`; during the run of the third input (15:41:36), a development option that is not active by default was added to `gpufe/newton.py`, and that process had finished loading at 15:41:10 (evidence: prov.time in results/gpufe_verify/v2/v20_window_v21a_p026_ext.json)
7. Start record: I stopped the first input less than one minute after it started at 15:14 (preflight reported that the load check failed, because the executable read the command-line arguments while it was being imported); the fix changed only the argument handling of the executable (commit da44cb2), read no result, and after the restart at 15:16 each input was run only once (evidence: results/gpufe_verify/v2/GPUFE_V21A_PREREGISTRATION.md)

Right or wrong of the predictions made in advance: all three finish (predicted 60 %) → right. R1 met for each (predicted 75 %) → only one of the three. x of R2 exceeds 5 % (predicted 70 %) → all three exceed. Predicted overall verdict "grey zone" → actual "fail", worse than predicted.

## 5. Scale

- This effect: R1-whole 0.041, 0.092, 0.036 mm (5.2 %, 6.9 %, 4.2 % of the end slip); R1-end 0.013, 0.028, 0.036 mm.
- Known detectable effect in the same data: 0.01 mm (pre-registration V7: the difference between the two rounding-width procedures on the tuning file).
- Ratio: 1.38 (the largest one, p038 flexion: whole-window difference 0.0916 mm ÷ tolerance 0.0666 mm; the other two are 1.04 and 0.84). p038 flexion exceeds the tolerance by 0.025 mm, which is 2.5 times the known detectable effect of 0.01 mm, so the excess is real. p038 extension exceeds it by only 0.0016 mm, smaller than 0.01 mm, which is "on the threshold", and this one alone cannot tell pass from fail; the overall verdict "fail" is decided by the flexion one.

## 6. What cannot be claimed

- Do not say gpufe is "verified" or can be used for ranking or verdicts: R04 stays, and V21 has not passed.
- Do not say "the end difference is within 5 %, so V21a passes": the rule fixed in advance requires both the end and the whole window to be within the tolerance.
- Do not say the cause of the difference is known: we know only that it arises in the follower-load step. The increment size (gpufe 0.05, FEBio 0.003–0.03), the velocity that the FEBio rigid body accumulates in the static step, and the 0.004 mm difference at insertion are still only candidates.
- Do not say gpufe is more or less accurate than FEBio: the FEBio slip itself also changes with the number of increments (plan V17).
- Do not report a speed ratio: the time of FEBio is only the window, and the time of gpufe is the whole process.
- These three held-out inputs are used up; if the code is changed and compared again later, other held-out inputs must be chosen.

## Addendum (2026-12-13 16:35, verdict unchanged)

- The "comparability" of the registration missed one item: the **window** of the three FEBio references has the static friction memory on, but the **parent run** that the window continues from (t 0–3.5) does not. The restart file of the parent run has the same sha256 as the restart files of `pilot_mu03/p038_gpu1` and `pilot_mu03/p026_gpu0`, and the log file of that batch does not have the line for the static friction memory. gpufe uses the rule with memory throughout. So the gap at t 3.5 may contain, besides the different time points, the difference between the two stick rules; the two were not measured separately.
- The increment records of the FEBio parent runs of these three do exist (`case.log` in the two folders above: 109 and 68 increments), and they were not found at that time. They can be used later to quantify the cause.
- The later quantification (`GPUFE_V21C_CONCLUSION_AUDIT.md`, tuning design p014, friction coefficient 0.35) was void according to its registration; the descriptive numbers are 0.0228 mm for the difference at default increments and 0.0036 mm for the difference when stepping on the FEBio time points. It does not change the verdict of this file.

## Addendum 2 (2026-12-13 18:26, after an independent audit; verdict unchanged)

- The "FEBio slip is about twice the gpufe slip (0.093 against 0.047 mm, 0.032 against 0.017 mm)" in the conclusion sentence is the x component. The registered read-out is the vector: at t 3.5 it is 0.098 against 0.053 mm (1.8 times) and 0.039 against 0.025 mm (1.6 times).
- The audit time 15:40 at the top of this file is the moment the template was created; the content was filled in after the third result (15:47) and `v21a_window_start.json` (15:48).
- The code version cannot be verified from the log files: this time no `git status` was kept before and after the run; the statement in step 6 of the logic is the only basis. The later registered runs (V21C, V21D, stage 1A, V3) all kept it.
