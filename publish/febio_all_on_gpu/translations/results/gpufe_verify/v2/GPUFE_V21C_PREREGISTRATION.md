<!-- translation of results/gpufe_verify/v2/GPUFE_V21C_PREREGISTRATION.md; source sha256 b1ec8cb256cc82617c3770041e2bb27287b03c46184080a3eb8ea5579adc1269 -->
# Pre-registration of GPUFE_V21C

Written: 2026-12-13 16:19 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
V21a (friction production input files against FEBio, three held-out windows) did not pass. The gap does not arise inside the window: at the end of the "follower load" step before the window (t 3.0–3.5), the FEBio cage slip is about twice the gpufe slip (0.03–0.09 mm against 0.02–0.05 mm).
During development on the tuning design p014 we saw that the gpufe slip in this step changes with the size of the time increment (increment 0.05 → 0.030 mm; 0.025 → 0.040 mm; 0.01 → 0.120 mm, x component). The reason is that the C3 vertebra bounces a little after it is released at t 3.0, and how high it bounces depends on the increment size.
FEBio uses its own automatic increments in this step (0.003–0.05, 47 in total). So there is only one question to ask:
**when gpufe steps on the FEBio time points in this step, does the slip at t 3.5 match FEBio?**
If it matches: the gap of V21a is caused by "the two sides stepping on different time points", and when V21a is registered again, it must be specified that gpufe steps on the FEBio time points. If it does not match: there is another difference in the follower-load step, and the search must go on.
This is the "quantify the cause" in the plan's V21 rule "a difference outside the band of 5 % counts as a mismatch, unless the cause has been quantified". It is not verification evidence.

## Data and construction (fixed in advance)
- Input file: `human_study/al_v2/physio_fric3/p014/case.feb` (parent run, four steps, ending at t 3.5; friction coefficient 0.35). Reason for choosing it: among the FEBio computations of p014, only this one has both an increment record (`case.log`, 47 converged time points in t 3.0–3.5) and a nodal displacement record at every time point (`cage_nodes.txt`, `C4_endplate_nodes.txt`, `C3pot.txt`).
- It is not a held-out input: it is the same design and the same mesh as the tuning file (`pilot_mu03rN/p014`, friction coefficient 0.3), differing only in the friction coefficient. gpufe has not computed this one.
- FEBio reference values: the record files above. FEBio is not rerun.
- gpufe: commit `b6cc2c6` (the reports of both computations must record this commit). The only uncommitted files inside `gpufe/` are two files that this run does not use: `verify/v17g_hold_restart.py` (changed by another work session) and the untracked `verify/v03_materials.py`; check with `git status --short gpufe` before and after the run. Default options of `newton.NewtonSolver`.
  - **Arm A (control)**: default increments (follower-load step 10 increments, each 0.05). Compute from t 0 to t 3.5, and save a restart at t 3.0. Label `v21c_A`.
  - **Arm B**: `time_points` = the 46 converged time points of FEBio inside (3.0, 3.5) (read from `case.log` by `gpufe/verify/v21c_matched_points.py points`). Continue from the restart of arm A at t 3.0 (the same input file, the same code version, and before t 3.0 the two arms are exactly the same). Label `v21c_B`.
  - Each arm is run only once. GPU 0, 2 CPU threads, time limit 3000 s.
- Known differences: the static steps (t 0–3.0) do not step on the FEBio time points (gpufe uses the nominal increments of the input file); the times in the FEBio log file have only 6 significant digits (difference < 1e-5).

