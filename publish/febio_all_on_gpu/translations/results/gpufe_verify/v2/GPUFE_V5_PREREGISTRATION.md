<!-- translation of results/gpufe_verify/v2/GPUFE_V5_PREREGISTRATION.md; source sha256 a2a19b3ffd14be9f519743bd540a41a922583363120b3bffbdd88b2274740bf6 -->
# Pre-registration of GPUFE_V5

Written: 2026-12-22 05:03 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
V5 of the plan: is the tangent matrix (the table of slopes that the Newton method uses to guess the next step) the derivative of the residual (the force imbalance)? Threshold of the plan: the convergence order of the Taylor remainder is 1.9–2.1; deliberate approximations must be stated.
Intuitive picture: the slope table is like the gradients marked on a map. Walk a small step e according to the map. The difference between the actual height and the height that the map predicts should shrink with the square of e (order 2). If the map left out one term, the difference shrinks only with the first power of e (order 1), and "difference ÷ step size ÷ slope" is the relative size of the term that was left out.
Known (from reading the program): the contact tangent has two deliberate approximations.
1. The master surface vertex normals are treated as constants (`contact.pair_forces*` takes nA, nB, nC as parameters).
2. When no friction is active and `matrix` is not `general`, the tangent of the frictionless contact takes the symmetric part (comment in `newton.py`: the interpolated-normal law is not conservative: symmetric part only).
So the order of the "as shipped" form is 1 when master surface nodes move, and this was already measured during development. What this registration asks is: **apart from these two stated approximations, does the tangent miss any other term**, and how large is each of the two approximations.
The use of this item: a term missing from the tangent does not affect the converged answer (the residual is correct). It affects only how much each step of the Newton method shrinks. But if the missing term is one that nobody knows about, it may be a program error.

