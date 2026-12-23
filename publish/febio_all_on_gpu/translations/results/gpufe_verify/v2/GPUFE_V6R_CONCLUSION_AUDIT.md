<!-- translation of results/gpufe_verify/v2/GPUFE_V6R_CONCLUSION_AUDIT.md; source sha256 b660cf2ccf6c6732f7888b71b25c46b962bbb8f8b56797dccc23390902de9b3c -->
# GPUFE_V6R conclusion audit

**Audit time**: 2026-12-23 14:17 (+0800)
**Revision**: corrected the same day at 14:4x after an outside review (the verdict did not change): "the tolerance is not the source" holds only on the fine list of increments (conclusion sentence, steps 3 and 5 of section 4, section 6); step 8 added (the residual at which the first increment is accepted).
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V6R_PREREGISTRATION.md
**Verdict**: not passed (不通過)

## Conclusion sentence

On three designs that gpufe had not computed before (p065, p067, p076), the release step of rule E is **not passed**: the repeat difference is 0 and the tolerance effect (measured on the fine list of increments only) is at most 4e-4 times the bound, but halving the increment changes the slip by 22 to 58 times the bound (0.0007 to 0.0018 mm; the threshold is 1 times).
All of this difference arises in the **first increment** of the release step (t 2 to 2.01 taken in one step, against two steps), and from then to t 3 the difference between the two computations stays unchanged. The cause was not measured: it may be the increment size itself, or the first step at the increments of the input file may have been accepted before the friction states settled (the residual at which that step was accepted is about 1e-3 N; for the first step of the fine increments it is 1e-7 N or less); the increments of the input file were never run with tighter tolerances, so these two causes cannot be separated.
p051 and p060 of the listed roster are not counted: both were lost through my own operations (launched before the GPU memory had been freed, stopped by mistake). This is not a result of the solver.

## 1. Method

- Physical quantity measured by the instrument: the slip difference of two gpufe computations at the same time (mean displacement of the cage nodes − mean displacement of the C4 endplate nodes, a vector, in millimetres)
- Physical quantity of the truth / comparison object: the V6 bound = 0.1 % × max(|slip|, 0.031 mm) (millimetres)
- Same kind of physical quantity: yes (millimetre against millimetre, the same design, the same t 2 state file, the same time)
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each computation is one deterministic computation (deterministic on) against a threshold fixed in advance; there is no sampling distribution; the denominator of the ratio has a lower limit of 0.031 mm × 0.1 % and will not degenerate.

- Sample size: n = 3 counted designs (p065 listed, p067 and p076 reserve), 5 computations each, all 15 reached the stop time with no cut; in addition 2 designs are not counted (p051, p060, each with only one unfinished base). The read-out has exit code 0.
- Coverage: the platform set `pilot_mu03r`, the deck of the extension window, friction coefficient 0.3, only the release step (2, 3]; c1 against fine compares 100 common times, fine against tight compares 200. The release-step slip of all three designs is very small (0.003 to 0.006 mm at t 3), so the bound is the lower-limit value 3.1e-5 mm over the whole range.
- Shape of the distribution of the denominator / null: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v06r_release_read_v6r_reg.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - results/gpufe_verify/v2/v06d_release_separation_dev_E_p014.json: to be determined. The development read-out of p014 gave an increment effect of 0.03; the three designs of this one read 22 to 58. The fine list of increments of that development run starts at t 2.01 (time_points of results/gpufe_verify/v2/v20_window_dev_v6h_fine_p014.json), that is, the first increment was not halved; the difference in this one comes exactly and entirely from the first increment. So the 0.03 of development did not test this. Whether halving the first increment of p014 would also give the same difference was not measured.
  - results/gpufe_verify/v2/v06d_release_separation_dev_p014.json: consistent. The defect of the old rule was that the fine increments got stuck at the tail of the release step and the residual did not shrink with the increment; in this one both fine and tight finished, the largest accepted residual is 6e-4 N, and nothing got stuck. The increment effect of this one is a different matter (the first increment).
  - results/gpufe_verify/VERIFICATION.md: consistent. The V6 row states that rule E "has not yet been verified on designs it has not seen"; this one is that verification, and the result is not passed.

