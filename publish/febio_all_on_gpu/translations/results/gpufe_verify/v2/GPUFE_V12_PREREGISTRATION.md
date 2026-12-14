<!-- translation of results/gpufe_verify/v2/GPUFE_V12_PREREGISTRATION.md; source sha256 ce93cf6fe2179d1d012eba1564436b5f2ddd1897f273c3ae417475d5b018a5ea -->
# Pre-registration of GPUFE_V12

Written: 2026-12-14 18:35 (+0800). **This file was finished and committed before any computation that produces a conclusion was run.**

## Question and why we ask
Plan item V12: when a block is under a fixed tangential force (below the friction limit), it should stay stuck and not move; however long it is held, and however many steps it is split into, it should not drift.
This item bears directly on "does it slip out": if the solver itself creeps forward step by step, the slip of the cage will be computed too large.
The status column of the plan says "not passed: 0.03-0.06 mm at 0.9 uN", and gives the fix (return-mapped anchor, Wriggers 2006). Today the fix was made into the option `friction_anchor='return_map'` (default unchanged), and we test it formally once: does the default pass, does the option pass.

## Data and construction (fixed in advance)
Program `gpufe/verify/v12_stick_hold.py` (commit 52a9fa4; threshold `TOL=0.01` mm and increment counts `NS=(10, 20, 40)` are written in the program).
The deck comes from the block deck (`write` in `gpufe/verify/block_deck_v07.py`): the upper block (E_up) is pressed on a fixed lower block, mu 0.3, automatic penalty; a rigid plate on top is force-controlled, with normal force Fn and tangential force T = ratio x mu x Fn; static step.
Two load histories: `hold` (the tangential force is held fixed from t 0.5 to t 1) and `cycle` (the tangential force is switched on and off three times, with a final hold). Each is run with 10, 20 and 40 increments.
Four reports (Fn 6 N; development and verification used 4 N before, and gpufe has not run 6 N):
- `reg_E10_r05`: `E=10 ratio=0.5 Fn=6`
- `reg_E10_r09`: `E=10 ratio=0.9 Fn=6`
- `reg_E650_r05`: `E=650 ratio=0.5 Fn=6`
- `reg_E650_r09`: `E=650 ratio=0.9 Fn=6`
Four gpufe legs: `shipped` (all shipped defaults); `narrow` (`res_abs='deck'`, `contact_delta=1e-5`); `rmap` (shipped defaults plus `friction_anchor='return_map'`); `rmap_narrow` (`narrow` plus the same option).
Execution: `gpufe/verify/regrun.sh`, GPU 0, `OMP_NUM_THREADS=2`; names `v12_reg_E10_r05`, `v12_reg_E10_r09`, `v12_reg_E650_r05`, `v12_reg_E650_r09` (each runs once), and finally `v12_read`
(`v12_stick_hold.py read reg reg_E10_r05 reg_E10_r09 reg_E650_r05 reg_E650_r09`).

## Read-outs (fixed in advance)
x = the position of the rigid plate along the direction of the tangential force.
- `drift` = x(1.0) - x(0.5) (the holding segment of the hold history).
- `ratchet` = x(0.9) - x(0.5) (the third load to full load of the cycle history against the first); `hold` = x(1.0) - x(0.9).
- `spread_over_n` = the maximum difference of x(1.0) of the hold history among the three increment counts.
A leg "passes" on a report = all six computations converge to t = 1, all |drift|, |ratchet|, |hold| <= 0.01 mm, and spread_over_n <= 0.01 mm. If a computation does not converge, record "not computable (算不出)".
Leg verdict = pass only if all four reports pass; if one is not computable, the result is not computable.
Verdict of the whole registration = the `shipped` leg. The other three are listed separately, with their settings stated.
The numeric threshold for "independent of the increment count" (spread <= 0.01 mm) was set by me: the plan only says "independent of the increment count" and gives no number; I take the same value as the drift threshold.

