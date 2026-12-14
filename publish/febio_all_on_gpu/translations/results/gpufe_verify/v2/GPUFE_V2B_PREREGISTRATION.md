<!-- translation of results/gpufe_verify/v2/GPUFE_V2B_PREREGISTRATION.md; source sha256 b80d3cf599ca2d1dd6e0a9101e231f22fc4e852427667413d88081bc5bfc57c0 -->
# Pre-registration of GPUFE_V2B

Written: 2026-12-14 15:41 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
V2b of the verification plan (`docs/GPUFE_VERIFICATION_PLAN.md`): "same contact resultant". In the same deformed state, how much does the force computed by the contact formulation of our own GPU solver gpufe differ from the force FEBio reports itself? The threshold of the plan is ≤ 5 % (a tolerance set by the PI, not to be changed).

Picture: two people measure the same sponge under pressure. Never mind who pressed the sponge into that shape. Give both people the same "pressed-down shape" and ask whether the total force they compute, and the place where the force acts, are the same. This question tests the formulation only. It does not test the solving.

Why now: the second registration of V20 did not pass (通過). While we looked for the cause, we found that gpufe computes contact at the "corner points of the face", and FEBio computes it at the "integration points inside the face". After that, gpufe got two options (both off by default). The plan says for V10: "quantified by V2b, and the Gauss formulation is ported only if a threshold is exceeded". The options now exist, so V2b must be measured formally once: how much each of the three methods differs.

Three methods (all use the FEBio penalty form `auto_penalty_modulus='febio'`, penalty rounding width 1e-5 mm, which is the value used in the window runs):
- `nodes`: compute at the nodes of the slave surface (solver default).
- `gauss_master`: compute at the integration points of the slave surface, with the thrust along the normal of the master surface (`contact_points="gauss"`).
- `gauss_slave`: compute at the integration points of the slave surface, with the thrust along the normal of the slave surface itself, the way FEBio does it (add `contact_normal="slave"`).

The three methods are judged separately. Whether "passes only when an option is on" counts as passing V2b is the PI's decision (precedent: V7 of pending item 52). I will list it as a separate question and will not record it as a pass myself.

Differences from the text of the plan (a reason for each):
1. The plan says "FEBio reruns with rtol > 0". This time there is no rerun. Reason: we compare the contact forces of both sides on "the same displacement field". Both numbers are determined only by that displacement field. Whether FEBio converged to equilibrium does not affect this comparison.
2. The plan says "per interface". This time we judge only the two sliding interfaces of the cage upper and lower surfaces against the endplates. The other two kinds of interface cannot be judged. We only record them and do not judge them:
   - Tied interface: the FEBio output file has no force for it. It can be seen only indirectly (whether the gpufe sliding force plus the tied force add up to near zero in the FEBio state).
   - Facet joint: FEBio uses the augmented Lagrangian, the multipliers are not in the output file, and the force cannot be rebuilt from the same state.
   So even if this passes, it is only a part of V2b. The rest stays unverified.

