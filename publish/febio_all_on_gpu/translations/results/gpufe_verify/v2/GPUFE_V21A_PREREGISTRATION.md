<!-- translation of results/gpufe_verify/v2/GPUFE_V21A_PREREGISTRATION.md; source sha256 d784ee3df5196ad091f9aa602d1380f4c9b68086e9c211550b5e3ec761698368 -->
# Pre-registration of GPUFE_V21A

Written: 2026-12-13 15:11 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
Today gpufe (our own GPU implicit solver) can for the first time compute a real friction production input file from t 0 to t 4.0 (distraction, insertion, release, follower load, extension or flexion window).
There is only one question to answer: **for the same input file, how much does the cage slip computed by gpufe differ from the one computed by FEBio?**
This is the "compare with FEBio" sub-item of V21 "friction cage" in the verification plan, so it is called V21a. The other sub-items of V21 (increment convergence, penalty sensitivity, friction coefficient sweep) are not part of this run.
Slip-out is the first-priority endpoint of the platform (PI 2026-12-13), so the slip is compared first.

## Data and construction (fixed in advance)
- Tuning input (does not count as held out): `human_study/al_v2/pilot_mu03rN/p014/w_extension/case.feb`. All the debugging of today was done on this one, and the rule of the contact rounding width (0.005 mm in the static step, 1e-5 mm in the dynamic step) was also set on this one. Its result is reported only as a "development result", not as verification evidence.
- Held-out inputs (gpufe never computed them; only the V1 file-reader audit ran on them, and that step does not read any result):
  1. `pilot_mu03rN/p038/w_extension/case.feb`
  2. `pilot_mu03rN/p038/w_flexion/case.feb`
  3. `pilot_mu03rN/p026/w_extension/case.feb`
  Reason for choosing these three: p038 is another design and has both an extension and a flexion window (flexion is a load direction that gpufe has never touched); p026 is a third design. FEBio ended normally on all three (41, 114, 39 increments).
- FEBio reference values: `C3pot.txt`, `cage_nodes.txt`, `C4_endplate_nodes.txt` written by FEBio itself in each window folder (computed by `restart.feb` continuing from `../case.dmp`, with the static friction memory on). FEBio is not rerun.
- gpufe: commit `64e776b`, the default options of `newton.NewtonSolver`, with no separate options for any of the inputs. Each held-out input is run **only once**, from t 0 to t 4.0. Program `gpufe/verify/v20_window.py`, labels `v21a_p038_ext`, `v21a_p038_flex`, `v21a_p026_ext`, GPU 0, 2 CPU threads, time limit 3000 s for each.
- Known difference: the FEBio window continues from its own earlier result, and gpufe computes from the start by itself, so the state at the start of the window is not exactly the same to begin with. What is compared is "the result of each own complete process".

## Read-outs (fixed in advance)
- **R1 slip vector** (used for the verdict): s(t) = mean displacement of all cage nodes − mean displacement of the C4 endplate nodes (three components, mm). The gpufe history is linearly interpolated to every FEBio output time.
  - R1-end: |s_gpufe − s_FEBio| at the last FEBio output time of the window.
  - R1-whole: the largest |s_gpufe − s_FEBio| over all FEBio output times in the window.
  - Tolerance L = max(5 % × |s_FEBio(end)|, 0.02 mm). 5 % is the PI tolerance of the plan. 0.02 mm is a floor, used for designs in which FEBio hardly slips: when the denominator is too small the percentage has no meaning, and the absolute difference is used instead. 0.02 mm is one tenth of the cage mesh edge length of 0.2 mm, and far smaller than any meaningful slip-out distance.
- **R2 free motion of the C3 vertebra** (for the report, with a separate verdict): the difference of the x and z positions of the C3 reference point at every FEBio output time, divided by the largest absolute value of that component in the window; tolerance 5 %. The prescribed rotation (thy) is not compared: it is an input, and comparing it would always pass.
- **Completion**: the run reaches t 4.0, and every increment converges by the stop condition.

