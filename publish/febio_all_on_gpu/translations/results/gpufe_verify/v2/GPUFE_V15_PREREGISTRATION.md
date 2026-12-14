<!-- translation of results/gpufe_verify/v2/GPUFE_V15_PREREGISTRATION.md; source sha256 a965bae25d5cd62755f2bc8be4ef36e9484650f30b76fd1c4a14eb67fd095049 -->
# Pre-registration of GPUFE_V15

Written: 2026-12-14 19:55 (+0800). **This file was finished and committed before any computation that produces a conclusion was run.**

## Question and why we ask
Plan item V15: the answer of a frictional contact must not depend on how the coordinate axes are placed (rotating the whole contact pair by 10 degrees must not make it slide), and the energy account must balance (dissipation must not be negative; work done by external force = strain energy + dissipation).
Intuitive picture: tilt the whole table together with the book on it by 10 degrees and take a photo; the position of the book relative to the table must not change. The effort of pushing the book can only turn into deformation of the book and the table, or into frictional heat; it cannot appear from nothing.
This item bears on "is the slip amount trustworthy": if the algorithm secretly depends on the coordinate axes, or friction creates energy from nothing, the slip amount cannot be trusted.

## Data and construction (fixed in advance)
Program `gpufe/verify/v15_frame_energy.py` (thresholds are written in the program: `TOL_SLIP=1e-3` mm, `TOL_E=0.01`, `TOL_OBJ=1e-9`, `THETA=10` degrees, `T_SLIDE=0.85`).
Two kinds of deck (both in FEBio 2.5 format, static step):
- `block`: the block deck of V12 (the upper block E_up is pressed on a fixed lower block, mu 0.3, automatic penalty; the rigid plate on top is force-controlled, with normal force Fn and tangential force T = ratio x mu x Fn). From the same deck, another version is written "rotated as a whole by 10 degrees about the y axis" (node coordinates and force vectors rotated together).
- `slide`: the sliding deck of gate 1c (the top face is pressed down by displacement and then dragged 0.3 mm).
Six reports:
- `reg_E10_r05`: `block E=10 ratio=0.5 Fn=8 n=160`
- `reg_E10_r09`: `block E=10 ratio=0.9 Fn=8 n=160`
- `reg_E650_r05`: `block E=650 ratio=0.5 Fn=8 n=160`
- `reg_E650_r09`: `block E=650 ratio=0.9 Fn=8 n=160`
- `reg_s035`: `slide mu=0.35 press=0.04`
- `reg_s02`: `slide mu=0.2 press=0.01`
Development used Fn 6, mu 0.3 (press 0.04) and mu 0.5 (press 0.01); gpufe has not run any of the six registered parameter sets.
The increment count 160 was chosen after seeing development results: the energy account is accumulated with the trapezoid rule, and at 20, 80 and 160 increments the account error is 3.1 %, 0.8 % and 0.4 % of the external work (`v15_dev_E650_r09.json`, `v15_dev_E650_r09_n80.json`, `v15_dev_E650_r09_n160.json`), roughly inversely proportional to the increment count.
Two gpufe legs: `shipped` (all shipped defaults); `rmap` (shipped defaults plus `friction_anchor='return_map'`).
Execution: `gpufe/verify/regrun.sh`, GPU 0, `OMP_NUM_THREADS=2`; names `v15_reg_E10_r05`, `v15_reg_E10_r09`, `v15_reg_E650_r05`, `v15_reg_E650_r09`, `v15_reg_s035`, `v15_reg_s02` (each runs once), and finally `v15_read` (`v15_frame_energy.py read reg` plus the six report names).

## Read-outs (fixed in advance)
- A (coordinate invariance, whole solver): the rigid plate displacement computed on the deck rotated by 10 degrees, rotated back, minus the rigid plate displacement of the unrotated deck; the largest length over all increments (mm).
- B (coordinate invariance, contact force formula): on the finished state x, replace all node coordinates by Q x + b (Q is a rotation of 10 degrees about the axis (1, 2, 3), b is a translation) and compute the contact force again. Read "the largest difference between the rotated-back force and the original force / the largest force", whether the stick-slip flags are all the same, and the largest difference of the gap.
- C1 (energy balance, block): the maximum over all increments of |external work + work done by the contact force on the two blocks - strain energy| / the maximum of the external work. The strain energy is computed independently by this program from the node coordinates with the neo-Hookean formula.
- C2 (dissipation not negative): D = work absorbed by the interface - energy stored in the penalty springs. Read the lower of "the largest drop of D between two adjacent increments" and "the lowest value of D", divided by the maximum external work (block) or the final value of D (slide).
- C3 (sliding dissipation, slide): the increase of D in the sliding window (t >= 0.85) against mu x normal force x top-face travel, as a relative difference.
A leg "passes" on a report = all computations converge to t = 1, A <= 0.001 mm, the B force difference <= 1e-9, the flags are all the same, the gap difference <= 1e-9 mm (tested once for the original deck and once for the rotated deck), C1 <= 1 %, C2 >= −1 %, C3 <= 1 % (block has no C3; slide has no A and no C1).
Leg verdict = pass only if all six reports pass; if one is not computable (算不出), the result is not computable. Verdict of the whole registration = the `shipped` leg. `rmap` is listed separately.
The thresholds given by the plan are "slip <= 0.001 mm, energy difference <= 1 %". The 1e-9 of B and the −1 % of C2 (tolerance for account error) were set by me: the plan only says "dissipation >= 0".