## 4. Logic

1. The registered design rule: a design "passes" = all five computations reach the stop time, and the repeat, increment and tolerance ratios are all ≤ 1 → the increment effect is 50.16 for p065, 22.07 for p067 and 58.11 for p076, and none of the three designs passes (evidence: designs.*.increment_effect in results/gpufe_verify/v2/v06r_release_read_v6r_reg.json)
2. The registered verdict rule: any counted design with a ratio > 1 → "not passed"; the read-out program gives `fail`, with 3 counted (evidence: verdict and counted in results/gpufe_verify/v2/v06r_release_read_v6r_reg.json)
3. The repeat (c2 against c1) is 0 in all three designs (100 times); the tolerance effect (fine against tight) is 8e-6, 4.2e-4 and 1.7e-5 times the bound (at most 1.3e-8 mm) → in the release step of these three designs the repeat is not the source of the change in the answer; the tightness of the stop rule is not either, **on the fine list of increments (0.005)**. The increments of the input file (0.01) have no computation with tighter tolerances, so "whether the stop rule is tight enough at the increments of the input file" was not measured here (evidence: designs.*.noise and designs.*.tolerance_effect in results/gpufe_verify/v2/v06r_release_read_v6r_reg.json)
4. Only listed (I computed these directly from the two reports as an addition; they are not numbers of the read-out program): the slip difference of c1 and fine at t 2.01 is already the value of the whole range and does not change afterwards: p065 is 1.55e-3 mm at t 2.01 and 1.55e-3 mm at t 3; p067 is 6.84e-4 and 6.83e-4 mm; p076 is 1.80e-3 and 1.80e-3 mm. The first increment of c1 uses 10, 10 and 11 iterations, and each later increment 3 to 5 (evidence: results/gpufe_verify/v2/v20_window_v6r_reg_p065_c1.json, results/gpufe_verify/v2/v20_window_v6r_reg_p065_fine.json, results/gpufe_verify/v2/v20_window_v6r_reg_p067_c1.json, results/gpufe_verify/v2/v20_window_v6r_reg_p067_fine.json, results/gpufe_verify/v2/v20_window_v6r_reg_p076_c1.json, results/gpufe_verify/v2/v20_window_v6r_reg_p076_fine.json)
5. Two possible causes, not separated, neither measured: (a) the increment size itself: friction depends on the path, and whether the first step is taken in one step or in two may change which nodes slip first; (b) step 8: the first step at the increments of the input file is accepted too early. Whether the answer of FEBio itself would change with the first increment in the same way was not measured either (evidence: results/gpufe_verify/v2/v06r_release_read_v6r_reg.json)
6. Deviations (recorded as they are): (a) `v6r_reg_p051_base` ran out of GPU memory as soon as it was launched: the previous computation, which I had just stopped, had not yet freed the GPU memory of GPU 2 when the lane started. (b) `v6r_reg_p060_base` was stopped by me 53 seconds after it started (exit code 143): I wrongly thought that I had to stop the lane; the lane then went on to p065. By the registration rule "other error → not counted", both designs are not counted, and the names are used up. (c) So the three counted designs are 1 listed + 2 reserve; the two designs of the "interleave" layout (p051, p060) were not measured. (d) The commit in the provenance records of the computations differs (c28ab10, fcb09c5, 6c43199, 31844c7, 8f83550): during the computation there were commits by other work lines and commits of my own result files; `git diff c28ab10 8f83550 -- gpufe` is empty, and the solver program did not change. (e) GPU 2 was shared with a service of another account (16.9 GB for theirs, about 22 GB for my computation); the guard program did not trigger (evidence: results/gpufe_verify/v2/logs/v6r_reg_lane_gpu2.log)
7. Predictions made in advance, right or wrong: 1 (all three listed designs can be computed to the end) cannot be scored: p051 and p060 were lost by me; all 15 release-step computations and 3 insertion computations that the solver received finished. 2 (c2 against c1 is 0) is right. 3 (both effects < 0.2, passed) is wrong: the tolerance effect is right (at most 4e-4), the increment effect is wrong (22 to 58). The two risks listed in 4 either did not occur or were not measured: the fine increments did not get stuck; interleave was not measured (evidence: results/gpufe_verify/v2/GPUFE_V6R_PREREGISTRATION.md)
8. Only listed (read by me directly from the reports): the residual at which the first increment of c1 (t 2.01) is accepted is 1.07e-3, 1.67e-3 and 1.1e-3 N (p065, p067, p076), after 10, 10 and 11 iterations; for the first increment of fine (t 2.005) it is 2.6e-9, 1.5e-7 and 1.3e-7 N, after 8, 9 and 7. In another registration of the same day (GPUFE_HEADROOM, p065, deterministic off), a new start from that accepted state at t 2.01 was not accepted again within 10 iterations → the first step of c1 may have been accepted before the friction states settled; this and "the increment size" are two different causes (evidence: results/gpufe_verify/v2/v20_window_v6r_reg_p065_c1.json, results/gpufe_verify/v2/v20_window_v6r_reg_p065_fine.json, results/gpufe_verify/v2/v06i_headroom_read_headroom_reg.json)

