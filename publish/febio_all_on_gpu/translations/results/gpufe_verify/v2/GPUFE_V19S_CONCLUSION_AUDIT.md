<!-- translation of results/gpufe_verify/v2/GPUFE_V19S_CONCLUSION_AUDIT.md; source sha256 c5f47fe6b268dcd5e7de2e277858c115f70089fa6c00f009d40d3e4fc63511a3 -->
# GPUFE_V19S conclusion audit

**Audit time**: 2026-12-14 03:38 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V19S_PREREGISTRATION.md
**Verdict**: pass (通過)

## Conclusion sentence

After every call of the plot-file output program, the solver state is bit-for-bit identical to the state before the call: 240 increments of the friction case p038 extension and 340 increments of the tied case p063 with six directions, 580 checks in total, all identical, and both sets of controls in each of the two cases were caught and restored. When the output content is computed for the first time in the whole process, only a few "with stress" keys in the kernel-function table were added.
By the rule fixed in the registration, the state of V19 changes to pass. The "one computation with output on and one with output off must be identical" item of the first registration of V19 is still recorded as fail (that method cannot separate the output from the difference between computations of the solver). This upgrade was decided by me under the registered rule, and the PI can change it back to "partial pass".

## 1. Method

- Physical quantity measured by the instrument: before and after the call of `plot.add()`, how many pieces differ in the fingerprint of the whole solver state (piece = one array, number or string; each piece has one bit-for-bit checksum).
- Physical quantity of the truth / comparison target: the fingerprint of the same solver object before the call.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: one entry "same or different" per increment, the threshold is 0 pieces different, and there is no distribution and no denominator.

- Sample size: n = 2 cases (F1 friction p038 full extension run, 240 increments, 2102 iterations; T tied p063 with six directions, 340 increments, 942 iterations), 580 check entries in total; the 4 registered commands were each run once, all with exit code 0, and the code is `gpufe/` at commit 9379668. The fingerprint has about 34 thousand pieces each time, and of the state quantities that must be covered, F1 has 106 and T has 128, all found.
- Coverage: one full friction run (insertion, release, preload, extension) and one full tied run (including sticking and six dynamic steps). Only the default way of calling is verified (current state, current time). The only types that the fingerprint cannot walk into are the two allowed by the registration (Python functions, the factorization object of the linear solver); the internal state of GPU libraries is not in the fingerprint.
- Shape of the denominator / null distribution: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v19_state_v19s_F1.json, results/gpufe_verify/v2/v19_state_v19s_T.json).

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - results/gpufe_verify/v2/GPUFE_V19S_PREREGISTRATION.md: consistent. The predictions made in advance were: T passes 85 %, F1 passes 88 %, both pass 78 %. Both passed. The object types or caches that might appear extra did not appear.
  - results/gpufe_verify/v2/GPUFE_V19_CONCLUSION_AUDIT.md: consistent. The "on / off comparison" fail of that file stays as recorded and is not rewritten. Its audit states that the method cannot separate the two sources, and this run measures the state itself.
  - results/gpufe_verify/v2/v19_onoff_v19c_T.json: consistent. The two computations with output on and off differ by 1.2e-4 mm. This run shows that the output program did not change the state covered by the fingerprint, so this difference is attributed to the difference between computations of the solver (the question of V7, not passed) and not to the output. This statement holds "within the coverage of the fingerprint".
  - results/gpufe_verify/v2/v19_state_dev_p014.json: consistent. The development result, all 20 entries identical, agrees with this run.
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. The criterion of V19 (feeding FEBio data must give the same result as the original) passed 3 cases in the first registration; this run is an extra check, it did not relax it, and it did not move the threshold.
  - human_study/DECISIONS.md: consistent. Restriction R04 stays, and the capability labels stay suspended.

## 4. Logic

1. F1: the computation finished; each of the 240 increments has one check entry, and the 240 entries are identical; `missing` is empty; `skipped` has only the two allowed types; the first call changed only `s._cfun.keys`; both sets of controls (t 0.1 and t 4.0), 10 items each, were caught and restored → F1 passes (evidence: results/gpufe_verify/v2/v19_state_v19s_F1.json)
2. T: the computation finished; all 340 entries are identical; `missing` is empty; `skipped` has only the two allowed types; the first call changed only `s._cfun.keys`; both sets of controls (10 items at t 0.1, 11 items at t 9.5, the extra item being the sticking offset) were caught and restored → T passes (evidence: results/gpufe_verify/v2/v19_state_v19s_T.json)
3. The raw record of every entry is in `plot_state` of the computation report, and the read-out program only summarizes → the summary can be traced back (evidence: results/gpufe_verify/v2/v20_window_v19s_F1.json)
4. The raw record of the tied case is the same as above (evidence: results/gpufe_verify/v2/v20_window_v19s_T.json)
5. Registered overall verdict: write pass only if both cases pass → pass; rule fixed in the registration: if this run passes, the state of V19 changes to pass, and the same row states that the on / off comparison of the first registration failed and why (evidence: results/gpufe_verify/v2/GPUFE_V19S_PREREGISTRATION.md)

## 5. Scale

- This effect: the number of pieces that differ in the 580 checks is 0.
- Known detectable effect in the same data: the controls move one value by one smallest floating-point step (one among several million values), or keep the changes that the output program makes temporarily and do not put them back; there are 41 control items in the four sets, every item made the fingerprint change, and what changed was the piece that was touched.
- Ratio: 1.0 (the size of the change injected by the control ÷ the smallest change that the gauge can resolve; both are one smallest floating-point step). It means that the resolution of the gauge is the smallest possible change, so "0 pieces different" is not caused by a gauge that is too blunt.

## 6. What cannot be claimed

- Do not say "the results of the two computations with output on and output off are the same": the two computations differ anyway (V7 not passed).
- Do not say the solver is reproducible.
- Do not say the output has "absolutely" no influence on the computation: the fingerprint does not contain the internal state of GPU libraries (memory allocation, the inside of the factorization object, compile caches).
- Do not say that the gpufe verdict numbers agree with FEBio (V20, V21), and do not say gpufe is verified or can be used for ranking and verdicts: R04 stays.
- Calls that pass in another position field were not verified.
- The upgrade of V19 to pass was decided by me under the registered rule, and it is not accepted by the PI; the PI can change it back.