## Yardstick check (seven gates)
**V1 Dimension**: displacement difference (mm) against displacement threshold (mm). The same kind of quantity. The elastic displacement is not counted (drift is the difference over the holding segment).
**V2 Null non-degenerate**: there is no null distribution. The read-out is not always 0: the drift of FEBio 4 on the same decks is 0.002 to 0.46 mm (fact table).
**V3 Null shape**: not applicable (a difference against a fixed threshold, no denominator).
**V4 Reachability**: reachable. On the development deck (E 10, 0.9, Fn 4) the drift with the option on is below 0.0005 mm. The threshold 0.01 mm already exists on the platform (NUM-13).
**V5 Comparability**: the comparison object is the exact answer "stuck, no motion", not FEBio. The FEBio numbers are only listed.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: effect known to be detectable: on the development deck the drift of the default algorithm is 0.026 to 0.077 mm (2.6 to 7.7 times the threshold). A difference smaller than 0.001 mm (one tenth of the threshold) is not interpreted.

## Gates and criteria (if the control fails, the result is void: end early and do not look at the main result)
- All five names must have exit code 0.
- Control (can this program see drift?): the drift of FEBio 4 on the hold history of `reg_E10_r05` must reproduce the fact table (0.114, 0.228, 0.456 mm, within 0.001). If it does not reproduce, the whole registration is void.
- Why FEBio is not used as the gate: when FEBio 4 runs without stick-memory, it takes a new anchor at every increment and drifts by nature (`results/gpufe_verify/v2/v17h_block_slip_onset.json`); on the group `E=10 ratio=0.9 Fn=6` it cannot even finish (fact table). The truth is "no motion".
- The default path is not changed by this option: all five gates pass; the two decks that can be reproduced bit for bit are bit-for-bit identical to the registered `v07_T_a` and `v07_F_a` (`results/gpufe_verify/v2/v07_repeat_dev_v12_T.json`, `v07_repeat_dev_v12_F.json`).

## Background consistency (what this prediction must agree with)
- docs/GPUFE_VERIFICATION_PLAN.md: consistent. The plan says the current algorithm drifts 0.03 to 0.06 mm at 0.9 uN, and names the return-mapped anchor as the fix.
- results/gpufe_verify/v2/v12_dev_E10_r09b.json: consistent. On the development deck (Fn 4) the default drifts 0.026 to 0.077 mm and the option is below 0.0005 mm.
- results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md: consistent. V11 tests "keeps sliding", V12 tests "stays stuck"; with the option on, the sliding ratio stays within 1 % (`results/gpufe_verify/v2/v11_dev_rmap_f.json`, development).
- results/gpufe_verify/v2/v17h_block_slip_onset.json: consistent. The behaviour of FEBio taking a new anchor at each increment has been recorded before.

## Predictions in advance (record right and wrong)
These predictions come from the development deck (Fn 4, E 10, 0.9); they are not independent.
1. Whole-registration verdict: fail (`shipped` fails on `reg_E10_r09`, with a drift of 0.02 to 0.10 mm that grows with the increment count).
2. `shipped` passes on the two E 650 reports (a hard block hardly slides locally), and also passes on `reg_E10_r05`.
3. `narrow` goes in the same direction as `shipped` (E10, 0.9 fails).
4. `rmap` and `rmap_narrow` pass on all four reports: |drift|, |ratchet|, |hold| <= 0.001 mm, spread <= 0.001 mm.
5. All computations converge to t = 1.

## What cannot be claimed
- We cannot record the "pass" of the `rmap` leg as an item pass: the item verdict looks only at the shipped default. Whether to make the option the default is the PI's decision; changing the default means V11 and the gates must be confirmed again with the new default.
- We cannot say "the slip of the formal decks was overestimated by X": these are small blocks, static steps, force control. The formal decks are dynamic steps; how much the current algorithm drifts on the formal decks has not been measured.
- We cannot say "FEBio drifts, so the platform verdict is wrong": the formal FEBio decks have stick-memory on; the FEBio here has it off.
- We cannot say this is an independent verification: the decks are of the same kind as the development decks, with only the normal force and the stiffness changed.
- We cannot change the defaults or the thresholds. Restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v12_reg_E10_r05.json`, `v12_reg_E10_r09.json`, `v12_reg_E650_r05.json`, `v12_reg_E650_r09.json`, `v12_reg_readout.json`
- Log files `results/gpufe_verify/v2/logs/v12_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V12_CONCLUSION_AUDIT.md`
