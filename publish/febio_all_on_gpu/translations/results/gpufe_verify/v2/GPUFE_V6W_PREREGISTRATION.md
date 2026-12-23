<!-- translation of results/gpufe_verify/v2/GPUFE_V6W_PREREGISTRATION.md; source sha256 216e6debd74b3de08559218cc13c0afd4408c01fa71c5c17b178e5c0db08c4f4 -->
# Pre-registration of GPUFE_V6W

Written: 2026-12-23 12:08 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
Plan item V6 (a stopping condition) is stuck in the load window: the tolerance ladder in the early hours of 2026-12-23 read 2.9 to 144 times the bound, but a repeat run of the same setting alone differs by 4.3 to 7.6 times, so the ladder cannot be read. Three possible causes are mixed together: the difference between repeat runs, the path of increments after a cut, and the stopping condition itself.
**Question: in the two dynamic steps of design p014 (t 3 to 4), starting from the same saved state, following the same list of increments, with deterministic switched on, does the tolerance ladder of rule E (÷10 against ÷100) converge to within the V6 bound?**
Picture: walk the same road, with the same paces, several times, and change only "how careful one must be to count as arrived". First confirm that the same way of walking, done twice, gives footprints that overlap completely (the gate), then look at how much two increasingly careful walks differ.
Basis: on 2026-12-23 11:3x the PI chose option A (甲) for pending item 83 (4 hours of GPU, wall-clock time, one work session); this is step 1 of it. This one only decides where step 2 goes and does not move the status of V6 (one design, and it is a design that was used in development).

## Data and construction (fixed in advance)
**Deck (input file)**: platform `human_study/al_v2/pilot_mu03rN/p014/w_extension/case.feb` (sha256 d37ebd14a5a5d833c3ce74f888080481631df8e9ce9e048ce8bfaa78b25f5f56).
**Starting state**: `results/gpufe_verify/v2/runs/dev_v6h_p014_a/snap_t3.pt` (sha256 2b5e4731f1536d401e555fbcbafcf203cacd6ca77f5e25883f1e628a94dc4a82; the state that the development computation `dev_v6h_p014_a` computed up to t 3 with rule E, the original tolerance and without deterministic). Every leg starts from this file.
**Rule E**: `res_abs=0 cycle_accept=3.1e-5 friction_anchor="return_map_law"`, the rest uses the solver defaults.
**List of increments** (the same for every leg): the first increment keeps the size of the deck (t 3 to 3.05), then every 0.0125 up to t 3.5, and every 0.025 from t 3.5 to 4, 56 increments in total. Reason (development launches before the registration, see below): when the first increment is reduced to 0.0125 or less it does not converge; with a list of 0.025 and the original tolerance, t 3.1 and 3.2 were cut.
**Every leg also gets** `max_newton=240` (default 60) and `balance=1`: the iteration limit is relaxed in order to have fewer cuts (the development launch `dev_v6w_probeC` used 120, and at the original tolerance one increment used up to 114 iterations), and the stopping check is unchanged; this is a setting for diagnosis and is not part of rule E.
**Legs** (name = `v6w_reg_<腿>`, through `gpufe/verify/regrun.sh`, each name is run only once):
- `d1`: rule E, original tolerance (dtol 1e-3, etol 1e-2), deterministic on.
- `g`: the settings are exactly the same as d1, and it stops once it has computed up to t 3.15 (`stop_at=3.15`). It is the gate: a repeat run of a deterministic computation must overlap. Only the first 9 increments are run, to save time (one complete leg is estimated at 19 to 32 minutes); this segment is where the swinging is largest and the iterations are most numerous.
- `t10`: same as d1, dtol 1e-4, etol 1e-3. `t100`: dtol 1e-5, etol 1e-4.
- `n1`, `n2`: same as d1, but without deterministic (the two are identical).
- `fn`: same as n1, but keeps the shipped floor of 0.05 N (`res_abs=0` is not given).
- `hn`: same as n1, with the list of increments halved after the first increment (every 0.00625 up to t 3.5, then every 0.0125).
- Read-out `v6w_reg_read` (`gpufe/verify/v06w_window_read.py v6w_reg`).
**Cards and threads**: the deterministic legs are on GPU 2 (measured by the development launches before the registration: this kind of computation needs 22.2 GB of GPU memory; on GPU 0 another account occupies 20 GB, only 20.8 GB is left, and it runs out of memory at launch; GPU 2 has 24 GB left). The four legs without deterministic (`n1`, `n2`, `fn`, `hn`) are on GPU 0 and run at the same time as the GPU 2 lane. Each lane has 2 threads and registers its own placeholder in the shared scheduler (`hold_gpufe_v6`, `hold_gpufe_v6b`; while both run at the same time, all 32 threads of the account are registered). On GPU 2 there is a service of another account (occupying 16.9 GB): a separate guard program is started, and as soon as the GPU memory of that service exceeds 17,400 MiB it stops my computation.
**Lanes**: `gpufe/verify/v06_block_lane.sh w <本檔> v6w_reg <標記資料夾> <期限> 2400 <輸入檔> <起始狀態> d1 g t10 t100` (GPU 2, the read-out waits for the other lane to end) and `… 1800 … n1 n2 fn hn` (GPU 0, `V06_NO_READ=1`). Each computation is wrapped in `timeout` (40 minutes for the GPU 2 legs, 30 minutes for the GPU 0 legs). Deadline: no new leg is started after 2026-12-23 13:15.
**Change of the time allocation (recorded as it is, before any registered computation)**: before the run started I wrote in the resume checkpoint of the platform that "no new leg is opened after 1 hour 15 minutes from the start of the work session (13:02)". The development launches measured that one deterministic leg takes 19 to 32 minutes, and four of them do not fit before 13:02, so I shortened the gate to `g` and changed the deadline to 13:15; the rule that step 3 starts at 13:47 at the latest is unchanged.
**Development launches before the registration** (none of them is a verdict, and their numbers do not enter the conclusion of this one): `dev_v6w_smoke` (GPU 0, out of memory at launch); `dev_v6w_smoke2` (GPU 2, deterministic, first increment of the list 0.0125: still not converged after 6 cuts, residual 0.34 N); `dev_v6w_probeA` (the same list, without deterministic: did not converge either, so deterministic is not the cause); `dev_v6w_probeB` (first increment 0.05, then 0.025, original tolerance: t 3.1 and 3.2 were each cut once, 8 to 42 iterations per increment); `dev_v6w_probeC` (the list of increments of this one plus `max_newton=120`, without deterministic, computed up to t 3.34 and stopped by me: no cut, 4 to 114 iterations per increment).
**Things already seen before the registration** (from the development launches above and the development report of the early hours of today; they are not conclusions of this one): in the step from t 3 to 3.5 the upper vertebra (C3) swings back and forth, and FEBio's own records have this swing too; the amplitude of the swing in gpufe and the slip of this step clearly change with the increment size (slip at t 3.25: 0.0335 mm with increment 0.05, 0.0361 mm with 0.025, 0.0572 mm with 0.0125). So `hn` against `n1` is expected to be far above 1.

