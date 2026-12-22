<!-- translation of results/gpufe_verify/v2/GPUFE_V2A_PREREGISTRATION.md; source sha256 72a904c3494c70af67f4b7a57b5ae4660aae498c1558700f37609fb97d87a4cc -->
# Pre-registration of GPUFE_V2A

Written: 2026-12-23 04:00 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
Plan item V2a: **hand the same deformed state that FEBio has computed, untouched, to gpufe: are the element stresses computed by the two the same?**
Picture: two scales weigh the same bag of rice. We do not compare who solves the equations better, only whether "the internal forces that each computes for the same shape" are the same number. This is a direct comparison of the material laws and the kinematics, with no contact, no convergence and no time integration in between.
Why we ask it now: the earlier comparisons used the FEBio plot file (single precision, noise about 2e-3 MPa) and could not resolve a difference of 1e-4. The FEBio log file prints 12 significant digits (`DataRecord.cpp`), which is enough. Item 77 (a) of the project lead (2026-12-22): do V2a now, with a limit of 2 hours of FEBio CPU, 0.5 hours of GPU and one work session.
How the limit is read (the wording in the table that I wrote was not consistent; it is fixed here): "2 hours of FEBio CPU" is read as the run time of the FEBio program on the CPU; the core-hours are reported alongside. The development computations have used 0.19 hours (1.15 core-hours).

## Data and construction (fixed in advance)
**Designs**: `p066/case.feb` and `p146/case.feb` of the platform `human_study/al_v2/pilot_cyc8g56GNdt/` (build copies that have not been run). Selection: the only group of cases whose h24 launch preflight is still valid today is this one (7 designs); take two that the V2a development of gpufe did not use (the development used only `pilot_mu03rN/p014`, a static step). All four steps of this group are dynamic steps, and the cage material blocks are four mixes, 0.25/0.5/0.75/1.0 (the development design had three).
**Copy of the input file** (`v02a_state_forces.py deck`): only three records (node coordinates, six components of the element stress, node reaction forces) and `<output_stride>10</output_stride>` of each step are added. The program checks that "the copy with these two additions removed is byte-for-byte the same as the original file", and does not run if it differs.
**FEBio**: `third_party/FEBio/cbuild_fric/bin/febio4` (the build that the production windows use), `BIOCAGE_STICK_MEMORY=1`, CPU, default linear solver, 4 threads, started only after `wait_quota.sh 4` has waited for free cores, and a placeholder for this lane is registered in the shared scheduler (`hold_v02a_reg`). FEBio is stopped once it has computed up to "the first record after t 2"; at most 45 minutes for each design.
**States**: one record each, the one nearest to t = 1.0, 1.5 and 2.0 (must be within 0.06, and the three must be different).
**gpufe**: `v02a_state_forces.py compare <run> <tag> near=1.0,1.5,2.0 control=all`. The node coordinates printed by FEBio are put into the gpufe model, the first Piola stress is computed with the solver's own material kernel and converted to the Cauchy stress, and for each element the average over the integration points is taken (what the FEBio log file prints is also the average).
**Controls (sensitivity)**: one model is made for each material that owns element blocks, with only one stiffness parameter of that one material multiplied by 1.001; its own blocks must read > 1e-4 in the last state.
**Noise floor**: the change of the stress after the coordinates are perturbed in the 12th significant digit (3 seeds).
**Names** (`gpufe/verify/regrun.sh`, each is run only once): `v02a_reg_p066`, `v02a_reg_p146`, `v02a_reg_read`. Lane `gpufe/verify/v02a_lane.sh`, GPU 0, `OMP_NUM_THREADS=2`.
**Launch command** (tmux `v02a_reg`): `CUDA_VISIBLE_DEVICES=0 V02A_WAIT_FILE=<本工作線開發跑道的結束標記> bash gpufe/verify/v02a_lane.sh results/gpufe_verify/v2/GPUFE_V2A_PREREGISTRATION.md reg <標記資料夾> 4 <平台 repo> p066=<…>/pilot_cyc8g56GNdt/p066/case.feb p146=<…>/pilot_cyc8g56GNdt/p146/case.feb`. FEBio (CPU) can run first while the development lane of this work line is still on GPU 0; the comparison step on the GPU starts only after that development lane has ended (`V02A_WAIT_FILE`).

## Read-out (fixed in advance)
rel = the maximum of |gpufe stress component − FEBio stress component| in one element block ÷ the maximum absolute value of the FEBio stress components of that block.
A block is "judged" in a state = the FEBio stress scale > 0 and the noise floor ≤ 3e-5. The blocks of cortical bone and trabecular bone must be judged in all three states; in the last state every block must be judged.
**Verdict** (the read-out program `v02a_read.py` is the only judge):
- "cannot be computed (算不出)": a report or a state is missing; a required block is not judged; any control does not read > 1e-4 in its own blocks; the check of the input file copy does not pass; FEBio does not reach t 2 within 45 minutes.
- "failed (不通過)": a judged block has rel > 1e-4 in any state.
- "passed (通過)": all judged blocks of the two designs have rel ≤ 1e-4 in the three states.
Reported only, not part of the verdict: the resultant force and resultant moment on the driven rigid bodies against the FEBio records (this group has dynamic steps, the FEBio records contain the inertia terms, and the sum on the gpufe side does not; on the static development design the two differ by 6e-8 to 6e-7).
**Mapping to the status of plan item V2a**: "passed" → `PASSED`, with the proviso written out: "only the element stresses are compared; the assembly of the internal node forces has no independent comparison, and for the resultant force on the rigid bodies there are only the development numbers of one static design". "failed" → `FAILED`. "cannot be computed" → stays `DEV`.