## Data and construction (fixed in advance)
Program `gpufe/verify/v05c_taylor_normals.py` (commit 20e41dd; the rule constants are written in the program: step sizes from 3.2e-4 to 1e-9 mm, one level per 1/4 decade, `FLOOR_FACTOR=100`, `MIN_PAIRS=3`, `N_JUDGED=3`, `LO, HI = 1.9, 2.1`, `FAIL_BELOW=1.5`, `MIN_COVER=10`, control `CTL_SCALE=1.001` whose read-out must be 0.5e-3 to 2e-3, second control `CTL2_SCALE=1.0001`).
Each model state gets the same set of tests (direction v random, maximum node step size 1 mm):
- E: remove all contact (elements, springs, inertia), one test for node degrees of freedom and one for reduced degrees of freedom.
- A: all terms, nodal and reduced. FR: keep only the friction contact, move only the slave surface nodes / move the slave plus the master surface nodes. FL: keep only the frictionless contact, same as above.
- Each test is measured twice: `exact` (the residual that the solver actually computes) and `frozen` (when r(x + e v) is evaluated, the vertex normals are fixed at their values at x, which is equal to removing approximation 1).
- Control CTL: the tangent multiplied by 1.001 (a planted error of 0.1 %); CTL2: multiplied by 1.0001.
Avoiding switches of the contact state (required by the plan): between two neighbouring step sizes, the node test takes only the rows that are "not slave surface nodes or master surface nodes of a switching pair" (the force of one contact pair acts only on these four nodes); a switch = a change of open/stick/slip, a change of the master surface triangle, a change of whether the projection falls on the face/edge/corner of the triangle, or a change of the section of the rounded-corner penalty. The reduced test counts only the step sizes with "no switch at all".
The order of one test = the 3 pairs with the smallest step size among the countable step pairs (remainder ≥ 100 times the rounding noise floor R(1e-12)). Pass = all 3 orders are in [1.9, 2.1]; fail = not all inside and the order of the smallest pair is < 1.5 (a first-order term is visible); all others are recorded as "not resolved" (the asymptotic region lies below the noise floor); fewer than 3 countable pairs is recorded as "not computable (算不出)".
Seeds: 3 seeds per state (11, 12, 13), the worst seed decides. Development used only seeds 0 and 5.
Registered states (the input files existed before the registration, except the small examples of rows 5 and 6, which step 0 writes out):
| Name | Input | Probe t / iteration | Options | Group |
|---|---|---|---|---|
| `v05c_reg_deck` | `deck reg_fl 0 0.03 0.2` (the two-block example of gate 1c, μ = 0, press 0.03 mm, drag 0.2 mm) | — | — | writes the file |
| `v05c_reg_slip035` | `results/gpufe_verify/v2/runs/v15_reg_s035/case.feb` (slip example, μ 0.35) | 0.9/2 | default | A |
| `v05c_reg_slip02` | `runs/v15_reg_s02/case.feb` (μ 0.2) | 0.9/2 | default | A |
| `v05c_reg_stick650` | `runs/v15_reg_E650_r05/theta0/case.feb` (block, stick) | 0.75/1 | default | A |
| `v05c_reg_rot650` | `runs/v15_reg_E650_r09/theta10/case.feb` (the whole example rotated by 10 degrees, close to the slip limit) | 0.75/1 | default | A |
| `v05c_reg_fl` | `runs/v05c_reg_fl/case.feb` | 0.9/1 | `matrix="general"` | A |
| `v05c_reg_flsym` | same as above | 0.9/1 | default (symmetrized) | S |
| `v05c_reg_p038rel` | platform `human_study/al_v2/pilot_mu03rN/p038/w_flexion/case.feb` (production friction model, release step) | 2.6/3 | default | A |
| `v05c_reg_p079win` | platform `human_study/al_v2/pilot_mu03rN/p079/w_extension/case.feb` (production friction model, extension load window, dynamic step) | 3.8/2 | default | A |
| `v05c_reg_p005tied` | platform `human_study/al_v2/tied_cov_split/p005_gpu5/w_extension/case.feb` (tied model, extension window) | 3.8/2 | `matrix="general"` | A |
| `v05c_reg_p005sym` | same as above | 3.8/2 | default (symmetrized) | S |
Group A = the form that the solver actually uses when there is friction (non-symmetric), or `matrix="general"`. Group S = the default symmetrized form when no friction is active.
None of these states was probed during development: development used `v15_dev_s03` (μ 0.3), `v15_dev_E10_r05`, `v15_dev_E10_r09`, the μ = 0 small example (press 0.02, drag 0.3), and the production models p014 (t 2.35, t 3.9) and p121 (t 3.75). But the rules (the 3 pairs with the smallest steps, 1/4 decade, the "not resolved" category) were set only after I saw the development results of p014 (the first version used half a decade, and p014 read 1.76 and fell out of the band); so new states plus new seeds are the only data of this run that the rules have not seen.
Execution: `gpufe/verify/regrun.sh`, GPU 0, `OMP_NUM_THREADS=2`, each name in the table above is run once; at the end `v05c_reg_read` (`read v05c_reg` plus the 8 labels of group A) and `v05c_reg_readsym` (`read v05c_regsym reg_flsym reg_p005sym`).

