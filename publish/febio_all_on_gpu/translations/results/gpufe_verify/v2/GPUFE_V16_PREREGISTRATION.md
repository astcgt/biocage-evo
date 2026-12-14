<!-- translation of results/gpufe_verify/v2/GPUFE_V16_PREREGISTRATION.md; source sha256 e8a0b751026fd7181e91c67c3e370d835e4303c8c8b68c194da21e3ef9ad503a -->
# Pre-registration of GPUFE_V16

Written: 2026-12-14 19:55 (+0800). **This file was finished and committed before any computation that produces a conclusion was run.**

## Question and why we ask
Plan item V16: the friction results of gpufe and FEBio differ. Can this difference be explained by "the rule of the stick point (anchor) is different"? Method: let gpufe use the rule of FEBio, on the same deck and with the same increments, and see whether friction force / normal force agrees.
Intuitive picture: two people measure the same rope and read different values. Replace the ruler of one with the ruler of the other. If the readings are then the same, the ruler caused the difference; if they still differ, there is another cause.
Use of this item: both V11 and V12 saw that the friction read-out of FEBio can be off (V11: up to 15 % low). The cause was only "inferred" before; here we measure it.

## Data and construction (fixed in advance)
Program `gpufe/verify/v16_anchor_rule.py` (threshold `TOL=0.01` and `T_DRAG=0.5` are written in the program).
Deck: the sliding deck of gate 1c (`gate1c_friction.write`): the top face is pressed down (t 0 to 0.5), then dragged 0.3 mm in 20 fixed increments (t 0.5 to 1). All solvers read the same input file.
Two pairings:
- R: shipped FEBio 4 (takes a new stick point at every point in every increment) against gpufe with the same rule. The rule is swapped in by this program at run time (no solver file is changed). Leg `reset` takes a new point only at the start of the increment; leg `reset2` also takes a new point once more after the first line search of each increment (plan section 5 says the FEBio code does this; it was not measured then).
- P: FEBio with stick memory (the version used by the formal windows, `BIOCAGE_STICK_MEMORY=1`) against gpufe with `friction_anchor='return_map'`. Leg `rmap`.
Three reports:
- `reg_a`: `mu=0.2 press=0.01`
- `reg_b`: `mu=0.3 press=0.01`
- `reg_f`: `mu=0.3 press=0.04`
Reason for using only these three decks (chosen by looking at the FEBio results themselves, `v16_facts_a.json` to `v16_facts_h.json`): the plan requires "fixed identical increments"; among the eight decks of V11, shipped FEBio did not cut the increments smaller by itself only on these three. FEBio with stick memory finished with identical increments only on a and b.
gpufe already ran these three decks during development (`v16_dev_a2.json`, `v16_dev_b.json`, `v16_dev_f2.json`; of these, b is from a program version before the `reset2` leg was added). The registered computation runs the same parameters again; it is not independent data.
Execution: `gpufe/verify/regrun.sh`, GPU 0, `OMP_NUM_THREADS=2`; names `v16_reg_a`, `v16_reg_b`, `v16_reg_f` (each runs once), and finally `v16_read` (`v16_anchor_rule.py read reg reg_a reg_b reg_f`).

## Read-outs (fixed in advance)
q(t) = |Fx| / |Fz| of the top face, taken at each increment of the dragging segment (t > 0.5, 20 in all).
The difference of one pair = the largest difference of q(t) between the two solvers over these 20 increments, divided by mu.
A leg "passes" on a report = gpufe converges to t = 1, the paired FEBio ends normally with the same increment times, and the difference <= 1 % (plan). If FEBio does not finish or the increments differ, record "not computable (算不出)".
Leg verdict = pass only if all three reports pass; if one is not computable, the result is not computable.
Verdict of the whole registration = the `reset2` leg (the original text of the plan is "gpufe with the FEBio anchor rule, including one more reset after the first line search"). `reset` and `rmap` are listed separately. `shipped` (shipped default) only lists its difference from the two FEBio versions and is not judged.
"Difference divided by mu" was set by me: the plan only says "ratio difference <= 1 %". On the sliding plateau q is about equal to mu, so dividing by q or by mu is almost the same; in the first two increments before sliding, q is smaller than mu, so dividing by mu is more lenient.