## Read-out (fixed in advance)
Slip = mean displacement of the record nodes of the cage − mean displacement of the record nodes of the C4 endplate (a vector, in millimetres).
Ratio = |difference of the slip of two computations| ÷ (0.1 % × max(|slip of the reference one|, 0.031 mm)), taking the maximum over the times common to both on the list. This is the V6 bound.
Range: "whole" = all times on the list; "window" = from the start of the first load window (t 3.5) onwards.
"Clean range": a pair of computations is read only up to the last time on the list before "the first cut in either of the two"; before that, both use the same increments.
**Verdict** (the read-out program is the only judge):
- "cannot be judged (無法判定)": any of d1, g, t10, t100 has no report or did not finish; the gate does not pass (the ratio of g against d1 up to t 3.15 is > 0.01, or one of them was cut before that); t10 against t100 is ≤ 1 in the readable range but was not read up to t 4 (truncated by a cut).
- "fail (不通過)": the gate passes, and the ratio of t10 against t100 in the clean range is > 1 (whole or window).
- "pass (通過)": the gate passes, t10 against t100 is read over the whole segment up to t 4, and the ratio is ≤ 1.
Reported only, not part of the verdict: d1 against t10 (is the original tolerance enough), n1 against n2 and n1 against d1 (difference between repeat runs without deterministic), fn against n1 (the effect of the 0.05 N floor, with n1 against n2 as the noise floor), hn against n1 (the effect of the increment size, with the same noise floor), and for every leg the cuts, the number of iterations, the largest accepted residual and the overall force balance.
**Meaning for step 2** (already written into the resume checkpoint of the platform before the run started): fail → the stopping condition of the dynamic steps is one of the causes, and step 2 is "an option that adds a residual check to the dynamic steps (off by default)"; pass and d1 against t10 > 1 → the tolerance of the deck is too loose in the dynamic steps, and the candidate is the dynamic-step tolerance ÷10; pass and d1 against t10 ≤ 1 → the stopping condition is not the cause of the earlier 2.9 to 144, the cause lies in the path of increments after a cut or in the difference between repeat runs (told apart by n1 against n2 and hn against n1), and the problem of increments belongs to V8.
**Mapping to the status of the plan item**: whatever the verdict is, V6 stays `OPEN`.

