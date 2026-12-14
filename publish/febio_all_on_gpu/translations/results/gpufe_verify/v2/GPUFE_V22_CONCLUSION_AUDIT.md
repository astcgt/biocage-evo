<!-- translation of results/gpufe_verify/v2/GPUFE_V22_CONCLUSION_AUDIT.md; source sha256 c41161db158ee0cc6ac0be36f14a2071c1040b355ddcce142e2ab32493bcef29 -->
# GPUFE_V22 conclusion audit

**Audit time**: 2026-12-13 12:49 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V22_PREREGISTRATION.md
**Verdict**: pass (通過)

## Conclusion sentence

V22 (speed and completion, the stop-loss gate) passes: at commit 85a3847, with the same set of default options, gpufe ran both the tied p062 and the held-out input p063 to t 9.5 with no increment halved or skipped. The total wall-clock times (including file reading and model building) of 91.0 s and 93.1 s are 9.3 times and 9.4 times faster than the FEBio + cuDSS records (844.6 s, 871.3 s). The largest difference of the six components of the C3 rigid body from FEBio is 2.7 % and 2.3 % of the largest value of that component over the whole run (gate 5 %), and the file-reader audit has 0 defects. This only answers "is it worth continuing"; restriction R04 does not change, and gpufe still cannot be used for ranking or verdicts.

## 1. Method

- Physical quantity measured by the instrument: the wall-clock seconds of one complete gpufe computation (`v22_speed.py` counts from the start of file reading to the end); whether t 9.5 is reached; the displacement of the C3 rigid-body reference point (mm) and the three components of the rotation vector (rad, axis × angle; see the erratum at the end).
- Physical quantity of the truth / comparison target: the wall-clock seconds of FEBio + cuDSS on the same input (wall_s in `resources.json` of each case); whether FEBio ended normally; the same six components of FEBio `C3pot.txt`.
- Same kind of physical quantity: yes (after the erratum). Both sides are "the waiting seconds of one design from file reading to the end of the computation"; for the angles, both sides are rotation-vector components (FEBio `thx/thy/thz` = `FELogRigidBodyAngPos*`, axis × angle, and gpufe converts them from the rotation matrix); the displacements are both of the reference point (origin) of material 2. The first version of 12:49 compared the FEBio `thx/thy/thz` as if they were Euler angles; the two are not the same quantity, see the erratum at the end.
- If not, the legitimate statistic is: not applicable.

## 2. Data

**Non-statistical conclusion**: only the ratio of seconds of two inputs, each measured once, and one fact "whether it completed"; there is no distribution and no denominator that can degenerate; the two FEBio denominators 844.6 and 871.3 s are both complete computations that ended normally. FEBio of the third input p014 stopped at t 4.95; it is not used as a denominator, and no speed ratio is reported.

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - `results/gpufe_verify/v2/v22_speed_p062_tied.json`: consistent. The old result of 11-05 (saved as `v22_speed_p062_tied_20261105.json`) is 2164 s and stopped at t 9.05; there are three identifiable differences: the tangent was changed from automatic differentiation to closed form (0.52 → 0.02 s each time); the factorization was changed from once per iteration to reuse by the quasi-Newton method (961 iterations, 222 factorizations); the stop at t 9.03 was a force jump caused by an undefined direction of the small-face contact at zero gap, and it disappeared after switching to vertex normals.
  - `docs/GPUFE_VERIFICATION_PLAN.md`: consistent. The threshold (≥ 5 times, completion rate not lower than FEBio) and the input follow the original text of V22, and the held-out input and the agreement gate are added.
  - `human_study/DECISIONS.md`: open. Item 3 of 2026-11-06 paused gpufe until the FEBio gold standard is finished; the PI instruction of 2026-12-13 to finish the solver is read as resuming development, R04 is not lifted by this result, and it is put into the pending items for the PI to confirm.

## 4. Logic