## Read-outs (fixed in advance)
- Slip vector s(t) = mean displacement of all cage nodes − mean displacement of the C4 endplate nodes (mm), the same as R1 of V21a.
- **D = |s_gpufe − s_FEBio| at t 3.5** (used for the verdict). One for each arm: D_A, D_B.
- Tolerance **0.010 mm** (fixed in advance). Source: "below 0.01 mm is not interpreted" of the V21a registration; on the tuning file the difference of the two sides at the end of the static steps (t 2, t 3) is 0.004 mm, so 0.010 mm is above the floor left by the static part. The gap to explain is 0.016–0.047 mm (the differences at t 3.5 of the three V21a inputs and the tuning file).
- For the report (no verdict): the largest |s_gpufe − s_FEBio| over the FEBio time points inside the step; the largest x and z of the C3 reference point (bounce height) against FEBio; the number of increments, the number of halvings and the number of iterations of arm B.

## Ruler verification (seven checks)
**V1 Dimension**: D is a displacement difference (mm), and the question asks whether the slip matches (mm), the same kind of quantity.
**V2 Null not degenerate**: The control is arm A (default increments). The D of arm A must be larger than the tolerance; otherwise there is no gap to explain on this input file, and this run is void.
**V3 Null shape**: There are only two numbers (D_A, D_B), so there is no talk of a distribution. Denominator: the ratios use the tolerance 0.010 mm and D_A as denominators; if D_A is smaller than the tolerance, this run is already void, so a degenerate denominator does not occur.
**V4 Reachability**: 0.010 mm is reachable in principle: at the end of the static steps the two sides differ by 0.004 mm. The threshold is not set by the result of this run.
**V5 Comparability**: The two arms use the same input file, the same code version and the same options, and differ only in the time points of the follower-load step. The other known differences between gpufe and FEBio follow the V21a registration (contact rounding, contact discretization, convergence criterion, and the fact that FEBio accumulates velocity for the rigid body in the static step and gpufe does the same).
**V6 Composite score**: Not applicable (there is no weighted sum).
**V7 Scale contrast**: The known detectable effect = the difference of 0.09 mm in the t 3.5 slip between increment 0.05 and increment 0.01 on the tuning file, and the D_A of arm A. If D_B is between the tolerance and half of D_A, the verdict is "partly explained (部分解釋)"; if it is larger than half of D_A, the verdict is "not explained (沒有解釋)".

## Gates and criteria (if a control fails, the run is void: end early and do not look at the main result)
- Gate 1: the `gpufe/` version passes gate 1, 1b, 1c, 1d, 1e and the p062 tied-file regression (961 iterations unchanged) before the run. Already run: the gate reports of commit `b6cc2c6` and `v22_speed_regress2_p062_tied.json`, all passed.
- Gate 2: both arms reach t 3.5; otherwise "not computable (算不出)".
- Gate 3: arm A has D_A > 0.010 mm; otherwise void (no gap to explain).
- Gate 4: every increment of arm B falls on a FEBio time point (no halving). If there is a halving, arm B did not step on the FEBio time points, and the run is void; report "could not be computed on the FEBio time points (無法照 FEBio 的時間點算完)".
- Verdict:
  - D_B ≤ 0.010 mm → **explained (已解釋)**: the gap before the window comes from the different time points.
  - 0.010 < D_B ≤ 0.5 × D_A → **partly explained**.
  - D_B > 0.5 × D_A → **not explained**: the follower-load step has another difference.
- Each arm is run only once. After the run, the code is not changed to improve the result and run again on the same input.

