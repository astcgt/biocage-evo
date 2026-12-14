<!-- translation of results/gpufe_verify/v2/GPUFE_V2B2_PREREGISTRATION.md; source sha256 d56f6d4ea073a57a54c5af5c8025cb4eaf58e3c46b37aa8e31dbf8db60daf313 -->
# Pre-registration of GPUFE_V2B2

Written: 2026-12-14 16:49 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
V2b of the verification plan: "same contact resultant". In the same deformed state, how much do the resultant force and moment computed by the gpufe contact formulation differ from what FEBio reports itself? The threshold is ≤ 5 % (a tolerance set by the PI, not to be changed).

This is the **second registration** of V2b. The first one (`GPUFE_V2B_PREREGISTRATION.md`) was judged not computable (算不出) (`GPUFE_V2B_CONCLUSION_AUDIT.md`): only 16 of 48 units could be counted. The cause was that when I chose the data I checked only whether the files existed, and I did not first check how far the FEBio windows ran. The question, the program, the three methods, the quantities of each state (e_F, e_M) and the threshold are all the same as in the first one. They are written in the first registration and are not copied again here.

The picture is the same: give two people the same "pressed-down shape" and ask whether the total force they compute and where it acts are the same. This time we first count which photos actually show something, and then we test.

## Differences from the first registration (a reason for each)
1. **The units to be judged are fixed in advance.** The first one used the rule "at least 80 % of the 48 units can be counted", and the result was that the data were not enough. This time we first use the FEBio-files-only program `gpufe/verify/v02b_febio_facts.py` to count which units can be counted (at least 6 states with a sliding force ≥ 5 N, and read-in self-consistency ≤ 0.01; these two rules are the same as the counting rules of the first one), and the list is written in this file. The rule becomes "every unit on the list must be counted". If even one is missing, the tools are inconsistent, and the verdict is not computable.
2. **Change the designs.** The 12 designs of the first one are not used again. The designs this time are chosen from the 22 that the first one did not touch, as described below.
3. **Everything else is unchanged**: the threshold 0.05, the floor 5 N, 0.01, 6 states, the control and the gates.

Things to state clearly (we cannot pretend afterwards that we did not know):
- The new read-out mode has already been trial-run on the data of the first registration (used as a test tool, not as a verdict). On the 16 countable units, `nodes` fails (15 units exceed 5 %), and both integration-point methods pass (largest e_F 0.039 and 0.015). So the prediction this time is almost certain. Its value is to confirm it formally once, with designs not touched before and with a list fixed in advance.
- During testing I ran the read-out program twice directly on the name of the first registration, and the read-out file was overwritten for a while. After that it was restored to the content of the registered run (checked to be identical). From now on, tests always use other names.

## Data and construction (fixed in advance)
- FEBio data (read-only): platform `human_study/al_v2/tied_cov_split/`, the same set as in the first one.
- How the designs are chosen (V20 first): among the 22 designs the first one did not touch,
  - First remove those with parameters identical to a design already used: p049, p089 (identical to p141).
  - Then remove the designs in the list of the second tied batch of the platform (TIEDCOV2, the 32 designs of `results/method/slipout/TIEDCOV2_PREREGISTRATION.md`). Those are kept for a possible registration after V20 and are not touched this time.
  - Among the remaining designs, those with at least one countable unit: p087, p091, p108, p136 (folders p087_gpu6, p091_gpu6, p108_gpu6, p136_gpu6). All four are used.
- Unit list (12 units; from `results/gpufe_verify/v2/v02b_facts_reserve.json`, sha256 `891dee37c9465c3b5cca6f316f4f98dbfa76ae1c71427482ee03b050d0b17155`):
  - p087 extension: upper surface, lower surface (7 states each, force 42 to 71 N)
  - p091 flexion: upper surface, lower surface; p091 extension: upper surface, lower surface (8 states each; upper surface 56 to 93 N, lower surface 3 to 8 N, and each lower surface has 7 states at 5 N or above)
  - p108 flexion: upper surface, lower surface; p108 extension: upper surface, lower surface (17 states each; upper 11 to 28 N, lower 4 to 13 N)
  - p136 extension: upper surface, lower surface (11 states; upper 11 to 24 N, lower 5 to 14 N)
  - p087 flexion (4 states) and p136 flexion (2 states) are not on the list: the FEBio windows stopped too early. The program still computes them, but we only record them and do not judge them.
- The coverage must be stated honestly: in about one third of the designs in this set, the sliding interface of the cage face carries almost no force (the force goes through the tied interface). V2b cannot test such designs. Only the states that FEBio computed can be tested.
- Program: `gpufe/verify/v02b_contact_resultant.py` (the same as in the first one, unchanged). Read-out: `gpufe/verify/v02b_read.py v2b2 v2b2_ctl_p131_extension units=reserve p087 p091 p108 p136`.
- Control (sensitivity): the development window p131 extension, name `v2b2_ctl_p131_extension`.
- Execution: `V02B_UNITS=reserve gpufe/verify/v02b_lane.sh`, names `v2b2_ctl_p131_extension`, `v2b2_<design>_<window>` 8 in total, `v2b2_read`; through `regrun.sh`, each name run only once. GPU 0, one at a time.

