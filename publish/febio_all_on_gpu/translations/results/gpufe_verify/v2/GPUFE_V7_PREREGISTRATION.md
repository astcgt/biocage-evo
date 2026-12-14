<!-- translation of results/gpufe_verify/v2/GPUFE_V7_PREREGISTRATION.md; source sha256 8ca0993308889d40a08a06ac6b2e8d7c2a3ff0e7064fad6b18b6b1df075bb952 -->
# Pre-registration of GPUFE_V7

Written: 2026-12-14 05:44 (+0800). **This file was finished and committed before any computation that produces a conclusion was run.**

## Question and why we ask
Item V7 of the verification plan (reproducibility): the same input, computed twice on the same GPU and once on another GPU, must give results that agree to 1e-6.
Current state: this does not hold with the default settings. With the same input computed twice, stick case p063 differs by 1.2e-4 mm, and friction case p038 extension differs by 0.003 mm (the two computations of the first V19 registration). The cause was found during development: when the GPU sums a large number of values, the order is different each time, so the last digit differs. The linear solver does the same. The stopping condition then magnifies this difference into a different iteration count.
Analogy: give the same stack of invoices to two people and ask each to add it up once. If they start with different invoices, the last cent may differ. That one-cent difference then decides whether to do one more reconciliation, and the later results drift further apart.
This registration asks two things:
- Main question: with the new option `deterministic=true` (fixed summation order, linear solver in reproducible mode), does the same input give results that agree to 1e-6 when recomputed? Two runs on the same GPU and one run on another GPU of the same model.
- Side record: how large is the difference with the default settings (option off)? Read it from the two computations that were already registered and run. No new computation is added.

## Data and construction (fixed in advance)
- Code: `gpufe/` at commit `b162cbf` (option `deterministic` in `newton.py`, `verify/v20_window.py`, `verify/v07_repeat.py`). Each command runs once through `gpufe/verify/regrun.sh`, with 2 CPU threads and the environment variable `CUBLAS_WORKSPACE_CONFIG=:4096:8`. FEBio is not run.
- Two cases (development used only stick p062 and friction p014):
  - T: `human_study/al_v2/physio_fix/p063_gpu3` (stick, full run, six directions).
  - F: `human_study/al_v2/pilot_mu03rN/p038/w_extension` (friction, full run: insertion, release, preload, extension).
