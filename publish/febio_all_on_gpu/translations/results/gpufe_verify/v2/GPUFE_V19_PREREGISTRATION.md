<!-- translation of results/gpufe_verify/v2/GPUFE_V19_PREREGISTRATION.md; source sha256 ed68bbf0faf363cdd4331aeeee41c4bf3feca3a1bab8df096bb2c32886e89593 -->
# Pre-registration of GPUFE_V19

Written: 2026-12-14 01:05 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
Verification plan item V19: the gpufe results must be written in FEBio's plot-file format (`case.xplt`) and passed to the same programs that give the verdict on FEBio results (`methods/e03_mu_req.py`, `e04_dislocation.py`, `e05_compression.py`, `e07_interface_shear.py`). Then both solvers are judged with the same ruler, and the later items V20 and V21 can compare the verdict metrics.
Analogy: parts from two factories must be measured on the same gauge. First we check that the gpufe parts fit into this gauge, and that they are not squeezed out of shape when they go in.
This registration asks three things:
- A (the criterion written in the plan): when FEBio's own data goes through the gpufe file writer and is read back, is the output of the four verdict programs **exactly the same**?
- B: on FEBio's displacement field, do the stress and strain computed by the gpufe output program itself (`xplt_write.fields()`) agree with the stress and strain written by FEBio? Do the numbers of the verdict programs change because of this?
- C: when a real gpufe computation has plot-file output switched on, can the verdict programs read it? Does switching on the output change the computation itself?

## Data and construction (fixed in advance)
- Code: `gpufe/` at commit `33610f4` (`xplt_write.py`, `verify/v19_plot.py`, `verify/v20_window.py`). Each command is run once through `gpufe/verify/regrun.sh`, GPU 0, 2 CPU threads. FEBio is not run.
- Three FEBio cases (none of them was used during development; development used only the p014 extension window, the p062 full tied run, and two short cases with only 5 states):
  - T: `human_study/al_v2/physio_fix/p063_gpu3` (tied, one computation with six directions, moment control; e03 will run).
  - F1: `human_study/al_v2/pilot_mu03rN/p038/w_extension` (friction, extension window).
  - F2: `human_study/al_v2/pilot_mu03rN/p093/w_flexion` (friction, flexion window).
- A: `v19_plot.py roundtrip <case> v19a_T|v19a_F1|v19a_F2`.
- B: `v19_plot.py recompute <case> v19b_T|v19b_F1|v19b_F2`. The nodal displacements of every FEBio state are put into the gpufe model built from the same input file. `fields()` computes the stress and the Lagrange strain. These are written to a file, read back and given to the verdict programs.
- C: four gpufe computations, with the same settings as V21A / V22 (default options):
  - `v20_window.py <case.feb of T> 3000 v19c_T_plot plot=1` and `... v19c_T_noplot`;
  - `v20_window.py <case.feb of F1> 3000 v19c_F1_plot plot=1` and `... v19c_F1_noplot`;
  - then `v19_plot.py gpufe <computation folder> <case> v19c_T|v19c_F1`, and `v19_plot.py onoff v19c_T_plot v19c_T_noplot v19c_T`, `... v19c_F1`.
  - These four are new computations (new labels). They are not reruns of the registered computations of V21A or V22. Speed is not assessed again.

## Read-outs (fixed in advance)
- A: after the written file is read back, the dictionary, the blocks, and every array of every state are bit-for-bit identical to the original file (`file_same`). The outputs of the four verdict programs (three for non-tied cases), converted to JSON text, are identical (`provenance` and the folder name `case` are not compared).
- B: for every number in the verdict program output, compare |gpufe − FEBio|. Bound = max(1 % × |FEBio value|, 3 × N). N is the "storage precision noise": the displacements in the plot file are only single precision. Add one more rounding error of the same size to the displacements (uniformly distributed within ± half a single-precision step, random seed fixed at 19). The largest change of the numbers of the same quantity (same program, same key name) is N. In addition, report block by block the largest difference of stress and strain, and the noise measured in the same way (report only, no threshold).
- C: the verdict programs run to the end and each has non-zero numbers. The `cage_translation_tied_mm` of e04 and the slip in the computation report (mean cage node displacement minus mean C4 endplate node displacement, taken at the evaluation time used in e04) differ by ≤ 1e-6 mm. For the two computations with output on and off: the increment times are identical, the iteration count of every increment is identical, and the C3 position and rotation and the mean cage / C4 displacements differ by ≤ 1e-9 (mm, rad). The verdict numbers of gpufe and FEBio are written side by side in the report **as a record only, with no verdict** (that is the question of V20 and V21).

