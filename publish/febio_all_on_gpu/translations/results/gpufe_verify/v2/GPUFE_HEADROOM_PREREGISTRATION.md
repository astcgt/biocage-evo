<!-- translation of results/gpufe_verify/v2/GPUFE_HEADROOM_PREREGISTRATION.md; source sha256 ebcc9ccf890a6a7005a0e5808736603729cae7c020f6f4641028776bb26ebe7e -->
# Pre-registration of GPUFE_HEADROOM

Written: 2026-12-23 14:14 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
The PI's idea of 2026-12-22: use a learned model to give Newton's method a good first iterate. Platform pending item 81, option A (甲) (PI, 2026-12-23 11:3x): do not train a model now; first measure again, on the corrected baseline (rule E), "how much a perfect guess can save at most", with a limit of 0.5 GPU hours.
**Question: with rule E, if the first iterate of every increment is the answer itself, does the number of Newton iterations of the dynamic step fall to half or less (a saving of two times or more)?**
Picture: ask a guide who already knows the destination to lead the way. If even with his lead you cannot save half of the walking, it is not worth paying to train a guide who can only guess roughly.
This one measures the upper limit (the guess is completely correct), not the performance of any real predictor.

## Data and construction (fixed in advance)
**Program**: `gpufe/verify/v06e_stall_probe.py mode=headroom` (the solver is not changed, only hooks are used). For every converged increment it solves again from the same starting point, with the first iterate being respectively: `exact` (the accepted state of the baseline itself), `a099` / `a09` / `a05` (starting point + 99 % / 90 % / 50 % of the accepted increment), `extrap` (linear extrapolation of the previous two accepted states, which does not need to know the answer). The option `variants=[…]` solves only the listed kinds (to save time). The iteration limit the program gives to every first iterate = the number of iterations the baseline used in that increment (at least 4).
**Rule E**: `res_abs=0 cycle_accept=3.1e-5 friction_anchor="return_map_law"`; deterministic is not switched on (what is compared is the number of iterations inside the same process: the baseline and the various first iterates start from the same starting point).
**Dynamic step (enters the verdict), the same computation done twice**: names `headroom_reg_wa` and `headroom_reg_wb`. Deck `pilot_mu03rN/p014/w_extension/case.feb`; starting state `results/gpufe_verify/v2/runs/dev_v6h_p014_a/snap_t3.pt` (sha256 2b5e4731…4a82; that computation ran from the beginning to t 3 with rule E, the increments of the deck and the default `max_newton` of 60); the increments of the deck (0.05); `max_newton=240` (the same as GPUFE_V6W); `t_log=3.0`, `t_to=3.5` (the first dynamic step). `wa` uses `variants=["exact","a09","extrap"]`, `wb` uses only `variants=["exact"]` (the verdict needs only `exact`; in this way the two together fit within the limit).
Why twice: GPUFE_V6W measured that in this step two identical computations (without deterministic) differ much in the number of iterations (1302 and 815), and the saving of 2.0 on the old baseline falls exactly on the threshold. If it is done only once, the verdict is like tossing a coin.
**Release step (reported only)**: name `headroom_reg_rel`. Deck `pilot_mu03r/p065/w_extension/case.feb`; starting state `results/gpufe_verify/v2/runs/v6r_reg_p065_base/snap_t2.pt` (the t 2 state left by the registered computation of GPUFE_V6R, rule E + deterministic); the increments of the deck (0.01); `t_log=2.0`, `t_to=2.1` (10 increments); all five first iterates are done; default `max_newton`.
**Read-out**: name `headroom_reg_read`, `gpufe/verify/v06i_headroom_read.py headroom_reg headroom_reg_wa headroom_reg_wb headroom_reg_rel`.
**Card, limit, order**: GPU 0, 2 threads, placeholder `hold_gpufe_v6`, one computation at a time. Order `wa` → `wb` → `rel`. Each computation is wrapped in `timeout`: `wa` 840 seconds, `wb` 540 seconds, `rel` 180 seconds, 1560 seconds in total; together with the stand-in pass before the registration (see below), the whole of item 81 (2) does not exceed 0.5 GPU hours (1800 seconds). Through `gpufe/verify/regrun.sh`, each name is run only once. It starts only after the GPU 2 lane of GPUFE_V6R has ended.
**Stand-in pass (finished before the registration, does not enter the verdict)**: development name `dev_headroom_standin`, 14:12 to 14:13, GPU 0, used 38 seconds (counted into the 0.5 hours; 1762 seconds remain, and the limits of the three registered computations total 1560 seconds). The release step of design p014 (starting state `runs/dev_v6h_fine_p014/snap_t2.pt`, `t_log=2.0`, `t_to=2.03`, 3 increments, rule E, `variants=["exact","extrap"]`). It is not within the two verdict ranges (the dynamic step is another step, and the release step is another design). Three things were confirmed: the new option `variants` works; the report file name is `stall_probe_<名字>.json`, `stop = finished`; the whole process (model building + 3 increments, 37 iterations in total) takes 30 seconds.
One thing seen in the stand-in pass that affects the interpretation: in the first increment (t 2.01, 10 iterations for the baseline) `exact` did not converge within the limit of 10 (the contact state differs from the baseline at 2 and the stick-slip state at 4 nodes); in the other two increments `exact` uses 2 and 3 iterations (baseline 4). That is, "taking the accepted answer as the starting point" does not guarantee that the stop rule accepts it at once. The way the number is computed (a non-converged one is counted with the number of iterations of the baseline) was written in the read-out program before this was seen, and was not changed because of it.
**Source of the times**: the registered computations of GPUFE_V6W, on the same card and also without deterministic, took about 0.54 to 0.60 seconds per iteration; `dev_v6h_p014_a` used about 300 iterations from t 3 to 3.5 (22 increments, with cuts). `wa` is at most 4 times the baseline (about 1200 iterations, about 700 seconds), `wb` at most 2 times. A computation cut off by `timeout` counts as not finished.

