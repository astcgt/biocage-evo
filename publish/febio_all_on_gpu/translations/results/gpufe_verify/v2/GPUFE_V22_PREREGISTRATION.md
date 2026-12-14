<!-- translation of results/gpufe_verify/v2/GPUFE_V22_PREREGISTRATION.md; source sha256 998c0e27b4d812f5d63b04b9c3f7d07a10f4ff4ef5246275dc1d1ebd77410eae -->
# Pre-registration of GPUFE_V22

Written: 2026-12-13 11:44 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
gpufe (our own GPU solver, Newton's method plus cuDSS) did not pass the V22 stop-loss gate on 2026-11-05: on the full tied run p062, FEBio + cuDSS finished in 844 s, and gpufe stopped at t 9.05 after 2164 s. The PI instructed on 2026-12-13 to finish the solver. The first question to answer is still the same one: on the same input, is the rewritten gpufe more than 5 times faster than FEBio + cuDSS, and does it run to the end? The threshold follows V22 of `docs/GPUFE_VERIFICATION_PLAN.md` (≥ 5 times, and a completion rate not lower than FEBio), and is not changed.

## Data and construction (fixed in advance)
- Development input: `human_study/al_v2/physio_fix/p062_gpu2/case.feb` (sha256 e6dfada1…, the same as on 11-05). FEBio + cuDSS record: 844.6 s, 4 cores, ended normally, t 9.5, 1430 iterations.
- Held-out input (not run with gpufe during development, measured only once at the end): `physio_fix/p063_gpu3/case.feb`. FEBio record 871.3 s, ended normally, t 9.5.
- Side input: `physio_fix/p014_gpu1/case.feb` (FEBio stopped at t 4.95, 1118 s). We only record how far gpufe gets; it does not enter the threshold.
- gpufe: one commit, one set of solver options (the default values of `newton.NewtonSolver`, not set separately for this question), one GPU, at most 2 CPU threads. Measuring program `gpufe/verify/v22_speed.py`.
- The input is the same FEBio file read by gpufe; the V1 file-reader audit must have 0 defects on this file, otherwise the two sides do not solve the same problem, and the speed ratio does not count.

## Read-outs (fixed in advance)
- Speed ratio = wall-clock time recorded by FEBio ÷ wall-clock time of gpufe (including file reading and model building).
- Completion = reaching t 9.5, with every increment converged by the frozen stop condition and no skipped increment.
- Agreement of the solution (a validity gate, not V20): the six displacement / rotation components of the C3 rigid body, the difference at every FEBio output time, divided by the largest absolute value of that component over the whole run.

## Ruler verification (seven checks)
**V1 Dimension**: The read-outs are a ratio of wall-clock seconds and "whether t 9.5 is reached". The question asks about the waiting time and the completion rate of each design, the same kind of quantity.
**V2 Null not degenerate**: The control is the recorded times of FEBio (844.6, 871.3 s), two different designs, not a constant; the variation of the time of a rerun of the same input is about ±10 % in this project's records (larger when the GPU is shared).
**V3 Null shape**: There are only two inputs, so there is no talk of a distribution. The denominator is the gpufe time, and a run that stopped early does not give a speed ratio (we do not use the time of a half-finished run as a denominator).
**V4 Reachability**: On 11-05 each iteration took 0.73 s and there were 1686; 5 times needs the whole run ≤ 169 s, that is ≤ 0.10 s per iteration when the iteration count is unchanged. The costs other than the matrix factorization (residual 0.009 s) are far below this, so the threshold is reachable in principle, but it needs a large reduction in the number of factorizations or in the factorization cost. The threshold was set by the plan of 11-05, not by the result of this run.
**V5 Comparability**: The FEBio record was measured on 10-26 on GPU 2 with 4 cores; gpufe runs on another card, on another day, with 6 FEBio jobs running on the account. The load on the two sides is different, and this must be said in the report; a difference within ±20 % is not taken as a win or a loss.
**V6 Composite score**: Not applicable (there is no weighted sum).
**V7 Scale contrast**: The known detectable difference = ±10–20 % of a rerun of the same input. When the speed ratio falls between 4 and 6, write "near the threshold", and do not write pass or fail.

## Gates and criteria (if a control fails, the run is void: end early and do not look at the main result)
- Gate 1: the V1 file-reader audit has 0 defects on the p062 tied file. If it fails, no speed ratio is reported.
- Gate 2: the largest difference of the agreement of the solution is ≤ 5 % (PI tolerance). If it fails, report "speed measured, but the solutions do not agree", and V22 does not count as passed.
- Criterion: p062 and the held-out p063 both complete, and both speed ratios are ≥ 5 (if between 4 and 6, write "near the threshold") → V22 is passed. Either one not completing → fail. Completing but with a speed ratio < 4 → fail.
- Repeated runs on p062 during development are engineering debugging and do not count as a conclusion; p063 is run only once, and the code of that moment is committed before the run.

## Consistency with background (whom this prediction must agree with)
- `results/gpufe_verify/v2/v22_speed_p062_tied.json`: consistent. The old result was 0.39 times and stopped early; the new result must explain where the difference lies (number of factorizations, cost of each factorization, discarded increments).
- `docs/GPUFE_VERIFICATION_PLAN.md` V22: consistent. The threshold and the input are the same; the held-out input and the agreement gate are added, and so it is only stricter.
- `human_study/DECISIONS.md` 2026-11-06 23:42 item 3 (gpufe is paused until the FEBio gold standard is finished): open. The PI instruction of 2026-12-13 to finish the solver is read as resuming development; restriction R04 (gpufe must not be used for ranking or verdicts) is not lifted by the result of this run.

## Predictions made in advance (right or wrong, both are recorded)
Estimated from the unit costs of 11-05: reducing the number of factorizations to the FEBio proportion (372 / 1430) and removing the discarded increments gives about 3 times; to reach 5 times, the cost of each assembly plus factorization must also be reduced by more than half. Prediction: probability that p062 completes 70 %; probability that the speed ratio is ≥ 5 is 35 %, and the most likely value is 2–4 times.

## What must not be said
- Do not say gpufe is "verified" or "can be used for ranking": V22 measures only speed and completion, and R04 stays.
- Do not apply the speed ratio of a tied file to a real friction file.
- Do not call a time difference within 20 %, measured on a shared GPU on different dates, fast or slow.
- Do not report a speed ratio for a run that did not complete.

## Output
`results/gpufe_verify/v2/v22_speed_p062_tied.json` (before overwriting, save the 11-05 file as `v22_speed_p062_tied_20261105.json`), `v22_speed_p063_tied.json`, `v22_speed_p014_tied.json`, `GPUFE_V22_CONCLUSION_AUDIT.md`.