## Consistency with background (whom this prediction must agree with)
- `results/gpufe_verify/v2/GPUFE_V21A_CONCLUSION_AUDIT.md`: consistent. The fail verdict of V21a does not change with the result of this run; this run only quantifies the cause.
- `results/gpufe_verify/v2/v21a_window_start.json`: consistent. It shows that the gap appears in t 3.0–3.5; this run tests one explanation of it.
- `results/gpufe_verify/v2/v20_window_dev_p014_inc2.json`: open. At increment 0.025, the C3 bounce height (x 0.40, z 0.97) is higher than FEBio (x 0.27, z 0.88), and at increment 0.05 (x 0.25, z 0.86) it is instead close to FEBio; the first increment of FEBio is also 0.05. If arm B does not match, this is the first thing to check.
- `human_study/PI_PENDING_DECISIONS.md` pending item 14 (2026-11-22): consistent. When FEBio itself reduced the time step by a factor of 10 in the cycle window, the read-out differed by 0.022–0.025 mm (stick-slip jitter ±0.02–0.03 mm); so there is precedent that the FEBio slip read-out is sensitive to the time step, but the follower-load step has not been measured.
- `docs/GPUFE_VERIFICATION_PLAN.md` V21: consistent. This run is "quantify the cause", not a pass of any sub-item of V21.
- `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04: consistent. The result of this run does not lift R04.

## Predictions made in advance (right or wrong, both are recorded)
- Probability that arm A has D_A > 0.010 mm: 85 % (on the tuning file the difference under the same conditions is 0.029 mm).
- Probability that arm B has no halving and reaches t 3.5: 70 % (FEBio itself failed once near t 3.16 and then reduced the increment).
- Probability that arm B has D_B ≤ 0.010 mm (explained): 50 %. Reason: the FEBio bounce height is close to the gpufe result at increment 0.05, which supports "the same time points give agreement"; but FEBio uses very small increments after the bounce, and gpufe slips more under small increments, and it is not certain whether this part will agree.

## What must not be said
- Do not say V21a passes, or that any sub-item of V21 passes.
- Do not say gpufe is "verified" or "can be used for ranking or verdicts": R04 stays.
- Do not say "the FEBio slip also changes with the increment" is a measured fact: this run did not run FEBio with a second increment. It can be written only as an inference (推測).
- Do not use the result of this one (a tuning design) as evidence on held-out inputs.
- "Explained" is limited to the slip at the end of the follower-load step (t 3.5); the difference inside the window must be measured separately.
- Do not say which side is more accurate: on this step neither side has converged with respect to the time increment (with gpufe increment 0.0025 the C3 bounce height is 2.4 times that at increment 0.05).

## Output
`results/gpufe_verify/v2/v20_window_v21c_A.json`, `v20_window_v21c_B.json`, `v21c_matched_points.json`, `logs/v21c_*.log` and `.done`, `GPUFE_V21C_CONCLUSION_AUDIT.md`.

## Addendum (2026-12-13 16:23, written while arm A was still in the static step (t 2.5) and neither arm had any read-out)
After the registration commit and before any read-out, we found that "comparability" (V5) missed one item, and we add it as it is:
- The `case.log` of the reference FEBio computation `physio_fric3/p014` (2026-11-03) does not have the line "BIOCAGE patch 7 … stick_memory = 1": it is a FEBio **without the static friction memory** (stock rule: the stick points are reset at every increment, and are known to drift with the number of increments, see section 5 of the plan and V17). The default rule of gpufe **has** the static friction memory (gate 1d). The three FEBio references of V21a (`pilot_mu03rN`) have it on.
- For p014 there is no FEBio parent run that has both an increment record and the static friction memory on (the parent-run log file of `pilot_mu03rN/p014` was not kept).
- Both arms are run as originally registered, once each, and the read-outs and thresholds do not change. The way of reading the verdict changes to:
  - D_B ≤ 0.010 mm → "explained" holds as before (and it means that in this step the difference between the two stick rules is smaller than the tolerance).
  - D_B > 0.010 mm → we can only write "**cannot be attributed (無法歸因)**": the gap may come from solver differences other than the time points, or from the fact that that FEBio run used another stick rule. It must not be written as "gpufe has another difference in the follower-load step".
- The two verdict words "partly explained" and "not explained" are therefore no longer used alone; the read-out program outputs them as before, and the audit reads them according to this addendum.
- To separate "cannot be attributed", we need a FEBio parent run that has the static friction memory on and keeps the increment record (it must run through the platform scheduler, and is listed as a PI option), or a gpufe arm computed again with the stock stick rule (the control rule of gate 1d; whether it is identical item by item to the FEBio stock rule has not been measured, see plan V16). If the latter is to be done, a separate registration is written.