## Read-out (fixed in advance)
Class of each state in group A (program `judge`): P1 (the two tests of E) and P2 (all computable frozen tests, among which `A nodal, frozen` must be computable) both pass, and control CTL responds (order of the smallest pair < 1.5, size of the first-order term 0.5e-3 to 2e-3) → pass; any frozen or E test "fails" → fail; the control does not respond, the probe point is not reached, or a necessary test is not computable → not computable; all others → not resolved.
Coverage: a contact state (stick, slip, frictionless) counts as tested only if some group A state with a pass keeps at least 10 slave surface nodes of that state in the all-terms test.
**Verdict of the whole registration (`v05c_reg_readout.json` of the 8 states of group A)**:
- Read-out `pass` (all pass, and stick, slip and frictionless are all tested) → "pass (通過)": no missing term is visible apart from the stated approximations.
- Any `fail` → "fail (不通過)".
- `not computable` → "not computable (算不出)"; `not resolved` or `not covered` → "cannot be judged (無法判定)".
Reported only, not judged: (a) the order and the first-order term size of the `exact` tests (the size of approximation 1); (b) the size of the frozen first-order term of the two states of group S (the size of approximation 2); (c) for each state with a pass, R ÷ (e |K v|) of the frozen test at the smallest countable step size, which is the upper bound of "there is no missing term larger than this"; (d) whether CTL2 responds (whether that state can see a missing term of 1e-4).
**Mapping to the status of plan item V5 (fixed now)**: the order of the as-shipped form is 1, so the literal threshold of the plan (1.9–2.1) is not met. So even if the whole verdict is "pass", the status of V5 is recorded only as "partly passed" (`FAILED_PART` in status.json), and "whether a stated deliberate approximation counts as a pass" is written as a pending item and handed to the project lead; until the project lead answers, V5 is not counted among the passed items. Whole verdict "fail" → `FAILED`; "not computable / cannot be judged" → stays `DEV`, with a note of which state was not resolved.

## Ruler checks (seven gates)
**V1 Dimension**: order = log(R_i ÷ R_j) ÷ log(e_i ÷ e_j), dimensionless; first-order term size = R ÷ (e |K v|), force ÷ force, dimensionless. The question asks "is the tangent the derivative of the residual", and the order of the Taylor remainder is exactly the definition of this. The same kind of quantity.
**V2 Null non-degeneracy**: the read-out does not always pass. Control CTL (tangent multiplied by 1.001) read order 1.0 and size 1.0e-3 on the 7 development states with two seeds; the `exact` test reads order 1 when master surface nodes move; the frozen test of the group S small example reads order 1.0 and size 1.8e-3.
**V3 Null shape**: not applicable (this is not a statistical test, there is no null distribution; |K v| is the norm of the full-model tangent times the direction, and it does not come close to 0).
**V4 Reachability**: it can be reached. The frozen judged orders of the 7 development states of group A lie between 1.977 and 2.015. The narrowest is the load window of the production model (1.977–2.015): the stick range is only at the nanometre level, only about 1 decade of the asymptotic region is left, and a new state may fall into "not resolved". The threshold 1.9–2.1 was set by the plan; "the 3 pairs with the smallest steps" and "1/4 decade" were set by me after seeing the development results (see above).
**V5 Comparability**: exact and frozen use the same x, the same v and the same set of step sizes, and differ only in whether the normals are fixed. The small examples of group A and group S differ only in the `matrix` option. The tests that keep only one kind of contact (FR, FL) keep the symmetric / non-symmetric form of the full model (the program fixes `_nonsym`).
**V6 Composite score**: not applicable.
**V7 Scale contrast**: known detectable effect: a planted 1e-3 (CTL) must be seen, otherwise that state is not computable; a planted 1e-4 (CTL2) was seen in all 7 development states. When the same state with the same seed is run again, the judged order differs by at most 0.0024 (the default options are not bit-for-bit repeatable); the band width is ±0.1. On the production models the frozen upper bound is about 7e-5 to 8e-5: this test cannot see a missing term smaller than that, and the conclusion sentence can only be written up to this upper bound.

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- All 13 names (1 file writing, 10 states, 2 read-outs) must have exit code 0.
- The control CTL of the 3 seeds of each state must respond; if it does not respond, that state is recorded as not computable (already in the verdict).
- P1 (no contact) of each state must pass; if it does not, the verdict is "fail" (the tangent of the elements / springs / inertia is wrong), and contact is not interpreted separately.
- `dirty_gpufe` in the provenance record will be true: `gpufe/verify/v17g_hold_restart.py` has uncommitted changes from another work line, and this program does not read it; `regrun.sh` checks that the other files of gpufe/ are equal to HEAD.
- During the registered computation no file in gpufe/ is changed, and none of my other work is put on GPU 0.

