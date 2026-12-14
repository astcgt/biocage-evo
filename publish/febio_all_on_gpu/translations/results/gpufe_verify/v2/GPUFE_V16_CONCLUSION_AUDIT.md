<!-- translation of results/gpufe_verify/v2/GPUFE_V16_CONCLUSION_AUDIT.md; source sha256 387a0a74f57979648a3fd94b2b39a7e621adf3c1dd0c3abd8a87343f5d63edef -->
# GPUFE_V16 conclusion audit

**Audit time**: 2026-12-14 20:05 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V16_PREREGISTRATION.md
**Verdict**: fail (不通過)

## Conclusion sentence

V16 (can the friction difference between gpufe and FEBio be explained by the stick point rule) is registered as "fail": of the three decks, only the third has a difference that can be explained. On the first two decks, the difference from FEBio is the same 0.32 % and 0.31 % for the shipped default, the swapped rule and the unswapped rule (the rule has no effect there, so they are not evidence of a "successful explanation"). On the third deck, after gpufe is changed to the rule of FEBio (including one more reset after the first line search of each increment), it still differs by 1.05 % (threshold 1 %).
On this one deck most of the difference was explained: the shipped-default gpufe differs from FEBio by 7.4 %, changing only "reset at each increment" gives 10.4 %, and adding "reset after the line search" brings it down to 1.05 %; the ratio in the two increments before sliding starts agrees to within 0.001. The remaining 1 % lies on the sliding plateau, and its cause was not investigated.

## 1. Method

- Physical quantity measured by the instrument: the tangential reaction force / normal reaction force of the top face (dimensionless), taken at the 20 increments of the dragging segment, the gpufe value minus the FEBio value, the largest difference divided by mu.
- Physical quantity of the truth / comparison object: the same ratio (dimensionless) of FEBio 4 on the same input file and the same increments.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each cell is the largest of 20 definite differences against a line fixed in advance (1 % of mu); there is no sampling distribution; the denominator mu is an input value (0.2 or 0.3).

- Sample size: n = 3 reports x 4 gpufe legs = 12 gpufe computations, plus 3 x 2 FEBio computations; the 4 registered names each ran once, all exit codes are 0.
- Coverage: all 12 gpufe computations converged to t = 1. Shipped FEBio ended normally on all three reports, with 20 dragging increments each. FEBio with stick memory ended on `reg_a` and `reg_b` and did not finish on `reg_f`. The three reports have the same parameters as the development computations and are not independent data.
- Denominator / null distribution shape: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v16_reg_readout.json).

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. Plan section 5 says "FEBio resets once more at the first line search (derived from reading the code, not measured)"; this time it was measured: with this step added, the difference in the onset-of-sliding segment falls from 10.4 % to 0.3 %.
  - results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md: consistent. V11 recorded that the ratio of shipped FEBio is low on 6 decks, with the cause written as "inferred". The three decks here are the three where FEBio did not cut the increments smaller by itself; on these three the plateau ratio of FEBio is only 0.5 % to 2 % low; the 15 % low of V11 appears on the decks where it cut the increments smaller, and these were not tested this time.
  - results/gpufe_verify/v2/v17h_block_slip_onset.json: consistent. That the friction plateau of shipped FEBio changes with the increment count while the version with stick memory does not has been recorded before.
  - results/gpufe_verify/v2/GPUFE_V12_CONCLUSION_AUDIT.md: consistent. The drift of shipped FEBio in the holding segment is proportional to the increment count, consistent with "a new stick point at every increment".

## 4. Logic

1. The 4 registered names each ran once with exit code 0; the program and the registration are in the same commit (d1e7684); the `dirty_gpufe` of the source record is true, because of `gpufe/verify/v17g_hold_restart.py` from another line of work (evidence: results/gpufe_verify/v2/v16_reg_readout.json, results/gpufe_verify/v2/GPUFE_V16_PREREGISTRATION.md)
2. The gate passes: on `reg_f` the ratio of the first two increments of the dragging segment of shipped FEBio is 0.1269 and 0.2334, with 20 dragging increments in all, the same as the fact table (evidence: results/gpufe_verify/v2/v16_reg_f.json, results/gpufe_verify/v2/v16_facts_f.json)
3. The detection control passes: the `reset` leg (without the step after the line search) differs by 10.4 % on `reg_f`, which is larger than 5 %; the largest difference is at the 2nd dragging increment (0.2645 against 0.2334) (evidence: results/gpufe_verify/v2/v16_reg_f.json)
4. `reset2` leg (the verdict line): `reg_a` 0.32 %, `reg_b` 0.31 % -> pass (on these two cells the numbers of the three legs are the same, the rule has no effect); `reg_f` 1.05 % -> fail. On `reg_f` the first two increments differ from FEBio by −0.0003 and −0.0008; the largest difference is at the 11th dragging increment (0.2970 against 0.2939), on the sliding plateau (evidence: results/gpufe_verify/v2/v16_reg_f.json, results/gpufe_verify/v2/v16_reg_readout.json)
5. `rmap` leg (against FEBio with stick memory): `reg_a` 0.39 % -> pass; `reg_b` 19.2 % -> fail, because in the last 7 increments the ratio of that FEBio falls from 0.2985 to 0.2417 and then returns to about 0.293, while gpufe stays at 0.299; on `reg_f` that FEBio did not finish -> not computable (算不出). The leg is recorded as "not computable" (evidence: results/gpufe_verify/v2/v16_reg_b.json, results/gpufe_verify/v2/v16_reg_readout.json)
6. `shipped` (shipped default, only listed): the difference from shipped FEBio is 0.32 %, 0.31 %, 7.4 % (evidence: results/gpufe_verify/v2/v16_reg_readout.json)
7. Predictions right and wrong: all five are right (verdict fail; `reg_f` 1.05 %; first two increments within 0.001; `reset` 10 %; `rmap` three cells; all converge). The predictions came directly from development computations with the same parameters (evidence: results/gpufe_verify/v2/GPUFE_V16_PREREGISTRATION.md, results/gpufe_verify/v2/v16_dev_f2.json)

## 5. Scale

- This effect: the failing cell on the verdict line is 1.05 % of mu (`reg_f`, `reset2`).
- Effect known to be detectable in the same data: threshold 1 %; the difference of one step fewer on the same report is 10.4 %.
- Ratio: 1.05 (1.05 % / 1 %). This is a marginal fail: it exceeds the threshold by 0.05 percentage point.

## 6. What cannot be claimed

- We cannot say "V16 passes" or "the difference has been fully explained": the verdict line exceeds the threshold on one deck; the source of the remaining 1 % was not investigated (the normal force of gpufe is about 2 % higher than FEBio, and whether this leaks into the ratio was not measured separately).
- We cannot say "almost passes, so it counts as a pass": the threshold was written by the plan and was not changed. Whether to accept these 0.05 percentage points is the PI's decision.
- We cannot say "the reset after the line search in FEBio is a program error": here we only measured that "with this step added, gpufe agrees with the onset-of-sliding segment of FEBio".
- We cannot extend the result of `rmap` against FEBio with stick memory to the formal windows: that FEBio did not finish on some of these small static decks, and on others its ratio jumps around; the formal windows are dynamic steps whose convergence is recorded separately.
- We cannot say this is an independent verification: the three decks have the same parameters as development; only the three with fixed increments were used (the plan has no such restriction; the deviation is listed as pending item 65). "Difference divided by mu" was set by me.
- We cannot lift restriction R04 or change the capability labels; neither the defaults nor the thresholds were changed.