## Ruler verification (seven checks)
**V1 Dimension**: A compares the output of the verdict programs itself (the same kind of quantity). B compares the same number of the same verdict program, and the bound has the same unit. In C, the slip is in mm on both sides, with the same definition (e04 line 176). The question is "does the verdict program see the same thing", and this is what the read-out measures.
**V2 Null not degenerate**: In A, the controls move the stress, the strain and the displacement each by one single-precision step. The output must change. During development all three changed (p014 extension, p062 full tied run). In the short cases with only 5 states, e03 and e04 have no numbers at all, so "identical" is empty there, and the displacement control is also not caught. Therefore the pass condition adds: "every program must have numbers, every control must be caught, and every program must react to at least one control". The bound of B is not a constant: the noise N is measured for each quantity.
**V3 Null shape**: This is not a statistical test, and there is no distribution. A degenerate denominator (the FEBio value is 0 or of order 1e-6) appeared during development ("relative difference 1" was in fact 0 against 1e-12). Therefore B does not use a pure relative difference; when the value is small, 3 × N takes over.
**V4 Reachability**: A is reachable: writing and reading use the same block definitions, and during development two cases were bit-for-bit identical. B is reachable: during development the stress and strain differences of every block were 0.83 to 1.17 times the noise (this is the single-precision storage error), and the worst verdict number was 0.37 times its bound (`net_twist_Nmm` of p014 extension). The threshold 1 % was set by me before I looked at the registered cases; it is one fifth of the 5 % threshold of V20. The N of 3 × N is given by measurement, not back-calculated from results. The 1e-9 of C is reachable: during development the difference of two runs of the same input was of order 1e-12 (caused by the GPU summation order), and the difference between output on and output off was of the same order.
**V5 Comparability**: On both sides of A and B, the case, the verdict programs, the input file and the log file are the same; only the plot file differs. The two computations of C (on / off) differ only by `plot=1`.
**V6 Composite score**: Not applicable (there is no weighted sum).
**V7 Scale contrast**: The control of B follows item 4 of section 2 of the plan: multiplying the gpufe stress by 1.02 as a whole (2 times the threshold) must be flagged in the programs that read stress (e03, e04, e07), and multiplying by 1.005 (half the threshold) must not flag any extra number. The same holds for the strain (e05). The known detectable effect is this 2 %. A has no middle zone: different means fail.

## Gates and criteria (if a control fails, the run is void: end early and do not look at the main result)
- Gate: if `regrun.sh` refuses to run (registration not committed, `gpufe/` differs from HEAD, preflight fails), the run does not count as run. If the FEBio output of a case has a program with no numbers at all, that case is void (write "cannot be judged"), and choosing another case needs a new registration.
- A passes for each case: `file_same`, the output of every program is identical, every program has numbers, all three controls are caught, and every program reacts to at least one control.
- B passes for each case: 0 flagged numbers (including 0 structural differences), every program has numbers, and all four controls behave as expected.
- C passes for each case: the `gpufe` mode passes, and the `onoff` mode passes.
- Overall verdict: only when all three of A, all three of B and both of C pass, write "pass" and record V19 as pass. If any one of A fails, V19 is "fail". If all of A pass but B or C fail, V19 is written as "fail", and it is stated whether the problem is in the output program (B) or in the path of the real computation (C).
- The thresholds (exactly identical, 1 %, 3 × N, 1e-6 mm, 1e-9) are frozen before the run and do not move with the results.