## Background consistency (whom this prediction must agree with)
- docs/GPUFE_VERIFICATION_PLAN.md: consistent. V5 says "convergence order 1.9–2.1; deliberate approximations must be stated" and "avoid stick/slip switching points"; this registration measures the two approximations separately, the verdict is only about "is there any other missing term", and the mapping to the V5 status is fixed separately (it is not taken as a pass on my own).
- results/gpufe_verify/v2/v05_tangent_w_extension.json: consistent. The element tangent differs from automatic differentiation by 5e-15; this time order 2.0 is expected for the E tests.
- results/gpufe_verify/v2/v05_taylor_dev_prod_t2.35.json: consistent. The old program (switches not excluded, normals not fixed) read 1.1–1.5 on p014 t 2.35; after this program removed the switching pairs and fixed the normals, development read 1.99–2.00.
- results/gpufe_verify/v2/v05c_devF_readout.json: consistent. It is the read-out of the final program version (commit 080b1a2; after it, 20e41dd changed only the key names of the state record) on the development states, and the predictions come directly from it.
- results/gpufe_verify/v2/v05c_devFsym_readout.json: consistent. The frozen order of the symmetrized small example is 1.0, size 1.8e-3; the order of the same example with `matrix="general"` is 2.0.
- results/gpufe_verify/v2/GPUFE_V15_CONCLUSION_AUDIT.md: consistent. The contact law is objective (rotation invariant); the tangent test of the example rotated by 10 degrees should be at the same level as the one not rotated.

## Predictions made in advance (right or wrong, both recorded)
1. Whole verdict: pass (all 8 states of group A pass; stick, slip and frictionless are all tested). The least certain is `v05c_reg_p079win` (load window): there is a 30 % chance that one seed falls into "not resolved", and then the whole verdict is "cannot be judged".
2. Frozen judged order of the group A small examples 1.99–2.01; production models 1.95–2.03.
3. The `exact` tests that move master surface nodes read order 1; first-order term size: small examples slip 1e-3 to 2e-3, stick 5e-5 to 1e-4, frictionless (general) about 1e-3; production models 3e-5 to 3e-3.
4. Group S: P2 of `v05c_reg_flsym` fails, frozen first-order term 1e-3 to 3e-3; `v05c_reg_p005sym`: if the facet joints are in contact in extension, P2 fails; if there is no contact (p121 in development had 0), it passes like `v05c_reg_p005tied`. I do not know in advance whether the facet joints are in contact.
5. For the tests that move only the slave surface nodes (FR / FL slave), exact and frozen are the same (the normals depend only on the master surface nodes).
6. All CTL controls respond (size 1.0e-3); all CTL2 controls respond.
7. The reduced tests of the production models (A reduced) are not computable (there are node switches at every step size), and this does not affect the verdict.

## What must not be said
- Do not say "V5 passes": the order of the as-shipped form is 1; the status of V5 is at most partly passed, pending the decision of the project lead.
- Do not say "the normals and the symmetrization are the only missing terms": say only "on the tested states, no other missing term larger than <upper bound> is visible", and write the upper bound as the number in the read-out file.
- Do not extend to things not tested: integration point contact (`contact_points="gauss"`, off by default) is not in this test; the switching points themselves (the plan requires avoiding them) are not; the nodes not kept in the tests (switching pairs) are not.
- Do not infer the convergence speed or the accuracy of the answer from the size of the approximations: the residual is computed exactly, the approximations affect only how much each step shrinks, and the iteration count was not measured here.
- Do not say gpufe is verified or can be used for ranking and verdicts; do not change the defaults and do not move the thresholds. Restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v05c_reg_*.json` (10 states), `v05c_reg_readout.json`, `v05c_regsym_readout.json`, example `results/gpufe_verify/v2/runs/v05c_reg_fl/case.feb`
- Log files `results/gpufe_verify/v2/logs/v05c_reg_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V5_CONCLUSION_AUDIT.md`
