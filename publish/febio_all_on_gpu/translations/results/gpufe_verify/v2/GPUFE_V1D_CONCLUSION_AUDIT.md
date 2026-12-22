<!-- translation of results/gpufe_verify/v2/GPUFE_V1D_CONCLUSION_AUDIT.md; source sha256 3caf2d2fdb63049ce16f4fd98f1cf11091b3c1538d47b1aa4d14b08aaeee05c6 -->
# GPUFE_V1D conclusion audit

**Audit time**: 2026-12-22 09:46 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V1D_PREREGISTRATION.md
**Verdict**: pass (通過)

## Conclusion sentence

The three parts of V1 that were not yet done all pass on the hold-out input files. Stage switching: 27 input files, 12610 increments, 611300 comparisons; the settings that gpufe actually switched on at each increment are the same as those that the input file requires, 0 differences; all applicable deliberately wrong controls are reported. Tag audit: the 121 input files have no defect and no tag of unknown origin. Mesh: 110 computation folders; the node coordinates (28.08 million, bit for bit in single precision), element connectivity (14.95 million elements) and springs (7150) that FEBio wrote into the output files are the same as what gpufe read, 0 differences.
Plan item V1 is still DEV: the points of the load curves, the node sets and the surfaces have no FEBio output to compare against, and in addition "raise an error if not supported", which is outside the plan, was added today; these two matters need a decision by the PI.

## 1. Method

- Physical quantity measured by the instrument: the setting values that gpufe holds at each increment (penalty scale, friction coefficient, rigid body force in N and N·mm, rigid body position in mm, mask of fixed nodes, tolerances and so on); the mesh that gpufe read (coordinates in mm, numbers); the classification of each tag of the input files.
- Physical quantity of the truth / comparison object: the same quantity, the value that the test program computes itself from the XML of the input file (stage switching); the mesh that FEBio wrote into the output file (coordinates in mm single precision, numbers); the tag classification table.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: a deterministic check that compares value by value, with no sampling distribution and no denominator; the verdict is that the number of differences equals 0.

- Sample size: n = 27 input files (stage switching: 6 friction, 8 tied, 1 insertion file of the 8-cycle set, 1 old format, 6 load windows of hold-out designs, 3 windows with joints, 2 8-cycle windows); 121 files (tag audit); 110 computation folders (mesh). Each of the three registered names `v01d_reg_tags`, `v01d_reg_mesh`, `v01d_reg_switch` was run once, and all exit codes are 0.
- Coverage: number of stage switching comparisons by category: rigid body type 151320, rigid body force 151320, penalty scale 79860, friction coefficient 75660, prescribed rigid body position and orientation 73280, increment time / dynamic or static / tolerance / node fixing / joint / pre-strain 12610 each, tied 4200; prescribed node displacement and surface load 0 (the input files of the list have neither). Increments with tied and sliding switched on at the same time: 9 input files (8 files with 111 each, the old-format one with 231). Non-empty comparisons of the joint category: 60 increments (3 files). The 3 input files with joints are the same design as the one used in development.
- Shape of the distribution of the denominator / null: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v01d_stage_switch_reg.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. Each of the five stage switching items that V1 writes (lc16, lc17, ramp force, cage_hold release, tied+sliding active at the same time) maps to one category of comparison; "nodes against FEBio" is done by the mesh comparison; "curves against FEBio" cannot be done (FEBio does not output the points of the curves) and is written under what cannot be claimed.
  - results/gpufe_verify/v2/GPUFE_V1B_CONCLUSION_AUDIT.md: consistent. The echo comparison confirmed that the parameter values are read correctly; this registration confirms that the values are used at the right time and that the mesh is the same. V1B wrote "node coordinates and element connectivity were not compared", and this registration fills this in.
  - results/gpufe_verify/v2/v01d_stage_switch_dev7.json: consistent. The 7 development input files have 0 differences; the 27 registered ones also have 0.
  - results/gpufe_verify/v2/v01f_mesh_plot_dev.json: consistent. In the 4 development folders the coordinates are bit-for-bit identical; in the 110 registered ones too.
  - results/gpufe_verify/v2/v01e_step_load_error.json: consistent. A surface load inside a step raises an error; the registered input files have no surface loads, so it was not triggered.
  - results/gpufe_verify/v2/GPUFE_V20_CONCLUSION_AUDIT.md: pending. gpufe and FEBio differ in the verdict metrics of the tied cage; this registration rules out two causes, "different mesh" and "settings switched on at the wrong time" (within the tested range), and the other causes are not here.

## 4. Logic

