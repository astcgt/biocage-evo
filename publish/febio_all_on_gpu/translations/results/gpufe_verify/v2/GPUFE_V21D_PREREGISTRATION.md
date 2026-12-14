<!-- translation of results/gpufe_verify/v2/GPUFE_V21D_PREREGISTRATION.md; source sha256 779481d48d807d8448dd87dc0f27e4d2567aa4d94d83ecbf8740dc6f8fc2bb3b -->
# Pre-registration of GPUFE_V21D

Written: 2026-12-13 16:41 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
V21a (gpufe against FEBio, cage slip on real friction production input files) did not pass the first time: the difference at the end of the window was within 5 %, but the largest difference inside the window exceeded it for two inputs. The gap already appears in the follower-load step (t 3.0–3.5) before the window.
Later, on the tuning design p014, we saw (none of it is evidence): when gpufe steps on the FEBio time points in the two dynamic steps (follower load, window), the difference at t 3.5 falls from 0.023 to 0.004 mm (V21C, void according to its registration, only descriptive numbers); the largest difference over the whole window falls from 0.024 to 0.013 mm, and the largest difference of the C3 x position falls from 9.1 % to 3.9 % (development result `v20_window_dev_p014_mp.json`).
So we ask the same question again and change only one condition: **when gpufe steps on the FEBio time points in the dynamic steps, how much does the cage slip of the same input file differ from FEBio?**
This is the second attempt of V21a, with three new held-out windows. It answers "do the two solvers agree on the same time points", not "which set of time points is right".

## Data and construction (fixed in advance)
- Held-out inputs (gpufe never computed them; only the file-reader audit ran on them, and that step does not read any result):
  1. `human_study/al_v2/pilot_mu03rN/p093/w_flexion/case.feb`
  2. `human_study/al_v2/pilot_mu03rN/p105/w_extension/case.feb`
  3. `human_study/al_v2/pilot_mu03rN/p110/w_flexion/case.feb`
  How they were chosen: among the designs in `pilot_mu03rN` whose FEBio window ended normally and that gpufe never computed, take the three with the smallest numbers (p093, p105, p110). p093 has only a flexion window. For p105 take extension and for p110 take flexion, so that this time there are two flexion windows and one extension window (V21a had two extension and one flexion, and the one that failed was flexion). We did not pick the easy ones by the FEBio increment count: p110 flexion is a window where FEBio used 376 increments.
- FEBio reference values: `C3pot.txt`, `cage_nodes.txt`, `C4_endplate_nodes.txt` written by FEBio in each window folder. FEBio is not rerun.
- FEBio time points: for the parent run, in `pilot_mu03/p093_gpu0/case.log`, `pilot_mu03/p105_gpu0/case.log`, `pilot_mu03/p110_gpu2/case.log` (the restart file that the window continues from has the same sha256 as the restart files of these three folders); for the window, in the `case.log` of each window folder. `gpufe/verify/febio_time_points.py` reads the converged time points inside the dynamic steps: 189, 69, 415 (parent run 78, 44, 39; window 111, 25, 376).
- gpufe: `gpufe/` at commit `a27e693` (check before and after the run with `git diff --name-only a27e693 HEAD -- gpufe` and `git status --short gpufe`; the only uncommitted files are `verify/v17g_hold_restart.py` and the untracked `verify/v03_materials.py`, which this run does not use). Default options of `newton.NewtonSolver`, with only `time_points` = the time points above added. The static steps (t 0–3.0) use the nominal increments of the input file. Each input is run **only once**, from t 0 to t 4.0. Program `gpufe/verify/v20_window.py`, labels `v21d_p093_flex`, `v21d_p105_ext`, `v21d_p110_flex`, GPU 0, 2 CPU threads, time limit 3000 s for each.
- Rule for halving (the lesson of V21C, fixed in advance): when an increment does not converge, gpufe halves it as usual, so extra intermediate time points appear; gpufe still steps on every FEBio time point. The number of extra points is reported per input, and **the run is not made void by this**.

## Read-outs (fixed in advance)
Exactly the same as V21a.
- **R1 slip vector** (used for the verdict): s(t) = mean displacement of all cage nodes − mean displacement of the C4 endplate nodes (mm). The gpufe history is linearly interpolated to every FEBio output time.
  - R1-end: |s_gpufe − s_FEBio| at the last FEBio output time of the window.
  - R1-whole: the largest |s_gpufe − s_FEBio| over all FEBio output times in the window.
  - Tolerance L = max(5 % × |s_FEBio(end)|, 0.02 mm).
- **R2 free motion of the C3 vertebra** (with a separate verdict): the difference of the x and z positions of the C3 reference point at every FEBio output time, divided by the largest absolute value of that component in the window; tolerance 5 %.
- **Completion**: the run reaches t 4.0, and every increment converges by the stop condition.