## Read-out (fixed in advance)
Saving (for one kind of first iterate) = total iterations of the baseline ÷ total "counted iterations" of that first iterate, over all increments that have that kind of first iterate.
- The first iterate converges within the limit: the iterations it used are counted.
- The first iterate does not converge within the limit (or errors): the iterations of the baseline are counted (its cost is at least this much). So the saving cannot be less than 1, and it is an estimate on the high side (an upper limit).
- The attempts in which the baseline did not converge and the increment was cut are not in the total (the program solves again only for converged increments); the read-out lists the number of such attempts and their iterations. When there are cuts, the "10 increments" become more, and the saving is no longer a strict upper limit; the audit must write this as it is.
**Verdict** (the read-out program is the only judge):
- "cannot be judged (無法判定)": the report of `wa` or `wb` is missing or did not finish; or one of them has fewer than 5 counted `exact` increments; or the two fall on different sides of 2.
- "pass (通過)": the `exact` saving of both is ≥ 2. Meaning: a perfect guess saves at least half in the first dynamic step, and it is worth proposing a small trial with a limit (try first predictions that need no training).
- "not passed (不通過)": both are < 2. Meaning: in this step, under this stop rule, even the upper limit does not save half.
Reported only: `a09`, `extrap` (`wa`); all numbers of the release step; the difference between the states the various first iterates converge to and the baseline; the residual when the baseline was accepted.
**Effect on plan items**: none. This is not one of the 23 verification items.