1. The two sides solve the same input → only then does the speed ratio have meaning (evidence: `results/gpufe_verify/v2/v01_reader_audit_tied_v22.json`, three tied files, 121 items used, 50 items ignored with a reason, 0 defects, 0 unclassified)
2. p062 completes and the solutions agree → the speed ratio 844.6 ÷ 91.0 = 9.3 can be reported (evidence: `results/gpufe_verify/v2/v22_speed_p062_tied.json`, stop = finished, cuts 0, agreement_c3.max_rel 0.027)
3. p063, which was not run during development, was run only once and also completed, 9.4 times, difference 2.3 % → it was not tuned on p062 (evidence: `results/gpufe_verify/v2/v22_speed_p063_tied.json`; the code was committed as 85a3847 before the run, record `results/gpufe_verify/v2/logs/v22_final_p063_tied.log`)
4. The rewritten element and contact code still passes the old gates → the speed was not bought by computing wrongly (evidence: `results/gpufe_verify/gate1/gate1_report.json`, `results/gpufe_verify/gate1b/gate1b_report.json`, `results/gpufe_verify/gate1c/gate1c_report.json`, `results/gpufe_verify/gate1d/gate1d_report.json`, rerun on 12-13 and all passed; largest difference of the closed-form tangent against automatic differentiation 6e-15: `results/gpufe_verify/v2/v05_tangent_p062_gpu2.json`)

## 5. Scale

- This effect: speed ratios 9.3 and 9.4 (threshold 5); largest C3 difference 2.7 % (gate 5 %).
- Known detectable effect in the same data: the variation of the time of a rerun of the same input is about ±10–20 % (two development runs of p062 took 88.2 and 92.8 s, the official one 91.0 s, a difference of 5 %); the measuring conditions of the two sides are different (FEBio on 10-26, another card, 4 cores; gpufe on GPU 0, 2 threads, with 6 FEBio jobs running on the account at the same time).
- Ratio: 1.86 (speed ratio 9.3 ÷ threshold 5); the part above the threshold (4.3 times) is 4.3 times the measurement variation (20 % of the threshold, that is 1 time), and it is not inside the pre-registered "near the threshold" band of 4–6.

## 6. What cannot be claimed

- Do not say gpufe is verified or can be used for ranking / verdicts: V22 measures only speed, completion and the C3 rigid-body motion; the verdict metric of the cage (V20) and real friction (V21) have not been compared yet.
- Do not apply the factor of 9 to the real friction production files: the production window has dynamic steps, relative-rotation drive and a friction curve, and the file reader does not support them yet (V1 has not passed for production files).
- The "11.8" of p014 is not a speed ratio: FEBio stopped at t 4.95, and we can only say that gpufe completed (94.5 s) and FEBio did not; the relative differences of y, thx, thz of p014 (0.35–0.89) have denominators of 1e-5–2e-4, which are near-zero quantities, have no meaning, and must not be quoted.
- Do not say the contact force is the same as FEBio: the normal force of the block test is 2–4 % higher than FEBio (`results/gpufe_verify/gate1c/gate1c_report.json`); this is the question of V2b / V10.
- The prediction registered in advance (probability of ≥ 5 times 35 %, most likely 2–4 times) was too pessimistic, and this is recorded as it is; the official value of p062 was measured after development, so the only independent evidence is the one run of p063.
- `prov.dirty_gpufe` is True because `gpufe/verify/v17g_hold_restart.py` has an uncommitted change that existed before this run; the solver files are clean at 85a3847.

## Erratum (2026-12-13 afternoon)

- What was wrong: the first version compared the Euler angles of `quatd::GetEuler` with the `thx/thy/thz` of FEBio `C3pot.txt`. After reading the source code (`FELogRigidBodyAngPosX/Y/Z` in `FEBioMech/FEBioMechData.cpp`), we confirmed that these three columns are rotation vectors (axis × angle), not Euler angles. This was found when writing the small gate for dynamic steps (gate 1e), where a rigid body rotating about three axes at the same time did not match.
- How it was corrected: nothing was rerun (the held-out input p063 was still run only once). The stored Euler angles were converted back to the rotation matrix (R = Rz·Ry·Rx, the inverse of the formula used when saving), then to the rotation vector, and the difference from FEBio was recomputed. The result is in `results/gpufe_verify/v2/v22_agreement_erratum_rotvec.json`.
- How much the numbers change: p062 thx 1.41 % → 1.43 %, thy 2.35 % → 2.35 %, thz 0.73 % → 0.74 %; p063 thx 1.30 % → 1.34 %, thy 2.01 % → 2.01 %, thz 0.74 % → 0.76 %. The largest difference of both cases is still decided by the x displacement, and stays at 2.7 % and 2.3 % (gate 5 %).
- Verdict: unchanged (pass). The reason is that in these two cases C3 rotates almost only about one axis, and in this case the two angle definitions differ only by a second-order small quantity. `v22_speed.py` was changed to output the rotation vector.