## Ruler verification (seven checks)
**V1 Dimension**: R1 is a displacement difference (mm), and the question asks how much the slip differs (mm), the same kind of quantity. R2 is a position difference divided by a position, dimensionless.
**V2 Null not degenerate**: The control is the FEBio results of three different designs and loads, not a constant.
**V3 Null shape**: There are only three, so there is no talk of a distribution. For the input whose FEBio end slip is smaller than 0.4 mm, only mm is reported and no percentage (the 0.02 mm floor of the tolerance takes effect then).
**V4 Reachability**: The development result on the tuning file with FEBio time points is R1-end 0.0028 mm, R1-whole 0.0135 mm (tolerance 0.0415 mm), and x of R2 3.9 %; the threshold is reachable in principle. The threshold follows the plan (PI tolerance 5 %), is the same as in V21a, and was not changed because of the result of V21a.
**V5 Comparability**: Both sides read the same input file and step on the same time points in the dynamic steps. Six items are still different, and all must be written in the report: (1) the FEBio window continues from the restart file of its own parent run, and gpufe computes from the start; (2) **the FEBio parent run does not have the static friction memory on (stock stick rule), the window has it on; gpufe has the memory throughout**; (3) the contact rounding of 0.005 mm in the gpufe static step is not the pure penalty of FEBio; (4) the contact discretization is different (the normal force of the block test differs by 3 %); (5) the convergence criteria are different (FEBio looks only at displacement and energy, gpufe additionally has a residual floor of 0.05 N); (6) when gpufe halves, it steps on extra intermediate points; the times in the FEBio log file have only 6 significant digits.
**V6 Composite score**: Not applicable (there is no weighted sum).
**V7 Scale contrast**: The known detectable difference = 0.01 mm (set by the V21a registration). Another scale is the R1-whole of V21a with default increments: 0.036–0.092 mm (4.2–6.9 % of the end slip). If the difference of R1 is smaller than 0.01 mm, it is not interpreted as one side being more accurate.

## Gates and criteria (if a control fails, the run is void: end early and do not look at the main result)
- Gate 1: the file-reader audit has 0 defects and 0 unknowns on the three held-out inputs (already run: `v01_reader_audit_dev_holdout2.json`, passed).
- Gate 2: control rows. The low-load narrow-rounding row of gate 1c passes, and its wide-rounding control row fails; the three negative controls of gate 1e all fail the threshold; the p062 tied-file regression has 961 iterations (already run at b6cc2c6; the solver files of `gpufe/` did not change up to a27e693). If any one is the other way round, this run is void.
- Verdict for each input: if it did not reach t 4.0 → that input is "not computable". If it finished and both R1-end and R1-whole are ≤ L → R1 is met.
- Overall verdict (the same as V21a):
  - All three R1 met, and all R2 ≤ 5 % → **pass (通過)** (only for the sub-item "agrees with FEBio when stepping on the FEBio time points").
  - All three R1 met, but some R2 > 5 % → **grey zone (灰區)**.
  - Any R1 not met or not computable → **fail (不通過)**.
- The held-out inputs are run only once. If the code is changed after the run to improve the result, these three are no longer held out.

## Consistency with background (whom this prediction must agree with)
- `results/gpufe_verify/v2/GPUFE_V21A_CONCLUSION_AUDIT.md`: consistent. The record that V21a failed the first time (default increments) does not change; this run is a second attempt under a different condition.
- `results/gpufe_verify/v2/GPUFE_V21C_CONCLUSION_AUDIT.md`: consistent. V21C is void, and its numbers are only a development clue; the halving rule of this run was written in advance according to its lesson.
- `results/gpufe_verify/v2/v20_window_dev_p014_mp.json`: consistent. The development result on the tuning file is the basis of the prediction, not evidence.
- `docs/GPUFE_VERIFICATION_PLAN.md` V21 and section 5: open. The plan records that the FEBio translation itself changes with the number of increments (measured on two designs), so "agreement on the same time points" only says that two solvers solving the same set of discrete equations give close results, and does not say that this result has converged with respect to the time increment. The sub-item "increment convergence ≤ 2 %" of V21 is still owed, and with the current development results it will probably not pass.
- `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04: consistent. The result of this run does not lift R04.
- `results/gpufe_verify/gate1c/gate1c_report.json`: open. The normal force of the block test is 3 % higher than FEBio, and the cause is not quantified.

## Predictions made in advance (right or wrong, both are recorded)
- Probability that all three reach t 4.0: 65 % (p110 flexion has 376 window time points, with a smallest interval of 0.0005; the time limit or non-convergence are both possible).
- Probability that R1 is met for each one that finishes: 75 %.
- Probability that at least one x of R2 exceeds 5 %: 60 % (3.9 % on the tuning file, not far from the threshold). The most likely overall verdict is "grey zone".

## What must not be said
- Do not say gpufe is "verified" or "can be used for ranking or verdicts": R04 stays, and V1–V23 have not all passed yet.
- Do not say that a pass of this run is a pass of V21: increment convergence, penalty sensitivity and the friction coefficient sweep are still owed.
- Do not say "gpufe also agrees with FEBio with its own increments": V21a already measured a disagreement. The conclusion of this run holds only under the condition of stepping on the FEBio time points.
- Do not say the result has converged with respect to the time increment, and do not say which side is more accurate.
- Do not report a speed ratio.
- For designs where the FEBio slip is smaller than 0.4 mm, do not report a percentage, only mm.
- Do not use the numbers of the tuning file p014 as verification evidence.

## Output
`results/gpufe_verify/v2/v20_window_v21d_p093_flex.json`, `v20_window_v21d_p105_ext.json`, `v20_window_v21d_p110_flex.json`, `logs/v21d_*.log` and `.done`, `GPUFE_V21D_CONCLUSION_AUDIT.md`.
