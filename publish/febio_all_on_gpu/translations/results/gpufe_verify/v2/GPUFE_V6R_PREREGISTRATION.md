<!-- translation of results/gpufe_verify/v2/GPUFE_V6R_PREREGISTRATION.md; source sha256 d6c92339f9a6d96267161b0dc812111feda4fc990f742fa8c13d04cc0930deae -->
# Pre-registration of GPUFE_V6R

Written: 2026-12-23 12:08 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
Plan item V6 (a stopping condition) has been stuck in the static release step: the old anchor rule made every increment start with a residual that does not shrink with the increment. On 2026-12-23, on design p014 (development), rule E (rule C plus `friction_anchor="return_map_law"`) brought all three effects of the release step within 0.03 times the bound. But that is only one development design.
**Question: on designs that gpufe has never computed, are the three effects (repeat run, increment size, tolerance) of the release step (t 2 to 3) with rule E all within the V6 bound, and can the computations be completed?**
Picture: a newly built brake works well on one car on the test track; now take three cars that have never been driven, drive the same road four times with each (twice as it is, once with the pace halved, once with the pace halved and more careful as well), and see how much the stopping positions differ.
Basis: on 2026-12-23 11:3x the PI chose option A (甲) for pending item 83; this is step 3 of it (the registration of the release step). Additional condition (05:30 supplement to item 83): this registration must switch deterministic on.

## Data and construction (fixed in advance)
**Rule for the list of designs** (fixed before any candidate design was solved by gpufe): the group `human_study/al_v2/pilot_mu03r/` of the platform (its parameters are the same as those of the group `pilot_mu03rN` of the development design p014, and differ only in `window_max_ups`, a FEBio window setting; the steps, increments, tolerances and the friction coefficient 0.3 are all the same). Candidates = those in this group whose deck (input file) content (sha256) is not equal to the deck of any design that gpufe has computed (compared against both groups, `pilot_mu03r` and `pilot_mu03rN`; "computed" = the design id appears in any report, log file, lane or registration of gpufe). There are 19 different decks in total. In ascending order of design id, the first three are taken as official designs, and the next two as alternates.
- Official: p051 (sha256 39d981c5…b9c4; the same deck as p075), p060 (f571b2a9…4e1c; the same deck as p072), p065 (39670aa4…894a).
- Alternates (in order, started only if there is still time before the lane deadline): p067 (a5e00177…b3d7), p076 (42c4909d…4623).
- Only checks without solving were done beforehand: the FEBio window computations of the five designs all ended normally (last line of `case.log`); the parameters were compared item by item. There was no gpufe solve at all.
**Deck (input file)**: `<那一組>/<設計>/w_extension/case.feb` (the complete deck that starts from t 0).
**Rule E**: `res_abs=0 cycle_accept=3.1e-5 friction_anchor="return_map_law"`, the rest uses the solver defaults; every computation has `deterministic=true`.
**Five computations for each design** (name = `v6r_reg_<設計>_<腿>`, through `gpufe/verify/regrun.sh`, each name is run only once):
- `base`: computes from t 0 to t 2 (end of insertion), saves the state `snap_t2.pt`, then stops (`stop_at=2`).
- `c1`, `c2`: compute from that state up to t 3, with the increment (0.01) and tolerance of the deck. The settings of the two are exactly the same.
- `fine`: as above, with a list of increments of 0.005 (`time_points`, 199 points).
- `tight`: same as fine, tolerance ÷10 (dtol 1e-4, etol 1e-3).
- At the end, the read-out `v6r_reg_read` (`gpufe/verify/v06r_release_read.py v6r_reg <設計…>`).
**Cards and threads**: GPU 2 (a deterministic computation needs about 22 GB of GPU memory, which does not fit on GPU 0; see the registration of GPUFE_V6W); 2 threads; placeholder `hold_gpufe_v6` in the shared scheduler; the guard program is the same as for V6W.
**Lane**: `gpufe/verify/v06_block_lane.sh r <本檔> v6r_reg <標記資料夾> <期限> 1500 <那一組的路徑> p051 p060 p065 p067 p076`. Each computation is wrapped in `timeout 1500` (25 minutes). Deadline: no new design is started after 3 hours 20 minutes from the start of the work session of item 83 (2026-12-23 15:07); the work session ends at 15:47, a computation still running then is stopped by me, and that design is not counted (不計).
**How an unfinished computation is counted**: stopped by the solver (still not converged after 6 cuts) → the design is "fail (不通過)". Cut off by the time limit, or another error (for example not enough GPU memory) → the design is "not counted".