- Computations (all other options are defaults, including the absolute floor of 0.05 N):
  - `v20_window.py <T> 3000 v07_T_a deterministic=true` and `... v07_T_b deterministic=true`, on GPU 0;
  - `... v07_T_c deterministic=true`, on another GPU: at launch time, the first of GPU 3, 4, 5, 6 with utilisation <= 25 % and free memory >= 20 GB (same model, A100 40 GB). If none of the four qualifies, the run is not made and that cell is written as "not decidable".
  - `v20_window.py <F> 6000 v07_F_a deterministic=true` and `... v07_F_b deterministic=true`, on GPU 0. The friction case does not change GPU (each run takes about 20 minutes and about 22 GB of memory; we do not take other people's cards).
- Read-outs: `v07_repeat.py v07_T v07_T_a v07_T_b v07_T_c` and `v07_repeat.py v07_F v07_F_a v07_F_b`.
- Side record: `v07_repeat.py v07_T_default v19c_T_plot v19c_T_noplot` and `v07_repeat.py v07_F_default v19c_F1_plot v19c_F1_noplot` (computations of the first V19 registration; the V19 added registration confirmed that the output code does not change the solver state, so these two pairs are "same input, computed twice with default settings").
- New labels `v07_*`. The registered computations of V19, V21 and V22 are not rerun. Speed is recorded only, not judged.

## Read-outs (fixed in advance)
- For each pair (the first computation against each other computation): the increment times are the same; for each increment, the maximum absolute difference of the C3 position (mm) and rotation vector (rad), the mean displacement of the cage nodes, and the mean displacement of the C4 endplate nodes (mm).
- Also recorded: whether the iteration count of each increment is the same, whether it is bit-for-bit identical, and the maximum difference of the C3 reaction force and moment (recorded only).
- Threshold: maximum absolute difference <= 1e-6 (mm or rad), the value written in plan item V7.

## Yardstick check (seven gates)
**V1 Dimension**: the read-out is the difference of the same quantity between two computations (mm, rad), and the question asks exactly "how much does the recomputation differ". The plan gives no unit for the threshold 1e-6; here we take it as an absolute value (mm, rad). The slip amounts used for verdicts are between 0.01 and 1 mm, so an absolute 1e-6 mm is stricter than or equal to a relative 1e-6.
**V2 Null non-degenerate**: the two default-setting pairs are known to differ (1.2e-4 mm, 0.003 mm), so this comparison is not "always identical".
**V3 Null shape**: this is not a statistical test. There is no distribution and no denominator.
**V4 Reachability**: reachable. During development, two runs of stick p062 (two pairs) and one pair of friction p014 (two runs, 244 increments, 1436 iterations) were bit-for-bit identical. The plan defines the threshold.
**V5 Comparability**: for each pair, the input file hash and the solver options must be the same (the read-out program checks this). Only "which run" or "which GPU" differs.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: control as in plan section 2, item 4: moving one number of the second computation by 2e-6 (2 times the threshold) must be judged fail (不通過); moving it by 5e-7 (half the threshold) must not add a fail.

## Gates and criteria (if the control fails, the result is void: end early and do not look at the main result)
- Gate: if `regrun.sh` refuses to run, the run does not count as run. If the control does not behave as expected, that case is void (write "not decidable"). If a computation stops because the shared GPU has too little free memory, write "fail, cause: shared GPU" and do not rerun.
- T passes: both pairs, a against b and a against c, pass (all runs finished, same input and options, same increment times, maximum difference <= 1e-6), and the control behaves as expected. If the run on another GPU did not finish, write only "same GPU passes, other GPU not decidable".
- F passes: the pair a against b passes, and the control behaves as expected.
- Overall verdict (main question): write "pass" only if both T and F pass.
- Rule for the V7 status (fixed in advance): if this registration passes, V7 is recorded as "partial": reproducible with the option on, not reproducible with the default settings. Whether to make the option the default is pending item 52 (it affects the V22 speed verdict). Until the PI decides, it is not counted in the number of passed items. If this registration fails, V7 stays not passed.
- The threshold 1e-6 and the control quantities are frozen before the run.

## Background consistency (what this prediction must agree with)
- `docs/GPUFE_VERIFICATION_PLAN.md`: consistent. The wording of V7, "same input, same GPU twice, another GPU once, <= 1e-6", is used as written. The plan does not require it to hold with the default settings; this point is listed as pending.
- `results/gpufe_verify/v2/v07_repeat_dev_det.json`: consistent. Development result: stick p062, two runs with the option on, bit-for-bit identical.
- `results/gpufe_verify/v2/v07_repeat_dev_p014_det.json`: consistent. Development result: friction p014 full run, two runs with the option on, bit-for-bit identical.
- `results/gpufe_verify/v2/v07_repeat_dev_default.json`: consistent. One pair with default settings differs by 1.2e-4 mm and fails; the side record of this registration is expected to be the same.
- `results/gpufe_verify/v2/GPUFE_V19S_CONCLUSION_AUDIT.md`: consistent. The output code does not change the solver state, so the two V19 computations (output on / off) can be taken as "default settings computed twice".
- `results/gpufe_verify/v2/GPUFE_V22_CONCLUSION_AUDIT.md`: open. The V22 speed was measured with the default settings. With the option on, stick p062 takes 154 seconds against 103 seconds with defaults (development values). If the option becomes the default, V22 must be registered again. This registration does not change the V22 verdict.
- `human_study/DECISIONS.md`: consistent. Restriction R04 stays.

## Predictions in advance (record right and wrong)
- T: a against b bit-for-bit identical: 92 %.
- T: a against c (other GPU) passes: 80 %. The library only guarantees identical results for GPUs of the "same architecture"; all seven are the same model, so identical results are expected, but this has not been tried.
- F: a against b passes: 85 %. Most likely failure: not enough free memory on the shared GPU (this mode needs about 22 GB).
- Overall verdict pass: 68 %.
- Both default-setting pairs of the side record fail: 97 %.

## What cannot be claimed
- We cannot say that the gpufe default settings are reproducible: with the default settings the difference is of the order of 1e-4 to 1e-3 mm.
- We cannot say that the results are identical on a different GPU model or a different library version: only another card of the same model was tried, and only for the stick case.
- We cannot say that "reproducible" means "correct": two runs that give the same numbers do not show that the numbers agree with FEBio or with an analytic solution (that is V20, V21 and the various gates).
- We cannot use the wall-clock time of this registration to judge speed (V22).
- We cannot say that gpufe is verified or usable for ranking and verdicts: R04 stays.

## Output
`results/gpufe_verify/v2/v20_window_v07_{T_a,T_b,T_c,F_a,F_b}.json`, `v07_repeat_v07_{T,F,T_default,F_default}.json`, `logs/regrun_*`; audit `results/gpufe_verify/v2/GPUFE_V7_CONCLUSION_AUDIT.md`.