## Checks of the measure (seven gates)
**V1 Dimension**: rel is stress ÷ stress, dimensionless; the same kind of quantity as the question (difference of stress in the same state).
**V2 Null non-degeneracy**: the read-out is not always 0: the development (p014) reads 2.8e-7 to 1.7e-5, the noise floor is 8e-9 to 1e-5; a planted material difference of 0.1 % reads 3.4e-4 to 1.0e-3.
**V3 Null shape**: not applicable (this is not a statistical test). Protection against a degenerate denominator: blocks with a stress scale of 0 or a noise floor > 3e-5 are not judged, and they are listed.
**V4 Reachability**: on the development design all blocks are ≤ 1.7e-5, so the threshold 1e-4 can be reached; the new group has one more cage material block and dynamic steps, and these have not been measured.
**V5 Comparability**: the same set of node coordinates and the same time (the ramp of the pre-strain is determined by the time); both sides are the average over the integration points within the element.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: the controls (0.1 %) read 3.4e-4 to 1.0e-3 in the blocks of every material on the development design, which is 3.4 to 10 times the threshold; the read-outs of the blocks of the other materials do not change.

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- The controls are judged by the read-out program; if one cannot be read, it is "cannot be computed". All three verdicts of the read-out program have been produced in tests on modified copies of the development report (change one rel → fail; change one control → not computable; change the noise floor → not computable; one state fewer → not computable).
- `v02a_reg_p066`, `v02a_reg_p146` and `v02a_reg_read` must have exit code 0.
- `dirty_gpufe` in the provenance record will be true (`gpufe/verify/v17g_hold_restart.py` of another work line).
- During the registered computation no file in gpufe/ is changed, and none of my other work is put on GPU 0.
- Deviation in the launch preflight (recorded as it is): h24 checked the original case folder, and it is valid today (`valid()` is true); what I run is the copy with the added output requests, and the copy itself has no h24 record. The development computation (p014, 2026-12-23 02:51 to 03:02) used a case built on November 21; at that time h24 was not cited and no placeholder was registered; that run was development, and its numbers do not enter the verdict.

## Background consistency (whom this prediction must agree with)
- results/gpufe_verify/v2/v02a_dev_p014_all.json: consistent. Development design, three states, 8 blocks, rel 2.8e-7 to 1.7e-5; each of the 6 controls is read only in its own blocks.
- results/gpufe_verify/v2/GPUFE_V3_CONCLUSION_AUDIT.md: consistent. V3 verified the same set of material laws with a single element against the analytical solution; this one is the whole model, in the states of FEBio.
- docs/GPUFE_VERIFICATION_PLAN.md: consistent. The plan says "≤ 1e-4 or the noise floor"; this one uses 1e-4, and the noise floor is used only to decide whether a block is judged.

## Predictions made in advance (right or wrong, both recorded)
1. FEBio of both designs passes t 2 within 45 minutes (the development design took 11.5 minutes with 6 threads; this group has dynamic steps, which have not been measured, and I estimate eight in ten).
2. All controls read > 1e-4 (3e-4 to 1e-3).
3. rel of the bone blocks is below 1e-5; that of the cage blocks is below 5e-5; verdict "passed".
4. Where it may go wrong: the blocks of the new mixing ratios (0.25, 0.75), or a mismatch in the time of the pre-strain ramp in the dynamic steps, would make the cage blocks read a large rel at t 1.0 and 1.5.
5. Resultant force on the rigid bodies (reported only): the relative difference is below 1e-3; if it is larger than 1e-4, I will attribute it to the inertia terms, but this one does not test that attribution.

## What must not be said
- Do not say "the internal forces are the same": only the element stresses were compared; the assembly of the internal node forces and the resultant force on the rigid bodies are not part of the verdict.
- Do not extend to contact force, friction, convergence or time integration: this one does not touch them at all.
- Do not extend to material parameter ranges beyond these two designs, and do not extend to states after t 2 (the release segment and the load window).
- Do not say gpufe is verified or can be used for ranking and verdicts; restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v02a_reg_p066.json`, `v02a_reg_p146.json`, `v02a_reg_readout.json`
- Run folders `results/gpufe_verify/v2/runs/v02a_reg_p066/`, `v02a_reg_p146/`; log files `results/gpufe_verify/v2/logs/v02a_reg_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V2A_CONCLUSION_AUDIT.md`