## 5. Scale

- This effect: increment effect 22.07, 50.16 and 58.11 times the bound (slip difference 6.8e-4, 1.55e-3 and 1.80e-3 mm).
- Known detectable effect in the same batch of data: in the same batch of computations the repeat difference is 0 and the tolerance effect is at most 4.2e-4 times the bound; so 22 to 58 is not noise of the measuring method.
- Ratio: 58.11 (the largest increment effect ÷ the threshold of 1 times the bound; p076, t 3.0).
- **Reference verified**: the reference is the V6 bound fixed in advance (0.1 % × max(|slip|, 0.031 mm); 3.1e-5 mm over the whole range for these three designs), not a measured effect, so it will not degenerate; the noise of the measuring method itself is confirmed to be zero by the deterministic repeat (c2 against c1, 0 in all three designs).
- Seen in absolute quantities: the difference is 0.7 to 1.8 micrometres, while the slip itself of these three designs in the release step is only 3 to 6 micrometres. The bound uses one thousandth of the lower limit 0.031 mm (31 nanometres). This bound is written in the plan; whether it is loose or tight is not commented on here.

## 6. What cannot be claimed

- Do not say that rule E holds in the release step; nor that V6 passes or is closer to passing. The status of V6 does not change (`OPEN`).
- Do not say "rule E makes the answer worse": this one did not compare against the old rule or the shipped settings on the same designs.
- Do not say "the stop rule is clean in the release step": the tolerance effect was measured only on the fine list of increments (close to 0); the increments of the input file were not measured. What can be said: the repeat difference is 0, and the item that does not pass is "the increments of the input file against the fine increments".
- Do not say that the cause is the increment size, nor that the cause is a first step that is not converged enough: both are only inferred from "the difference appears at t 2.01 and does not change afterwards" and from the residuals of step 8; they were not separated and not measured.
- Do not say that FEBio does not have this problem, nor that it has: the increment dependence of FEBio was not measured.
- Do not say that this difference will (or will not) change the verdict numbers of the designs: the slip of the release step is not a verdict metric, the verdict is read in the load window; how large this difference becomes after it is carried into the window was not measured.
- Do not extend to the load window, flexion, friction coefficients other than 0.3, decks outside this set, or designs of the interleave layout.
- The default is not changed; restriction R04 and the capability labels do not change.