## Ruler verification (seven checks)
**V1 Dimension**: R1 is a displacement difference (mm), and the question asks how much the slip differs (mm), the same kind of quantity. R2 is a position difference divided by a position, dimensionless, and asks whether the motion paths look alike.
**V2 Null not degenerate**: The control is the FEBio results of three different designs / loads, not a constant. On the tuning file, the end slip of FEBio is 0.831 mm.
**V3 Null shape**: There are only three, so there is no talk of a distribution. The case of a degenerate denominator (FEBio slip very small) is handled by the 0.02 mm floor, and in that case only the absolute difference is reported, not a percentage.
**V4 Reachability**: The development result on the tuning file is R1-end 0.0045 mm (0.54 %), R1-whole 0.024 mm (2.9 % of the end slip), with tolerance 0.0415 mm, so the threshold is reachable in principle. The 5 % threshold comes from the plan (PI tolerance), not from the result of this run.
**V5 Comparability**: Both sides read the same input file. There are four differences, and all must be written in the report: (1) FEBio continues from its own restart file, and gpufe computes from the start; (2) the contact rounding of 0.005 mm in the gpufe static step is not the pure penalty of FEBio (in the low-load block test the normal force differs by 209 %, see the control row of gate 1c); (3) the contact discretization is different (node-to-triangle / integration on the face, the normal force of the block test differs by 3 %); (4) FEBio convergence looks only at displacement and energy (rtol 0), and gpufe additionally has an absolute residual floor of 0.05 N.
**V6 Composite score**: Not applicable (there is no weighted sum).
**V7 Scale contrast**: The known detectable difference = the difference between the two rounding-width procedures on the tuning file: end slip vector 0.0096 mm against 0.0045 mm (both against FEBio). If the difference of R1 is smaller than 0.01 mm, it is not interpreted as one side being more accurate.

## Gates and criteria (if a control fails, the run is void: end early and do not look at the main result)
- Gate 1: the V1 file-reader audit has 0 defects and 0 unknowns on the three held-out inputs (already run: `v01_reader_audit_dev_holdout.json`, passed).
- Gate 2: control rows. The low-load narrow-rounding row of gate 1c passes, and its wide-rounding control row fails; the three negative controls of gate 1e all fail the threshold. If any one is the other way round, this run is void.
- Verdict for each input: if it did not reach t 4.0 → that input is "not computable (算不出)". If it finished and both R1-end and R1-whole are ≤ L → R1 is met.
- Overall verdict:
  - All three R1 met, and all R2 ≤ 5 % → **pass (通過)** (only for this V21a sub-item).
  - All three R1 met, but some R2 > 5 % → **grey zone (灰區)**: the slip matches, but the C3 translation path does not; according to the plan, V21 does not count as passed until the cause is quantified.
  - Any R1 not met or not computable → **fail (不通過)**.
- The held-out inputs are run only once. If the code is changed after the run to improve the result, these three are no longer held out, and others must be chosen.

## Consistency with background (whom this prediction must agree with)
- `docs/GPUFE_VERIFICATION_PLAN.md` V21: consistent. The 5 % threshold follows the plan; this run does only the "compare with FEBio" sub-item, and the other sub-items stay owed as before.
- `results/gpufe_verify/v2/v20_window_dev_p014_full1.json`: consistent. The development result on the tuning file (0.54 %) is the basis of the prediction, not evidence.
- `results/gpufe_verify/gate1c/gate1c_report.json`: open. The normal force of the block test is 3 % higher than FEBio (independent of load), and the cause is not quantified; if the slip difference of the held-out inputs comes close to 5 %, this is the first thing to check.
- `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04 (gpufe must not be used for ranking or verdicts): consistent. The result of this run does not lift R04.
- `results/gpufe_verify/v2/GPUFE_V22_CONCLUSION_AUDIT.md`: consistent. V22 measures the speed on a tied file, and this run measures the slip on a friction file; neither replaces the other.

## Predictions made in advance (right or wrong, both are recorded)
- Probability that all three reach t 4.0: 60 % (the flexion window was never tried; FEBio used 114 increments in flexion, which is harder than extension).
- Probability that R1 is met for each one that finishes: 75 %.
- Probability that the x component of R2 exceeds 5 %: 70 % (on the tuning file x differs by 9 % at the start of the window and 3 % at the end). So the most likely overall verdict is "grey zone".

## What must not be said
- Do not say gpufe is "verified" or "can be used for ranking or verdicts": R04 stays, and V1–V23 have not all passed yet.
- Do not say that a pass of V21a is a pass of V21.
- Do not use the 0.54 % of the tuning file p014 as verification evidence.
- Do not report a speed ratio: the time of FEBio is only the window (continued from a restart file), and the time of gpufe is the whole process; the two are not the same thing.
- For designs where the FEBio slip is smaller than 0.4 mm, do not report a percentage, only mm.
- Do not say gpufe is more or less accurate than FEBio: this run measures only the difference between the two.

## Output
`results/gpufe_verify/v2/v20_window_v21a_p038_ext.json`, `v20_window_v21a_p038_flex.json`, `v20_window_v21a_p026_ext.json`, `logs/v21a_*.log` and `.done`, `GPUFE_V21A_CONCLUSION_AUDIT.md`.