## Yardstick check (seven gates)
**V1 Dimension**: q is force / force, dimensionless; the difference of two q divided by mu is dimensionless. The same kind of quantity.
**V2 Null non-degenerate**: there is no null distribution. The read-out does not always pass: the `reset` leg differed by 10.4 % on `reg_f` in development (control, see the gates).
**V3 Null shape**: not applicable (the denominator mu is an input value, 0.2 or 0.3, never near 0).
**V4 Reachability**: marginal. In development `reset2` differed by 0.32 % on a and by 1.05 % on f (threshold 1 %); on b only `reset` was run in development (0.31 %), and `reset2` was not run.
**V5 Comparability**: both sides read the same input file, the same 20 increments, and the reaction force of the same top-face nodes. The normal force itself is not compared (plan: normal difference belongs to V10); the normal force of gpufe is about 2 % higher than FEBio, and whether this leaks into the ratio was not measured separately.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: effect known to be detectable: a rule with one step fewer (`reset` against `reset2`) differs by 10 % of mu in the first two increments of `reg_f`. A difference smaller than 0.1 % of mu is not interpreted.

## Gates and criteria (if the control fails, the result is void: end early and do not look at the main result)
- All four names must have exit code 0.
- The FEBio facts must be reproduced: on `reg_f`, the q of the first two increments of the dragging segment of shipped FEBio is 0.1269 and 0.2334 (within 0.001), and there are exactly 20 dragging increments. If it does not reproduce, the whole registration is void.
- Detection control: the difference of the `reset` leg on `reg_f` must be > 5 % (this read-out can see a rule with one step fewer). If this does not hold, the whole registration is void.
- The `dirty_gpufe` of the source record will be true: `gpufe/verify/v17g_hold_restart.py` has uncommitted changes from another line of work, and this program does not read it.

## Background consistency (what this prediction must agree with)
- docs/GPUFE_VERIFICATION_PLAN.md: consistent. Plan section 5 says "FEBio resets once more at the first line search (derived from reading the code, not measured)"; this time it is measured.
- results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md: consistent. V11 recorded that the ratio of shipped FEBio is low on 6 decks, with the cause written as "inferred".
- results/gpufe_verify/v2/v17h_block_slip_onset.json: consistent. The friction plateau of shipped FEBio changes with the increment count (0.93 against 0.64), while the version with stick memory does not.
- results/gpufe_verify/v2/GPUFE_V12_CONCLUSION_AUDIT.md: consistent. The drift of shipped FEBio in the holding segment is proportional to the increment count, consistent with "a new stick point at every increment".

## Predictions in advance (record right and wrong)
The predictions come directly from development computations with the same parameters.
1. Whole-registration verdict: fail. `reset2` passes on `reg_a` (about 0.3 %), passes on `reg_b` (not run before, predicted about 0.3 %), and differs by 1.0 % to 1.1 % on `reg_f`, which fails; the difference lies on the sliding plateau, not in the first two increments.
2. The q of `reset2` in the first two increments of `reg_f` is within 0.001 of FEBio (0.127, 0.233).
3. `reset` differs by about 10 % on `reg_f` and fails; it passes on a and b.
4. `rmap`: `reg_a` passes (about 0.4 %); `reg_b` fails (about 19 %, because the FEBio with stick memory itself drops to 0.24 in the last few increments); `reg_f` is not computable (that FEBio did not finish).
5. All gpufe computations converge to t = 1.

## What cannot be claimed
- We cannot say "the friction difference between gpufe and FEBio has been fully explained": only the force ratio of three small decks was tested; the normal force difference (V10) is not included.
- We cannot say "the second reset of FEBio is a program error": here we only measure that "with this step added, gpufe agrees with FEBio".
- We cannot extend the result of `rmap` against FEBio with stick memory to the formal windows: that FEBio did not finish on 5 of 8 of these small static decks, and the formal windows are dynamic steps whose convergence is recorded separately.
- The plan only describes pairing R. Pairing P and "using only the three decks with fixed increments" are deviations that I added, listed as a separate pending item.
- We cannot change the defaults or the thresholds. Restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v16_reg_a.json`, `v16_reg_b.json`, `v16_reg_f.json`, `v16_reg_readout.json`
- Log files `results/gpufe_verify/v2/logs/v16_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V16_CONCLUSION_AUDIT.md`