1. The registration commit d384d4f (09:13) came first, and the three computations after it (started at 09:14, 09:17, 09:33); the programs are the versions of commit fc1e889; all exit codes are 0. `dirty_gpufe` in the provenance record is true, because of `gpufe/verify/v17g_hold_restart.py` of another work line. During the two computations of tags and mesh, my own development computation (V6) was on GPU 0; these two use only the CPU, and the registration had stated that this is allowed; during the stage switching computation, none of my other work was on GPU 0 (the development computation was stopped before 09:33) (evidence: results/gpufe_verify/v2/GPUFE_V1D_PREREGISTRATION.md, results/gpufe_verify/v2/logs/v01d_reg_switch.before.txt)
2. The gates pass: the seven kinds of stage switching controls report differences on every applicable input file, and only in their own category (penalty 27 files, node fixing late by one step 27, ramp starting from 0 27, rigid body type 27, friction late by one increment 18, tied late by one increment 9, relative taken as absolute 8; the 46 file-control combinations that are not applicable are input files without the corresponding content). All four mesh controls are reported (evidence: results/gpufe_verify/v2/v01d_stage_switch_reg.json, results/gpufe_verify/v2/v01f_mesh_plot_reg.json)
3. Main result of stage switching: 27 files, 611300 comparisons, 0 differences; the sets of pre-strain curve numbers are the same in all 27 files; there are increments with tied and sliding switched on at the same time; the joint category has 60 non-empty increments (evidence: results/gpufe_verify/v2/v01d_stage_switch_reg.json)
4. Tag audit: 121 files, USED 80100714, IGNORED 3852777, DEFECT 0, UNKNOWN 0. The restart file check that the program also does is true for all 11 files (as registered, it does not enter the verdict and is listed here) (evidence: results/gpufe_verify/v2/v01_reader_audit_v1d_reg.json)
5. Mesh: 110 folders, 9360158 nodes (28080474 coordinates bit-for-bit identical), 14952266 elements, 7150 springs, 0 differences, no folder that cannot be read (evidence: results/gpufe_verify/v2/v01f_mesh_plot_reg.json)
6. All three items meet the conditions fixed in the registration → verdict "pass"; following the mapping fixed in the registration, V1 stays DEV (evidence: results/gpufe_verify/v2/GPUFE_V1D_PREREGISTRATION.md)
7. Predictions right or wrong: 1 right (27 files with 0 differences); 2 did not happen (the old-format file could be read; no input file fixes a rigid body degree of freedom again after it has moved); 3 right but incomplete (8 tied files with 111 increments each; the old-format file also has a tied contact, 231 increments, which was not expected in advance); 4, 5, 6 right (evidence: results/gpufe_verify/v2/GPUFE_V1D_PREREGISTRATION.md, results/gpufe_verify/v2/v01d_stage_switch_reg.json)
8. A potential defect seen by reading the program and not triggered by this registration: gpufe sets a "fixed" rigid body degree of freedom back to 0, while FEBio leaves it where it is; an input file that fixes a rigid body again after it has moved will be computed wrongly. The 27 input files do not have this way of writing (still 0 differences after the known movement was placed) (evidence: results/gpufe_verify/v2/v01d_stage_switch_reg.json)

## 5. Scale

- This effect: 0 differences (stage switching 611300 comparisons; mesh 28.08 million coordinates and 14.95 million elements; tags 121 files).
- Known detectable effect in the same data: penalty scale difference of 0.1 %, switch late by one increment (0.01 time units), one coordinate different by 1e-5; all controls are reported.
- **Scale exception**: this conclusion is "0 differences", which is a count and not a quantity that can be divided by a known effect. The scale that can be stated is the detection lower limit: stage switching, relative difference 1e-9; mesh, the last digit of single precision (about 6e-8 relative); the differences used by the controls are more than 5 orders of magnitude larger than these, and all are reported.

## 6. What cannot be claimed

- Do not say "V1 passes": V1 stays DEV, waiting for the PI to decide whether to accept the gaps.
- Do not say the points of the load curves, the node sets or the surfaces were compared against FEBio: the FEBio output has no curves; the surface section of the output file was not read. The value of the linear curves at each increment was compared only with the value that the test program computes itself from the input file; smooth type curves (ligament springs) were not tested here.
- Do not say the start point of the ramp force is the right reaction force, and do not say the start point of a relative prescription was tested on a really solved movement: both use known values placed by the test, and what is confirmed is "gpufe takes the value stored at the moment of activation".
- Do not say the F0, scale and curve number of the pre-strain were compared after being read independently from the input file: these three are taken from the gpufe side.
- Do not say the switching of the tangent matrix is right too: that was seen by reading the program and was not tested.
- Do not say the FEBio rule "conditions of a step are active only in that step" is itself verified: the expected values and gpufe use the same understanding.
- Do not say prescribed node displacement and surface loads were tested on production input files: 0 comparisons.
- The 3 input files with joints are the same design (p014) as the one used in development; they are not independent hold-out designs.
- Do not say gpufe is verified or can be used for ranking and verdicts. Restriction R04 and the capability labels do not change.