## Yardstick check (seven gates)
**V1 Dimension**: A is length against a length threshold; B is the relative difference of force against force; C1, C2, C3 are relative differences of energy against energy. In each item numerator and denominator are the same kind of quantity.
**V2 Null non-degenerate**: there is no null distribution. A read-out does not always pass: each read-out has a "deliberately wrong" control (see the gates), and during development the controls all fired (`v15_dev_ctl.json`, `v15_dev_ctl_s.json`).
**V3 Null shape**: the denominator of C1 and C2 is the maximum external work; the external work of the hard block (650 MPa) is only 0.02 to 0.03 N·mm, so the denominator is small and the relative account error is largest. This is a known weak point and is written in the predictions.
**V4 Reachability**: reachable. In development (Fn 6, 160 increments) the C1 of the four block reports is 0.008 % to 0.51 % and the C2 is −0.01 % to −0.63 %; the C3 of slide is 0.11 % and 0.20 %.
**V5 Comparability**: the comparison object is the exact answer (unchanged under rotation, energy conserved, Coulomb dissipation), not FEBio. The FEBio A is only listed.
**V6 Composite score**: not applicable (each read-out is against its own threshold; no single score is built).
**V7 Scale contrast**: effects known to be detectable: the A of the control "not rotated back" is 0.0011 mm or more, the C1 of "strain energy 10 % too large" is 7 %, and the C3 of "mu 5 % too large" is 4.6 %. Differences with A below 1e-6 mm or energy difference below 0.1 % are not interpreted.

## Gates and criteria (if the control fails, the result is void: end early and do not look at the main result)
- All seven names must have exit code 0.
- Read-out controls (written in the program; a report in which a control does not fire is recorded as "not computable"): A without rotating back must be > 0.001 mm; B without rotating back must be > 1e-6; C1 with the strain energy multiplied by 1.1 must be > 1 %; C2 with the sign of the contact work reversed must be < −1 %; C3 with mu multiplied by 1.05 must be > 1 %.
- FEBio is not used as the gate: the shipped FEBio 4 itself does not satisfy A on this block deck (fact table `v15_facts_*.json`: the difference between rotated and unrotated is 0.001 to 0.067 mm; it takes new stick points at every increment and drifts).
- The `dirty_gpufe` of the source record will be true: `gpufe/verify/v17g_hold_restart.py` has uncommitted changes from another line of work, and this program does not read it; `regrun.sh` confirms that, apart from it, `gpufe/` is the same as HEAD.

## Background consistency (what this prediction must agree with)
- docs/GPUFE_VERIFICATION_PLAN.md: consistent. V15 is a new test listed by the plan, and the thresholds follow the plan.
- results/gpufe_verify/v2/GPUFE_V12_CONCLUSION_AUDIT.md: consistent. V12 measures drift; the default algorithm drifts on the soft block at 0.9 times, which is a positive dissipation in energy and does not violate C2.
- results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md: consistent. V11 confirmed that during sliding tangential force / normal force = mu (within 2 %); C3 measures energy on the same kind of deck.
- results/gpufe_verify/v2/v15_dev160_E650_r05.json: open. On the fully stuck hard block the final value of D is −0.5 % of the external work (threshold −1 %); when stuck the law is elastic and D should be 0, so this quantity is account and convergence error (inferred, not tested separately). The registered normal force is different, so it may or may not pass.

## Predictions in advance (record right and wrong)
The predictions come from the development decks (Fn 6); they are not independent.
1. Whole-registration verdict: pass (all six reports of `shipped` pass). Low confidence: the C2 of the two hard-block reports is predicted between −0.3 % and −0.9 %, less than 3 times from the threshold.
2. A: all leg x deck combinations <= 1e-9 mm.
3. B: all <= 1e-11, flags all the same.
4. C1: <= 0.6 %. C3: <= 0.3 %.
5. `rmap` and `shipped` give the same verdict.
6. All computations converge to t = 1, and all controls fire.

## What cannot be claimed
- We cannot say "the contact is objective during any rotation": A rotates the whole deck statically by one angle; B rotates at one state. The case "the whole contact pair follows a large rigid-body rotation during the computation" was not tested (the stick point stores barycentric coordinates on the master triangle, which should be objective by structure; this is said from the program, not measured).
- We cannot say the source of the energy error has been found: that the account error falls with the increment count is a trend seen in development and was not made into a verdict.
- We cannot record the result of the `rmap` leg as an item verdict. We cannot change the defaults or the thresholds. Restriction R04 and the capability labels do not change.
- We cannot extend this to the formal decks: these are small blocks, static steps, hexahedra; the formal decks are dynamic steps with tetrahedral bone.

## Output
- `results/gpufe_verify/v2/v15_reg_E10_r05.json`, `v15_reg_E10_r09.json`, `v15_reg_E650_r05.json`, `v15_reg_E650_r09.json`, `v15_reg_s035.json`, `v15_reg_s02.json`, `v15_reg_readout.json`
- Log files `results/gpufe_verify/v2/logs/v15_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V15_CONCLUSION_AUDIT.md`
