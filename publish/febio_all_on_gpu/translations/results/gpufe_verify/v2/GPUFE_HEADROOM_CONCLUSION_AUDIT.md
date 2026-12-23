<!-- translation of results/gpufe_verify/v2/GPUFE_HEADROOM_CONCLUSION_AUDIT.md; source sha256 8968920bb2768fc939388e53139b78b7f47a35fb3d70dd724c5330e951d9730f -->
# GPUFE_HEADROOM conclusion audit

**Audit time**: 2026-12-23 14:28 (+0800)
**Revision**: corrected the same day at 14:4x after an outside review (the verdict did not change): the saving of `exact` is not an upper limit (conclusion sentence, steps 3 and 7 of section 4, section 6); step 10 added (a cause found by reading the code).
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_HEADROOM_PREREGISTRATION.md
**Verdict**: not passed (不通過)

## Conclusion sentence

By the rule written in the registration, the verdict is **not passed**: in the first dynamic step of design p014 (t 3 to 3.5, rule E), with the first iterate of every increment replaced by "the accepted answer of the baseline", the savings of the two computations are 1.236 and 1.592, both below the threshold 2.
But this number is **not the upper limit of "how much a perfect starting point can save"**; this assumption of the registration was wrong: in the same data a starting point that is only nine tenths right does better (dynamic step 1.331 against 1.236; release step 1.769 against 1.211). A reading of the code finds one cause: the ratio checks of the stop rule take the update of the first step of the same solve as the denominator; the closer the starting point is to the answer, the smaller the first step and the harder the check is to pass. So the true upper limit was **not measured** this time.
No real predictor was tested, and no model was trained.

## 1. Method

- Physical quantity measured by the instrument: for the same increment, the same starting point and the same stop rule, the total Newton iterations of the baseline ÷ the total counted iterations after the first iterate is replaced (dimensionless)
- Physical quantity of the truth / comparison object: the threshold of 2 times fixed in advance (dimensionless)
- Same kind of physical quantity: yes (ratio of iteration counts against ratio of iteration counts)
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each saving is the quotient of the iteration totals of 10 increments in one computation, against a threshold fixed in advance; the denominator (counted iterations) is at least equal to the number of increments and will not degenerate; the two repeats are used only to see whether they fall on the same side of the threshold, not as an error estimate.

- Sample size: n = 2 computations of the dynamic step (the same design p014, the same starting state, the same settings, without deterministic), 10 increments each, both finished, the baseline had no cut; in addition 1 computation of the release step (p065, 10 increments), reported only.
- Coverage: only the first dynamic step of p014 (t 3 to 3.5, the increment of the deck 0.05, `max_newton=240`) and the first 10 increments of the release step of p065; rule E. The second computation (wb) does only `exact`.
- Shape of the distribution of the denominator / null: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v06i_headroom_read_headroom_reg.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - results/gpufe_verify/v2/GPUFE_V6W_CONCLUSION_AUDIT.md: consistent. That one measured that in the first dynamic step the accepted residual reaches 0.49 to 1.03 N and that the repeat difference without deterministic exceeds the bound; the baseline iteration counts of the two computations of this one are 241 and 207, the largest accepted residuals are 0.596 and 0.883 N, and starting from the accepted state it is often not accepted, which is the other side of the same thing.
  - results/gpufe_verify/v2/v06d_release_separation_dev_E_p014.json: consistent. The release step of rule E takes about 4 iterations per increment; in this one the first increment of the release step takes 10 and the others 4, the `exact` saving is 1.211, which does not save two times, in line with the expectation made in advance.
  - results/gpufe_verify/VERIFICATION.md: consistent. The V6 row states that the stop rule of the dynamic step has not been decided yet; this one did not change it.

## 4. Logic