## Data and construction (fixed in advance)
- FEBio data (read-only, not rerun): platform `human_study/al_v2/tied_cov_split/<design>/` (the coverage set of the tied class). For each design we use the t 2.0 state of the parent run (the moment the tie forms, used only for the item that is not judged) and the output files of the two restart windows `w_flexion` and `w_extension`.
- Eligible designs (we look only at whether files exist, never at any value): designs gpufe has not touched (excluding p000 p010 p012 p037 p039 p046 p121 p131 p137), and for which the parent run and both windows have `case.xplt` and `case.feb`. There are 34 of them.
- Selection: sort the eligible designs by number and take 1 of every 3 starting from the first. This gives 12: p005 p016 p020 p030 p034 p044 p080 p090 p098 p106 p119 p141 (folders p005_gpu5 p016_gpu5 p020_gpu3 p030_gpu5 p034_gpu5 p044_gpu5 p080_gpu6 p090_gpu6 p098_gpu6 p106_gpu6 p119_gpu6 p141_gpu6). We do not touch the other 22 this time. They are kept for a possible registration after V20.
- States: all states with t ≥ 3.5 in the output file of each window (the t 3.5 repeated in a restart file counts only once).
- Program: `gpufe/verify/v02b_contact_resultant.py <parent run folder> <window> <name>`. It feeds the FEBio displacement field into gpufe and computes each of the three methods once. For each state and each face:
  - F_g: the resultant force (N, three components) that the gpufe sliding contact formulation exerts on the cage face nodes.
  - F_f: the `contact force` (net contact force of the face) that FEBio outputs for that face.
  - M_g, M_f: the resultant moment about the face centre c. On the FEBio side we use the `contact traction` of each facet times the facet area, placed at the facet centre.
  - e_F = |F_g − F_f| ÷ |F_f|; e_M = |M_g − M_f| ÷ max(|M_f|, |F_f|·r_g). r_g is the radius of gyration of the area about the face centre (about 5 mm). The denominator uses max so that it does not degenerate when the resultant passes exactly through the face centre and |M_f| is close to zero. In that case e_M means "the pressure centre is off by this percentage of r_g".
- Control (sensitivity): the development window p131 extension (`tied_cov_split/p131_gpu6`, a hard-face design), with the same program, name `v2b_ctl_p131_extension`.
- Execution: `gpufe/verify/v02b_lane.sh` (through `regrun.sh`, each name run only once: `v2b_ctl_p131_extension`, `v2b_<design>_<window>` 24 in total, `v2b_read`). GPU 0, one at a time. A name that was interrupted is not rerun, and that window is recorded as missing.
- The program and this file are in the same commit. When it runs, `gpufe/` must equal HEAD (`regrun.sh` blocks it otherwise).

## Read-out (fixed in advance)
The read-out program is `gpufe/verify/v02b_read.py v2b v2b_ctl_p131_extension <12 designs>`, and it is the only judge. The constants are written at the top of the program:
- Unit: one face of one window of one design, 12 × 2 × 2 = 48 units in total.
- Counted states: |F_f| ≥ 5 N, and the read-in self-consistency check (the sum of facet traction times area, against the FEBio `contact force`, relative difference) ≤ 0.01.
- Counted units: at least 6 counted states.
- Verdict for each method:
  - "pass (通過)": for all counted states of all counted units, e_F ≤ 0.05 and e_M ≤ 0.05.
  - "fail (不通過)": any one exceeds.
  - "not computable (算不出)": a report is missing, a gate does not pass, the control does not pass, or the counted units are fewer than 80 % of 48 (fewer than 39).
- Also recorded, not part of the verdict: the largest e_F and e_M of each method and where they are; the units that were not counted; the forces of the facet joints on both sides; the resultant of tied plus sliding (the cage imbalance).

## Ruler checks (seven gates)
This is not a statistical test. Each cell is one definite number against one fixed line.