## Consistency with background (whom this prediction must agree with)
- `docs/GPUFE_VERIFICATION_PLAN.md`: consistent. The criterion of the plan for V19, "feeding FEBio data must give the same result as the original", is A. B and C are extra checks and do not relax A. The injected size of the controls follows item 4 of section 2.
- `results/gpufe_verify/v2/v19_roundtrip_dev_p062full.json`: consistent. Development result (p062 full tied run, 261 states): bit-for-bit identical, the outputs of the four programs identical, all three controls caught.
- `results/gpufe_verify/v2/v19_recompute_dev2_p014ext.json`: consistent. Development result (p014 extension): 0 flagged, the four controls as expected, the differences of the blocks are 0.83 to 1.17 times the noise.
- `results/gpufe_verify/v2/v19_recompute_dev_p062full.json`: open. This file is from the old read-out (pure relative difference). The largest relative differences of e03, e04, e05 are 4e-7, 4e-5, 3e-7; e07 shows "relative difference 1" at states where the stress is near 0 (degenerate denominator). The new read-out has not yet been run on a full tied run, so T is the first time.
- `results/gpufe_verify/v2/v19_gpufe_dev2_p062gp.json`: consistent. Development result: the gpufe computation of the p062 full tied run (961 iterations, the same as with output off) can be read by all four programs, and the e04 displacement differs from the report by 1e-14 mm.
- `results/gpufe_verify/v2/v19_onoff_dev_p014.json`: consistent. Development result: 312 iterations each with output on and off, largest difference 1.8e-12.
- `results/gpufe_verify/v2/GPUFE_V3_CONCLUSION_AUDIT.md`: consistent. V3 has already verified the material stress on a single element (1e-6). B is the version on the whole model, through the output program, and does not replace V3.
- `human_study/DECISIONS.md`: consistent. Restriction R04 stays. A pass of V19 does not lift R04, and does not make the gpufe verdict numbers usable.

## Predictions made in advance (right or wrong, both are recorded)
- All three of A pass: 95 %.
- All three of B pass: 75 %. The most likely error: F2 (p093 flexion) has rebound and large slip, and the stress gradient in the elements at the contact edge is large. Some verdict numbers among the six directions of T are small differences (`net_twist_Nmm`), and whether the noise bound is enough is seen for the first time.
- Both of C pass: 85 %. The most likely error: the whole computation of F1 takes about 13 minutes and two thousand iterations. If the two computations (output on / off) take different branches at some contact switch point, the iteration counts differ (that is a rounding sensitivity of the computation itself and not a problem of the output, but by the criterion it still counts as fail and must be checked separately).

## What must not be said
- Do not say that the gpufe verdict numbers agree with FEBio: C only proves that the files can be read, and the numbers side by side are only a record. That is V20 and V21.
- Do not say gpufe is "verified" or can be used to rank or to give verdicts: R04 stays.
- Do not say the output covers all content of the FEBio plot file: it writes only the nodal displacement, the element stress and the element Lagrange strain (the four verdict programs read only these three). Contact-surface variables, rigid-body reaction forces, node coordinates and connectivity are not written.
- Do not say that e03 works on gpufe for all tied cases: T is moment-controlled. Tied cases with rotation control, driven by a joint, must read `drive.txt`. gpufe has no joint and does not write this file (V20 has to handle this).
- The stress of B is computed on the FEBio displacement field. Do not say "the stress solved by gpufe agrees with FEBio".
- The 3 × N in the bound covers only the single-precision storage error. It must not be used to absorb differences from other sources.

## Output
`results/gpufe_verify/v2/v19_roundtrip_v19a_{T,F1,F2}.json`, `v19_recompute_v19b_{T,F1,F2}.json`, `v20_window_v19c_{T,F1}_{plot,noplot}.json`, `v19_gpufe_v19c_{T,F1}.json`, `v19_onoff_v19c_{T,F1}.json`, `logs/v19*.{before,after}.txt`, `GPUFE_V19_CONCLUSION_AUDIT.md`.