## Read-out (fixed in advance)
- Counted states: |F_f| ≥ 5 N, and read-in self-consistency ≤ 0.01 (the same as in the first one).
- Verdict for each method:
  - "pass (通過)": for all counted states of the 12 units on the list, e_F ≤ 0.05 and e_M ≤ 0.05.
  - "fail (不通過)": any one exceeds.
  - "not computable (算不出)": a report is missing, a gate does not pass, the control does not pass, or any unit on the list has fewer than 6 counted states.
- Also recorded, not part of the verdict: the largest e_F, e_M and their positions; units not on the list; the forces of the facet joints; the cage imbalance.

## Ruler checks (seven gates)
This is not a statistical test. Each cell is one definite number against one fixed line.

**V1 Dimension**: the same as the first one: resultant force (N against N), resultant moment (N·mm against N·mm), and the ratio is dimensionless. The same kind of quantity.
**V2 Null non-degeneracy**: there is no null distribution. The control is "can this program see a wrong formulation". In the control report of the first one, the e_F of `nodes` reached 0.66 (`results/gpufe_verify/v2/v02b_v2b_ctl_p131_extension.json`). It is not constant.
**V3 Null shape**: not applicable (there is no distribution). The handling of a degenerate denominator is the same as in the first one (5 N floor; the denominator of e_M is max(|M_f|, |F_f|·r_g)). The unit with the smallest force on the list is the lower surface of p091 (3 to 8 N). States below 5 N are not counted, and the denominators of counted states are at 5 N or above.
**V4 Reachability**: reachable. On the data of the first one, the two integration-point methods had a largest e_F of 0.039 and 0.015 and a largest e_M of 0.010 and 0.009. The 5 % threshold was set by the PI in the plan.
**V5 Comparability**: both sides use the same displacement field, the same face and the same face centre; only the formulation differs. Of the 12 units on the list, 10 come from windows that did not reach t 4.0 (only the p108 flexion reached the end; the other windows stopped between t 3.62 and 3.97). What is compared is still the converged state FEBio wrote out, not the step at which it stopped.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: a known detectable effect: on the data of the first one, `nodes` had e_F up to 0.77, and 15 units exceeded 5 %. The 5 % threshold is one fifteenth of it. The difference of the integration-point methods (0.015 to 0.039) is more than one order of magnitude larger than the read-in self-consistency error (level 0.001), so it can be measured. A difference smaller than 0.001 can only be called "no difference seen".

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- Gate 1 (construction): in each report, the slave node set of the gpufe contact equals the node set of that FEBio face (all 6 items correct). If it fails, "not computable".
- Gate 2 (control): in the control report, `nodes` has at least one counted state with e_F > 0.05. If it fails, "not computable".
- Gate 3 (completeness): all 8 reports are present; the sha256 of the fact file recorded in the read-out file and the unit list must be the same as in this file (checked at audit time). If they differ, "not computable".
- Criteria: see "Read-out". No constant will be changed after we see the results.

## Background consistency (whom this prediction must agree with)
- results/gpufe_verify/v2/GPUFE_V2B_CONCLUSION_AUDIT.md (first one, not computable): consistent. The descriptive numbers of that one are the basis of the prediction this time. This time we change the designs and list the units in advance.
- results/gpufe_verify/VERIFICATION.md (section V20): consistent. The nodal method differs a lot from FEBio in force on hard-face designs, and the integration-point methods are close.
- docs/GPUFE_VERIFICATION_PLAN.md (rows V2b and V10): consistent. We measure the difference that the plan expected.
- results/gpufe_verify/v2/GPUFE_V20B_CONCLUSION_AUDIT.md: consistent. The formulation agreeing on the FEBio state does not mean the read-outs agree after solving. The result of this one cannot be used to change V20.

## Predictions made in advance (right or wrong, both recorded)
- `nodes`: fail (97 % confidence).
- `gauss_master`: pass (88 % confidence). The most likely place to fail: the lower surface of p091 (the force is only 5 to 8 N, so the relative difference can easily be large).
- `gauss_slave`: pass (92 % confidence).
- All 12 units are counted (97 % confidence; the list was counted with the same rule).

## What must not be said
- Do not say "V2b passes". We judge only two sliding interfaces. The tied interface and the facet joint have no FEBio numbers to compare. Even if the integration-point methods pass, it is only a part of V2b.
- If the default method (`nodes`) fails, this part of V2b is a fail for the default method. Whether "passes only when an option is on" counts is decided by the PI (precedent: item 52). I will not change the default myself and will not record it as a pass myself. The items that have already passed were all run with the default method.
- Do not say "so the verdict read-outs of gpufe will be the same as FEBio". The development of V20 already saw cases where the formulation agrees and the read-out still differs by 4 % to 8 %.
- Do not say this covers the whole tied class. There are only 4 designs and 12 units, and designs whose sliding interface carries no force cannot be tested.
- Do not lift restriction R04 or change a capability label.

## Output
- `results/gpufe_verify/v2/v02b_v2b2_<design>_<window>.json` (8 files), `v02b_v2b2_ctl_p131_extension.json`, `v02b_v2b2_readout.json`.
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V2B2_CONCLUSION_AUDIT.md`.
