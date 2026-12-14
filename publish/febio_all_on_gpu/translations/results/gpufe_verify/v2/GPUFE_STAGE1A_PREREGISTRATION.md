<!-- translation of results/gpufe_verify/v2/GPUFE_STAGE1A_PREREGISTRATION.md; source sha256 3cdac8d1a5eceae0843bbdee0ce2b743d11bc8138bedd2a7e7829a3c3e3132fe -->
# Pre-registration of GPUFE_STAGE1A

Written: 2026-12-13 17:53 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
Two formulation-level items in stage 1 of the verification plan were both run during development. Now, as the rules require, we do each one formally once:
- **V4 Objectivity**: rotate a deformed model as a rigid body as a whole and translate it. The internal force should rotate with it and produce no extra force. A wrong answer means the element or material formulation treats "rotation" as "deformation".
- **V5b Normal force continuous at the stick-slip switch**: at the same contact point and the same penetration, the normal force of the stick state and of the sliding state should be the same. The formulation before 2026-12-13 differed by 99 % between the two at small penetration (listed in the plan as a known defect).
Both questions ask "does the equality hold to machine precision". They are not comparisons with FEBio.

## Data and construction (fixed in advance)
- gpufe: `gpufe/` at commit `9cfb721`. GPU 0, 2 CPU threads. Each read-out is run only once.
- V4: program `gpufe/verify/v04_objectivity.py`. Two input files, neither used during development:
  1. Production friction file `human_study/al_v2/pilot_mu03rN/p131/w_extension/case.feb` (label `stage1a_prod`): four element groups (including the pre-strained cage) and springs.
  2. Full segment file `snapshot/reference/fsu_intact/ar_pos_z/fsu.feb` (label `stage1a_fsu`): contains the fibre material.
  The deformation field and the rotation are fixed by the program (random seed 3; an affine deformation of ±5 % in each component plus a 2 % quadratic term; a rotation of 37 degrees about a skew axis, then a translation).
- V5b: program `gpufe/verify/v05b_stick_slip_normal.py` (label `stage1a`): one slave node pressed on a flat master face; the penetration is swept from separation to 0.02 mm (including 5.4e-5 mm); the tangential offset is swept from 0 (stick) to 100 times the Coulomb limit (sliding); the rounding width is swept once each for 0.005, 1e-4 and 1e-5 mm.

## Read-out (fixed in advance)
- V4: for each element group and the springs, |f(Qx+c) − Q f(x)| / |f(x)|; the net internal force and net moment of the whole model (relative to the sum of the absolute values of the node forces). Threshold: each one ≤ 1e-8 (the "Prop" threshold of the plan, already adopted).
- V5b: at the same penetration, the largest relative difference of the normal force between the stick and sliding states. Threshold: ≤ 1 % (plan). Two auxiliary checks: the jump of the tangential force on the two sides of the Coulomb limit ≤ 2e-6; the difference between F_t / F_n and μ during sliding ≤ 1e-9.

## Ruler checks (seven gates)
**V1 Dimension**: the read-outs of both questions are relative force differences (dimensionless). The question asks whether the forces are equal, so it is the same kind of quantity.
**V2 Null non-degeneracy**: the control of V4 is "compare directly without rotating the reference force", and this difference should be of order 1. The control of V5b is the old formulation before 12-13, which should differ a lot at a wide rounding width. Both controls are computed in the same run of the same program.
**V3 Null shape**: this is not a statistical test, and there is no distribution. Denominators: V4 uses the internal force norm of each group (development results 0.26 to 3.8e4, none zero); V5b uses the largest normal force, and rows with zero normal force are not given a relative difference.
**V4 Reachability**: in development the worst V4 was 9.2e-13 and V5b differed by 0, so the threshold is reachable in principle. The threshold comes from the plan and is not set by results.
**V5 Comparability**: the two states of V4 differ only by one rigid motion; the states of V5b differ only by the tangential offset.
**V6 Composite score**: not applicable (there is no weighted sum).
**V7 Scale contrast**: known detectable effects: the control row of V4 (0.45 in development) and the old formulation of V5b (0.92 in development). If a read-out this time exceeds the threshold, it is a fail (不通過). There is no middle zone of "amplitude not large enough".

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- Control 1 (V4): for each element group, the difference of "reference force not rotated" is > 1e-3. Otherwise V4 is void (the read-out cannot see a rotation error).
- Control 2 (V5b): the relative normal force difference of the old formulation at rounding 0.005 mm and penetration 5.4e-5 mm is > 1 %. Otherwise V5b is void.
- V4 passes: every read-out of both input files ≤ 1e-8.
- V5b passes: in every row of the three rounding widths the relative normal force difference ≤ 1 %, both auxiliary checks also pass, and at least one row really goes from stick to sliding.
- Overall verdict: write "pass (通過)" only if both questions pass. If any question fails, write "fail" and say which one.

## Background consistency (whom this prediction must agree with)
- `docs/GPUFE_VERIFICATION_PLAN.md` V4, V5b: consistent. The thresholds follow the plan. The "DELTA sweep" of V5b in the plan is covered by the three widths.
- `results/gpufe_verify/v2/v04_objectivity_dev_fsu_intact.json`: consistent. The development result is 9.2e-13 (a full segment file of another direction).
- `results/gpufe_verify/v2/v05b_stick_slip_normal_dev2.json`: consistent. The development result differs by 0, and the old-formulation control is 0.92.
- `results/gpufe_verify/gate1c/gate1c_report.json`: consistent. The wide-rounding control row of gate 1c measures something else (at wide rounding the normal force differs from FEBio by 209 %). V5b asks only whether stick and sliding agree with each other. It does not ask whether they agree with FEBio.
- `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04: consistent. The result of this one does not lift R04.

## Predictions made in advance (right or wrong, both recorded)
- Probability that both files pass V4: 97 %.
- Probability that V5b passes: 97 %.

## What must not be said
- Do not say the contact force is objective: V4 covers only the element internal forces and the springs. Coordinate invariance of contact and friction is V15 of the plan.
- Do not say V5b covers all geometries: only one node on a plane was tested, not edges or vertices.
- Do not say the normal force at wide rounding (0.005 mm) is right: V5b says only that stick and sliding use the same normal force.
- Do not say gpufe is "verified": R04 stays.

## Output
`results/gpufe_verify/v2/v04_objectivity_stage1a_prod.json`, `v04_objectivity_stage1a_fsu.json`, `v05b_stick_slip_normal_stage1a.json`, `GPUFE_STAGE1A_CONCLUSION_AUDIT.md`.