## Checks of the measure (seven gates)
**V1 Dimension**: the ratio is millimetre ÷ millimetre, dimensionless; the same kind of quantity as the question (slip difference at the same time against the V6 bound).
**V2 Null non-degeneracy**: the ratio is not always 0: the development ladder read 2.9 to 144, and the repeat runs read 4.3 to 7.6; all three verdicts of the read-out program have been produced in tests on modified copies (two identical ones → gate passes, pass; a planted difference of 2e-4 mm → fail; a planted cut → cannot be judged; g with 1e-6 mm added → gate does not pass; g without an end record → cannot be judged).
**V3 Null shape**: not applicable (this is not a statistical test). The denominator has a lower limit of 0.031 mm and will not degenerate.
**V4 Reachability**: the gate 0.01 can be reached: repeated deterministic computations were identical bit for bit in V7 and in today's anchor check. Whether "pass" can be reached is not known, and that is exactly what is being asked.
**V5 Comparability**: the same starting state file, the same list of increments, the same deck; a pair is compared only within the clean range.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: a difference known to be detectable: the development ladder of 2.9 to 144 times the bound is 3 to 144 times the threshold 1; the gate 0.01 is more than two orders of magnitude smaller than the difference between repeat runs measured in development (4.3 and above).

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- Gate: the ratio of g against d1 up to t 3.15 is ≤ 0.01, and neither of the two has a cut before that. If it does not pass, it is "cannot be judged", and the other numbers are only listed and not interpreted. The gate covers only the first 9 increments: the repeatability after that relies on the property that "a deterministic computation is determined bit for bit" (the registration of V7), and this one does not measure it separately.
- The exit code of every name is recorded in the lane log; a leg cut off by `timeout` counts as not finished.
- `dirty_gpufe` in the provenance record will be true (`gpufe/verify/v17g_hold_restart.py` of another work line).
- During the registered computation no file in gpufe/ is changed.
- The launch preflight (`preflight`) is run by `regrun.sh` on every program, and if it does not pass, the program is not run.

## Background consistency (whom this prediction must agree with)
- results/gpufe_verify/v2/v20_window_dev_v6h_w_t1_p014.json: consistent. The same starting state, original tolerance, without deterministic, automatic increments: 30 increments, 1 cut, accepted residual up to 0.97 N; this one switches to a fixed list.
- results/gpufe_verify/v2/v20_window_dev_v6h_w_t100_p014.json: consistent. That ÷100 run was cut at t 3.075; the list of this one is finer than that, it may still be cut, so there is the "clean range" rule.
- results/gpufe_verify/VERIFICATION.md: consistent. The V6 row states that the ladder of the window cannot tell the cause; this one only answers "whether the ladder converges under fixed increments and repeatable computations".

## Predictions made in advance (right or wrong, both recorded)
1. The gate passes: the ratio of g against d1 is 0 (identical bit for bit). Confidence eight in ten; if it does not pass, the most likely reason is that one of them was cut.
2. At least one of t10 and t100 is cut between t 3.05 and 3.5 (confidence five in ten), in which case t10 against t100 is not read up to t 4.
3. In the readable range, the chance that t10 against t100 is ≤ 1 is about six in ten: in the development computations, at the few time points where the increments were the same, the original tolerance against ÷10 differed by only 0.3 to 1 times the bound. d1 against t10 is around 1.
4. n1 against n2 > 1 (the difference between two runs without deterministic exceeds the bound): confidence seven in ten.
5. fn against n1 is of the same order of magnitude as n1 against n2 (the effect of the floor cannot be told apart).
6. hn against n1 is far above 1 (tens to hundreds of times).

## What must not be said
- Do not say that V6 passes or fails: one design, used in development; this one only decides the next step.
- Do not extend to other designs, the flexion window or other starting states.
- Do not turn "pass" into "the answer of the window converges with respect to the increment size": for the increment size there is only one leg that does not enter the verdict (hn).
- Do not say gpufe is verified or can be used for ranking and verdicts; restriction R04 and the capability labels do not change.
- `max_newton=240` and the fixed list are not shipped settings: the numbers of this one must not be taken as the behaviour of the shipped settings.

## Output
- `results/gpufe_verify/v2/v20_window_v6w_reg_{d1,g,t10,t100,n1,n2,fn,hn}.json`, `results/gpufe_verify/v2/v06w_window_read_v6w_reg.json`
- Run folders `results/gpufe_verify/v2/runs/v6w_reg_*/`; log files `results/gpufe_verify/v2/logs/v6w_reg_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V6W_CONCLUSION_AUDIT.md`