## Read-out (fixed in advance)
Slip = mean displacement of the record nodes of the cage − mean displacement of the record nodes of the C4 endplate (a vector, in millimetres).
Ratio = |difference of the slip of two computations| ÷ (0.1 % × max(|slip of the reference one|, 0.031 mm)), taking the maximum over the common times within (2, 3].
- Repeat run = c2 against c1. Increment effect = fine against c1. Tolerance effect = fine against tight.
A design "passes (通過)" = all five computations reach the stop time, and all three ratios are ≤ 1.
**Verdict** (the read-out program is the only judge):
- "fail": any counted design has a ratio > 1, or has a computation stopped by the solver.
- "pass": there is no failing design, and the number of passing designs is ≥ 3.
- "cannot be judged (無法判定)": all other cases (fewer than 3 counted designs).
**Mapping to the status of the plan item**: "pass" → the release step of V6 has registered evidence, and V6 stays `OPEN` (there is no rule for the load window yet; and apart from the five gates rule E has not yet run a whole deck on these designs). "fail" → V6 stays `OPEN`, and rule E does not hold in the release step. "cannot be judged" → unchanged.

## Checks of the measure (seven gates)
**V1 Dimension**: the ratio is millimetre ÷ millimetre, dimensionless; the same kind of quantity as the question.
**V2 Null non-degeneracy**: the ratio is not always 0: the old rule read 0.2, 11.2, 1.4 on p014; rule E read 0.03, 0.03, 0.01. All three outcomes of the read-out program have been produced in tests on modified copies of the development report (as it is → the design passes; one leg changed to "not converged" → fail; one leg without an end record → not counted).
**V3 Null shape**: not applicable. The denominator has a lower limit of 0.031 mm.
**V4 Reachability**: on p014 the three ratios are 0.01 to 0.03, so the threshold 1 can be reached.
**V5 Comparability**: the four legs of the same design start from the same t 2 state file; fine and tight use the same list of increments; c1 and fine are compared at times that are integer multiples of 0.01.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: an effect known to be detectable: the increment effect of the old rule, 11.2 times the bound, is 11 times the threshold; rule E on p014 is 0.03 times the threshold.

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- c2 against c1 (identical settings, deterministic on) is expected to be 0; it is itself one of the three ratios, and if it is > 1, that design fails.
- The exit code of every name is recorded in the lane log.
- `dirty_gpufe` in the provenance record will be true (`gpufe/verify/v17g_hold_restart.py` of another work line).
- During the registered computation no file in gpufe/ is changed.
- Difference from development (recorded as it is): the development numbers of p014 came from four computations that each started from t 0, without deterministic; in this one the four legs share one t 2 state, with deterministic on. So the "repeat run" of this one does not include the repeat-run difference of the insertion step.

## Background consistency (whom this prediction must agree with)
- results/gpufe_verify/v2/v06d_release_separation_dev_E_p014.json: consistent. The three ratios on p014 are 0.03, 0.03, 0.01; this one asks the same thing with different designs.
- results/gpufe_verify/v2/v06d_release_separation_dev_p014.json: consistent. The old rule gave 0.2, 11.2, 1.4 in the release step and got stuck with fine increments; if this one reads a large increment effect, it means that the new option did not remove that artefact on the new designs.
- results/gpufe_verify/VERIFICATION.md: consistent. The V6 row states that rule E "has not yet been verified on designs that have not been seen".

## Predictions made in advance (right or wrong, both recorded)
1. All five computations of the three official designs can be completed (confidence seven in ten; the risk is in the insertion step, as among other designs rule E has been computed only on p026, p038, p079).
2. c2 against c1 is 0 (deterministic).
3. The increment effect and the tolerance effect are both < 0.2; verdict "pass" (confidence six in ten).
4. Where it may go wrong: the "interleave" kind of cage material arrangement (p051, p060) has not been touched in development; if the leg with fine increments gets stuck at the tail of the release step (the flaw of the old rule), the design will fail.

## What must not be said
- Do not say that V6 passes: this one covers only the release step.
- Do not extend to the load window, flexion, friction coefficients other than 0.3, or decks outside this group.
- Do not turn "pass" into "rule E can be used as the default": the default is not changed, that is a decision of the PI (item 63).
- Do not say gpufe is verified or can be used for ranking and verdicts; restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v20_window_v6r_reg_<設計>_{base,c1,c2,fine,tight}.json`, `results/gpufe_verify/v2/v06r_release_read_v6r_reg.json`
- Run folders `results/gpufe_verify/v2/runs/v6r_reg_*/`; log files `results/gpufe_verify/v2/logs/v6r_reg_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V6R_CONCLUSION_AUDIT.md`