1. The registered read-out number: saving = total iterations of the baseline ÷ total counted iterations; a first iterate that does not converge within the limit is counted with the iterations of the baseline → the `exact` of wa is 1.236 (10 increments, 5 did not converge), that of wb is 1.592 (10 increments, 5 did not converge) (evidence: window_a.saving, window_b.saving and not_converged in results/gpufe_verify/v2/v06i_headroom_read_headroom_reg.json)
2. The registered verdict: both < 2 → "not passed"; the read-out program gives `fail`, and there is no reason for "cannot be judged" (both finished, each counts 10 increments, and they fall on the same side) (evidence: verdict and why in results/gpufe_verify/v2/v06i_headroom_read_headroom_reg.json)
3. The way of computing of the read-out is on the high side for every kind of first iterate (one that did not converge is counted only with the iterations of the baseline; the actual cost is higher) → for this one kind of starting point, `exact`, 1.236 and 1.592 are not underestimated, and the registered verdict will not be overturned by this way of computing. But this is not the same as "no starting point saves two times": see steps 4, 5 and 10 (evidence: gpufe/verify/v06i_headroom_read.py)
4. Only listed: the `a09` of wa (nine tenths of the guess right) is 1.331, higher than the `exact` of the same computation (1.236), with 7 of 10 increments not converged within the limit; `extrap` (extrapolation from the previous two steps, which does not need to know the answer) is 1.078, with 6 of 8 increments not converged (evidence: window_a in results/gpufe_verify/v2/v06i_headroom_read_headroom_reg.json)
5. Only listed: in the release step (p065, t 2 to 2.1) `exact` is 1.211, `a099` 1.533, `a09` 1.769, `a05` 1.394, `extrap` 1.28; the baseline takes 46 iterations (10 in the first increment, 4 in each of the others). `exact` did not converge within the limit in the first two increments; in the other increments `exact` uses 3 iterations, and `a099` and `a09` use 2 (evidence: release in results/gpufe_verify/v2/v06i_headroom_read_headroom_reg.json)
6. Only listed: the two baselines of the dynamic step have the same settings but different iteration counts (241 and 207), and from the 2nd increment on the iteration count of every increment differs (for example t 3.2: 61 against 28); the largest difference between the state that `exact` converges to and the accepted state of the baseline is 2.1e-4 and 3.0e-4 mm (evidence: results/gpufe_verify/v2/stall_probe_headroom_reg_wa.json, results/gpufe_verify/v2/stall_probe_headroom_reg_wb.json)
7. Two possible causes, not separated, neither measured by a computation: (a) the denominator of the stop rule in step 10; (b) the baseline of this step is mostly accepted by the ratio check at a residual of 0.1 to 0.9 N, the accepted point is not a fixed point of the iteration, and starting from it the contact and stick-slip states flip again (evidence: results/gpufe_verify/v2/stall_probe_headroom_reg_wa.json)
8. Deviations and usage (recorded as they are): (a) the stand-in pass before the registration took 38 seconds; the three registered computations took 354, 187 and 103 seconds; 682 seconds in total (about 11 minutes), with a limit of 1800 seconds. (b) Commit in the provenance records: all three computations started after 3a31668; during that time I committed the result files of GPUFE_V6R (9c159ad, which contains no file of gpufe/). (c) The plan originally said the dynamic step once and 30 increments of the release step; before the registration, following an external review, this was changed to the dynamic step twice and 10 increments of the release step, and the option `variants` was added (written in the registration file) (evidence: results/gpufe_verify/v2/logs/headroom_reg_lane_gpu0.log)
9. Predictions made in advance, right or wrong: 1 (both between 1.5 and 3) is half wrong: wa is 1.236, below the range; the two fall on the same side, right. 2 (`a09` below 1.5) is right: 1.331. 3 (`extrap` does not converge in more than half and is below 1.2) is right: 6 of 8, 1.078. 4 (release-step `exact` 1.5 to 4) is wrong: 1.211; the baseline takes 3 to 5 iterations per increment, except the first increment (10). 5 (the dynamic-step baseline is cut at least once) is wrong: neither of the two had a cut (evidence: results/gpufe_verify/v2/GPUFE_HEADROOM_PREREGISTRATION.md)
10. Reading of the code (no computation was run): the ratio checks are "the update of this step ÷ the update accumulated in this solve ≤ dtol" and "the energy of this step ÷ the energy of the first step of this solve ≤ etol"; the accumulated quantity starts from zero, and the reference energy is taken from the first step. Rule E switches the absolute floor off (`res_abs=0`), so only these two ratios and the cycle rule are left. When the starting point is the answer, the update and the energy of the first step are small to begin with, and later steps must be a thousand times and a hundred times smaller again before they are accepted → this stop rule is unfavourable to "a good starting point"; that `exact` is slower than `a09` agrees with this reading. Whether it is the whole cause was not measured (evidence: gpufe/newton.py)

## 5. Scale

- This effect: `exact` savings of 1.236 and 1.592 (threshold 2).
- Known detectable effect in the same batch of data: between the two computations with identical settings, the saving differs by 0.36 (1.592 − 1.236) and the baseline iteration count by 34 (241 against 207); this is the repeatability of this quantity in this step. The distances of the two from the threshold are 0.76 and 0.41, both larger than this difference.
- Ratio: 0.62 and 0.80 (saving ÷ threshold 2).

## 6. What cannot be claimed

- Do not say "even when the starting point is the answer, less than half is saved" as a physical or algorithmic upper limit: `exact` is not an upper limit (`a09` does better), and the denominator of the stop rule changes with the starting point. All that can be said: by the registered reading, this one kind of starting point, `exact`, gives 1.236 and 1.592 times in this step.
- Do not say "a good first iterate is of no use" or "a learned model is of no use": the true upper limit was not measured; this one measured only one step of one design and one stop rule.
- Do not say "a learned model can save 1.2 to 1.8 times": no real predictor was tested.
- Do not say the cause is settled: the two causes of step 7 were not separated; step 10 is a reading of the code, not a measurement.
- Do not take the numbers of the release step as a verdict; "guessing nine tenths is better than guessing all right" was seen only in 10 increments of each of these two steps.
- Do not extend to other designs, the load window (after t 3.5), costs other than the number of iterations (the time of each iteration, the cost of the predictor itself), or other stop rules (for example the shipped settings, which have an absolute floor).
- The difference between the two computations is not an error range, only one sample of the repeatability of this step.
- Do not say gpufe is verified or can be used for ranking and verdicts; restriction R04 and the capability labels do not change; this is not one of the 23 verification items.