## Checks of the measure (seven gates)
**V1 Dimension**: iterations ÷ iterations, dimensionless; the same kind of quantity as the question.
**V2 Null non-degeneracy**: the saving is not always 1: in the early hours of today, 2.0 for the dynamic step and 4.5 for the release step were measured on the old baseline (the baseline of that time contained the spurious perturbation of the anchor, and the numbers are not quoted as conclusions). The read-out program was tried on those two old reports: report present → a verdict is given; report missing → cannot be judged.
**V3 Null shape**: not applicable. The denominator is a total number of iterations, at least the number of counted increments (≥ 5).
**V4 Reachability**: 2 times can be reached (it was 2.0 on the old baseline). It is exactly on the threshold, so the verdict needs both runs on the same side.
**V5 Comparability**: the baseline and every first iterate start from the same starting point of the increment (the anchor, velocity and rigid reference are all the same) and use the same stop rule.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: known controls: `a05` (only half of the guess is right) was 1.4 on the old baseline, `exact` was 2.0; the threshold 2 falls within the range between the two that can be told apart.

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- The state that the `exact` run converges to should agree with the accepted state of the baseline (the read-out lists the largest difference; it is not 0, because there is still a residual when the baseline is accepted). This difference is only reported.
- The exit codes of the three names are recorded in the log file; one cut off by `timeout` counts as not finished.
- `dirty_gpufe` in the provenance record will be true (`gpufe/verify/v17g_hold_restart.py` of another work line).
- Known before the registration (the registered computation of GPUFE_V6R, read out today at 14:10): in the release step of p065 under rule E + deterministic, the repeat difference is 0 and the tolerance effect is close to 0, but halving the increment changes the slip by up to 50 times the bound. This one measures the number of iterations and is not affected by this; the numbers of the release step are only reported.
- Known before the registration and affecting the interpretation (the registered computation of GPUFE_V6W): in the first dynamic step, two identical computations without deterministic differ by more than 7 times the bound; when the baseline is accepted the residual can reach 0.5 to 1 N. So this one compares only the number of iterations "inside the same process", not the states of the two computations.

## Background consistency (whom this prediction must agree with)
- results/gpufe_verify/v2/GPUFE_V6W_CONCLUSION_AUDIT.md: consistent. That one measured 4 to 240 iterations per increment in the first dynamic step; this one measures, in the same step, "how much can be saved if the guess is right".
- results/gpufe_verify/v2/v06d_release_separation_dev_E_p014.json: consistent. The release step of rule E takes about 4 iterations per increment, close to the lower limit of Newton's method, so the release step is expected not to save two times.
- results/gpufe_verify/VERIFICATION.md: consistent. The V6 row states that the stop rule of the dynamic step has not been decided yet; this one does not change it.

## Predictions made in advance (right or wrong, both recorded)
1. The `exact` saving of the dynamic step is between 1.5 and 3 in both runs; I put the chance that the two fall on the same side of 2 at six in ten, and I have no confidence whether it passes 2.
2. `a09` (nine tenths of the guess right) is below 1.5 in the dynamic step.
3. In the dynamic step, `extrap` does not converge within the limit in more than half of the increments (saving below 1.2).
4. The `exact` saving of the release step is between 1.5 and 4; the baseline takes 3 to 5 iterations per increment.
5. The baseline of the dynamic step has at least one cut.

## What must not be said
- Do not say "a learned model can save N times": `exact` is an upper limit, and no real predictor was tested.
- Do not extend to other designs, other steps, or costs other than the number of iterations (the time of each iteration, the cost of the predictor itself).
- "Not passed" must not be stated as "a good guess is of no use": in this step the baseline is often accepted by the cycle rule (residual 0.5 to 1 N), and that accepted state is not a strictly converged point; having to take some more steps when starting from it is caused by this stop rule. "Not passed" holds only for "this step, rule E".
- Two computations can only describe the repeatability of this one design (p014) and this step; they are not an error range.
- "Pass" is not a decision to do training: it only means that it is worth proposing a small trial with a limit, and whether to do it is the PI's decision.
- Do not say gpufe is verified or can be used for ranking and verdicts; restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/stall_probe_headroom_reg_wa.json`, `results/gpufe_verify/v2/stall_probe_headroom_reg_wb.json`, `results/gpufe_verify/v2/stall_probe_headroom_reg_rel.json`, `results/gpufe_verify/v2/v06i_headroom_read_headroom_reg.json`
- Log files `results/gpufe_verify/v2/logs/headroom_reg_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_HEADROOM_CONCLUSION_AUDIT.md`