**V1 Dimension**: the question asks about the contact resultant force and moment. What is read is the resultant force (N against N) and the resultant moment (N·mm against N·mm), and the ratio is dimensionless. The second denominator of e_M, |F_f|·r_g, is also in N·mm. The same kind of quantity.
**V2 Null non-degeneracy**: there is no null distribution. The control is "can this program see a wrong formulation". During development `nodes` on hard-face designs had e_F from 0.08 to 0.70 (p137 flexion, report `v02b_dev_p137_flexion.json`). It is neither constant nor zero.
**V3 Null shape**: not applicable (there is no distribution). Handling of a degenerate denominator: e_F excludes states with small force by the 5 N floor; the denominator of e_M is max(|M_f|, |F_f|·r_g), which does not get close to zero.
**V4 Reachability**: reachable. Development window p137 flexion: `gauss_master` has a largest e_F of 0.017 and a largest e_M of 0.008; `gauss_slave` has 0.012 and 0.007. The 5 % threshold was set by the PI in the plan and is not defined by this result.
**V5 Comparability**: both sides use the same displacement field, the same face and the same face centre. Only the formulation differs. The FEBio moment is approximated at the facet centres (the distribution inside a facet is not seen), and the error is of second order in the facet size. The read-in self-consistency check was 6e-5 to 7e-4 during development, more than 70 times smaller than the threshold.
**V6 Composite score**: not applicable (there is no weighted sum; force and moment each go against the threshold).
**V7 Scale contrast**: a known detectable effect: `nodes` on hard-face and mixed-face designs has a force difference of 15 % to 145 % (development: p131, p121, the table in the V20 section of `results/gpufe_verify/VERIFICATION.md`). The 5 % threshold is one third to one twenty-ninth of it. If a difference is smaller than the level of the read-in self-consistency error (0.001), we can only say "no difference seen". We cannot say "exactly the same".

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- Gate 1 (construction): in each report, the slave node set of that one gpufe contact equals the node set of that FEBio face (three methods × two faces, all 6 items correct). If it fails, all three methods are "not computable".
- Gate 2 (control, sensitivity): in the control report, `nodes` has at least one counted state with e_F > 0.05. If it fails, all three methods are "not computable" (this means the program cannot see a known difference).
- Gate 3 (completeness): all 24 reports are present. Any missing report gives "not computable".
- Criteria: see "Read-out". The threshold 0.05, the floor 5 N, 0.01, 6 states and 80 % will not be changed after we see the results.

## Background consistency (whom this prediction must agree with)
- results/gpufe_verify/VERIFICATION.md (section V20, force table on FEBio states): consistent. The table says `nodes` differs a lot on hard faces and the integration-point methods differ by less than 0.3 N. This time we measure the same thing formally, with designs not seen before and with moments added.
- docs/GPUFE_VERIFICATION_PLAN.md (rows V2b and V10): consistent. The plan wrote in advance that the nodal and Gauss formulations and the normal difference would cause differences. This time we measure how large it is.
- results/gpufe_verify/v2/GPUFE_V20B_CONCLUSION_AUDIT.md (second registration of V20, fail): consistent. That one compared the verdict read-outs after solving. This one compares the formulation on the same state. Today's development already saw that "the formulation agrees on the FEBio state" does not mean "the read-outs agree", so the result of this registration cannot be used to change the verdict of V20.
- results/gpufe_verify/v2/v02b_dev_p137_flexion.json (the development trial run of this program): consistent, and it is the basis of the prediction.

## Predictions made in advance (right or wrong, both recorded)
- `nodes`: fail (95 % confidence). On hard-face designs e_F will reach 0.3 or more.
- `gauss_master`: pass (75 % confidence). The most likely way to fail: for some design the normals of the two faces differ a lot, and e_F or e_M exceeds 0.05.
- `gauss_slave`: pass (85 % confidence). The largest e_F is below 0.02.
- 44 or more counted units (70 % confidence). During flexion the lower surface, and during extension one of the faces, may have a force below 5 N, so the whole unit is not counted.

## What must not be said
- Do not say "the gpufe contact is the same as FEBio". We test only two sliding interfaces, only without friction, and only window states of the tied class. The tied interface, the facet joint and friction are not tested.
- Do not say "so the verdict read-outs computed by gpufe will be the same as FEBio". Today's development already saw the opposite case (the formulation agrees, and the read-out still differs by 4 % to 8 %). The verdict of V20 does not change because of this.
- Do not say "V2b passes". Even if a method passes, it is only a part of V2b of the plan, and for a pass of a method other than the default, the PI decides whether it counts.
- Do not use this to lift restriction R04 or to change a capability label.
- Do not say the default method (`nodes`) is "wrong". It is another way of discretising, and on soft-face designs it is close to FEBio. This time we measure only how much it differs from FEBio on the same state.

## Output
- `results/gpufe_verify/v2/v02b_v2b_<design>_<window>.json` (24 files), `v02b_v2b_ctl_p131_extension.json`, `v02b_v2b_readout.json`.
- Run logs `results/gpufe_verify/v2/logs/v2b_*` (not in the repository).
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V2B_CONCLUSION_AUDIT.md` (written after the run, and `postflight --check` must pass).
