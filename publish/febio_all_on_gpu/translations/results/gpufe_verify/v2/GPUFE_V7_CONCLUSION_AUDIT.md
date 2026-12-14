<!-- translation of results/gpufe_verify/v2/GPUFE_V7_CONCLUSION_AUDIT.md; source sha256 a793fe6895d1b86d5fc778d15c4cff295c0696d3ccf7aa56317719b4723f99e4 -->
# GPUFE_V7 conclusion audit

**Audit time**: 2026-12-14 06:37 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V7_PREREGISTRATION.md
**Verdict**: pass (通過)

## Conclusion sentence

With the option `deterministic=true` on, gpufe gives bit-for-bit identical results when the same input is recomputed. Stick p063 full run, computed twice on the same GPU and once on another GPU of the same model: all three runs are exactly identical (340 increments, 940 iterations). Friction p038 extension full run, computed twice on the same GPU: exactly identical (240 increments, 2033 iterations). The maximum difference is 0, and the threshold is 1e-6.
With the default settings (option off) this does not hold: the same two cases computed twice each differ by 1.2e-4 mm and 0.003 mm.
So V7 is recorded as "partial": reproducible with the option on, not reproducible by default; it is not counted in the number of passed items. Whether to make the option the default affects the V22 speed verdict and is pending item 52.

## 1. Method

- Physical quantity measured by the instrument: for each increment, the maximum absolute difference between two computations of the C3 position (mm) and rotation vector (rad), the mean cage node displacement and the mean C4 endplate node displacement (mm).
- Physical quantity of the truth / comparison object: the same quantity of another computation with the same input and the same options.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each pair of computations gives one maximum absolute difference, compared with the threshold 1e-6 fixed in advance; there is no distribution and no denominator.

- Sample size: n = 2 cases, 5 new computations (stick p063 three times: GPU 0 twice, GPU 3 once; friction p038 extension twice: GPU 0), 3 comparison pairs in all, with 1020 and 720 sets of numbers per pair; the 9 registered commands were each run once, all exit codes are 0, and the code is `gpufe/` at commit b162cbf. The side record uses the 2 default-setting pairs of the first V19 registration; no new computation was added.
- Coverage: one stick full run (six directions) and one friction full run (insertion, release, preload, extension). The GPU change was done only for the stick case and only to another card of the same model (A100 40 GB). The other options are defaults (including the 0.05 N absolute floor).
- Denominator / null distribution shape: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v07_repeat_v07_T.json, results/gpufe_verify/v2/v07_repeat_v07_F.json).

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - results/gpufe_verify/v2/GPUFE_V7_PREREGISTRATION.md: consistent. Predictions in advance: T same card 92 %, other card 80 %, F 85 %, overall verdict 68 %, both default pairs fail 97 %; all five came out as predicted.
  - docs/GPUFE_VERIFICATION_PLAN.md: open. The plan says "same input, same GPU twice, another GPU once, <= 1e-6" and does not say whether it must hold with the default settings. This result holds only with the option on, so it is not recorded as a full pass of the item; it goes to the PI to decide (pending item 52).
  - results/gpufe_verify/v2/GPUFE_V22_CONCLUSION_AUDIT.md: open. The V22 speed was measured with the default settings. With the option on, the wall-clock times of this registration are: stick p063 151 seconds (the default value measured in the V22 registration is about 60 % of this), friction p038 1263 seconds. If the option becomes the default, V22 must be registered again; this registration does not change the V22 verdict.
  - results/gpufe_verify/v2/GPUFE_V19_CONCLUSION_AUDIT.md: consistent. The "same input twice, difference 1.2e-4 mm, 0.003 mm" seen there is the two pairs of the side record of this registration, with the same numbers.
  - results/gpufe_verify/v2/v07_repeat_dev_p014_det.json: consistent. The development result (friction p014 full run, two runs bit-for-bit identical) agrees with this result.
  - human_study/DECISIONS.md: consistent. Restriction R04 stays.

## 4. Logic

1. T: all three computations finished, with the same input file hash and options; a against b (same GPU) has maximum difference 0 and the same iteration count in every increment; a against c (GPU 0 against GPU 3) has maximum difference 0; the control moved by 2e-6 was judged fail and the one moved by 5e-7 did not add a fail -> T passes (evidence: results/gpufe_verify/v2/v07_repeat_v07_T.json)
2. F: both computations finished, with the same input and options, maximum difference 0, and the reaction force difference is also 0; the control behaves as expected -> F passes (evidence: results/gpufe_verify/v2/v07_repeat_v07_F.json)
3. Default-setting stick pair: maximum difference 1.2e-4 mm, and the iteration count differs in individual increments -> fails 1e-6 (evidence: results/gpufe_verify/v2/v07_repeat_v07_T_default.json)
4. Default-setting friction pair: maximum difference 0.003 mm, total iterations 2165 against 2116 -> fails 1e-6 (evidence: results/gpufe_verify/v2/v07_repeat_v07_F_default.json)
5. The overall verdict of the registration asks only "with the option on": T and F both pass -> pass; the status rule fixed in the registration: V7 is recorded as "partial" and is not counted in the passed number until the PI decides pending item 52 (evidence: results/gpufe_verify/v2/GPUFE_V7_PREREGISTRATION.md)

## 5. Scale

- This effect: with the option on, the maximum difference of recomputation is 0 (mm, rad); with the default settings it is 1.2e-4 and 0.003 mm.
- Effect known to be detectable in the same data: the control moves one number by 2e-6 (2 times the threshold) and is judged fail; moving it by 5e-7 (half the threshold) is not. The default-setting differences are 120 to 3000 times the threshold and are also judged fail.
- Ratio: 2.0 (control injected amount 2e-6 / threshold 1e-6). This means the comparison can tell apart a difference of twice the threshold; the difference with the option on is 0, far below the threshold, so it is not that the instrument cannot resolve it.

## 6. What cannot be claimed

- We cannot say that the gpufe default settings are reproducible.
- We cannot say that the results stay identical on a different GPU model, a different library version or a different driver: only another card of the same model was tried, and only for the stick case.
- We cannot say that "reproducible" means "correct".
- We cannot use the wall-clock time of this registration to judge speed; with the option on it is slower, and each matrix factorisation needs 7 to 15 GB of memory.
- We cannot say that V7 passes as a whole item: the status is "partial", awaiting the PI decision on item 52.
- We cannot say that gpufe is verified or usable for ranking and verdicts: R04 stays.
