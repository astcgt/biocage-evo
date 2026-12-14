<!-- translation of results/gpufe_verify/v2/GPUFE_V8V9_PREREGISTRATION.md; source sha256 32f72ab175034ac537d4ae6ec9153b2a8fd0fbf3029673f50c3c09d48b936375 -->
# Pre-registration of GPUFE_V8V9

Written: 2026-12-14 17:29 (+0800). **This file was finished and committed before any computation that produces a conclusion was run.**

## Question and why we ask
Plan items V8 (uniform pressure transfer, contact patch test) and V9 (curved contact, Hertz). The question: how accurate is the gpufe contact algorithm on problems that have an exact solution.
V2b only compared the resultant force of gpufe and FEBio (same state). That question cannot tell which one is right. The answer of this question is an analytic solution; it does not rely on FEBio.
The PI's pending item 61 (which contact algorithm to use) needs the numbers of these two items.

Where this differs from the plan (a deviation the PI must know about):
- The plan says "use the public model of Zimmerman & Ateshian 2018". That paper and model cannot be fetched today (the website blocks automated reading).
- The public FEBio test suite (github febiosoftware/TestSuite, `Verify/co32.feb`, `co34.feb` and others) was fetched, but its format is 4.0, and the gpufe file reader accepts only 2.5 (the format of this project).
- So we use our own decks (the same kind of problem: confined compression with a non-matching mesh; rigid cylinder pressed on an elastic block). Program `gpufe/verify/v0809_contact_bench.py` (commit 51c826c).
- The decks are static steps. The windows of the formal workflow are dynamic steps. The two have different default contact rounding widths (static 0.005 mm, dynamic 1e-5 mm), so the result is split into five legs (see below).

## Data and construction (fixed in advance)
Program `gpufe/verify/v0809_contact_bench.py`. The thresholds are written in the program (`TOL_PATCH=0.01, TOL_CTL=1e-3, TOL_PEAK=0.05, TOL_WIDTH=1.0, P_MIN=0.02`) and are not changed after registration.
For each deck, FEBio 4 and gpufe (NewtonSolver) run once each, from the same input file. Material neo-Hookean, E 400 MPa; no friction; one pass; the finer surface is the slave surface; automatic penalty.

V8 decks (two blocks of 4 x 4 x 2 mm stacked, all nodes fixed in x and y, bottom face fixed in z, top face pressed down by d; the exact solution is a uniform szz):
- `reg_patch_h1`: `nl=3 nu=5 d=0.03 pen=10 master=hex` (counts in the verdict)
- `reg_patch_h2`: `nl=5 nu=8 d=0.015 v=0.2 pen=10 master=hex` (counts in the verdict)
- `reg_patch_t1`: `nl=3 nu=5 d=0.03 pen=10 master=tet` (description only, does not count in the verdict; for the reason see the gates)
- Each deck also runs a "mesh-aligned" control (the upper block is changed to the same number of cells as the lower block).
- The penalty multiplier 10 is taken from the formal decks (setting of the cage face contacts `cage_C3`, `cage_C4`); `master=tet` imitates the combination of the formal decks (cage face is quadrilateral, bone face is triangular).

V9 decks (rigid cylinder of radius R pressed on a 20 x 10 mm elastic block, plane strain, pressed down by d; fine-zone element width h):
- `reg_hertz_1`: `R=30 d=0.012 h=0.05`
- `reg_hertz_2`: `R=80 d=0.01 h=0.0625`

The five gpufe legs (anything not written is the shipped default):
- `shipped`: all shipped defaults (node algorithm; static rounding 0.005 mm; absolute residual floor 0.05 N).
- `nodes_wide`: `res_abs='deck'` (use the FEBio residual floor; the 0.05 N floor belongs to plan item V6 and is not tested here).
- `nodes`: plus `contact_delta=1e-5` (the rounding width used by the dynamic steps of the formal workflow).
- `gauss_master`: plus `contact_points='gauss'`.
- `gauss_slave`: plus `contact_normal='slave'`.
- The slave surface is flat and its normal is along z, so the penalty rules `exact` (default) and `febio` give the same value.

When the decks were chosen, only FEBio's own results were seen (`febio_only=1`, gpufe was not run): `results/gpufe_verify/v2/v0809_facts_*.json`.
The decks that gpufe ran during development are three other sizes (`v0809_dev_patch_a_*`, `v0809_dev_patch_b_*`, `v0809_dev_hertz_a`).

Execution (each name runs once, `gpufe/verify/regrun.sh`, GPU 0, `OMP_NUM_THREADS=2`):
`v0809_patch_h1`, `v0809_patch_h2`, `v0809_patch_t1`, `v0809_hertz_1`, `v0809_hertz_2`, and finally `v0809_read`
(`v0809_contact_bench.py read reg reg_patch_h1 reg_patch_h2 reg_hertz_1 reg_hertz_2 desc=reg_patch_t1`).

## Read-outs (fixed in advance)
V8: `dev` = the maximum over all elements of |szz_e - mean| / |mean|. Mean = top-face reaction force / 16 mm^2. The element szz is the element-average Cauchy stress.
V9 (last load step; each solver uses its own load P' to compute the Hertz solution):
- `peak` = (maximum sampled pressure / p0) - 1, with p0 = 2P' / (pi a), a = sqrt(4 P' R / (pi E*)), E* = E / (1 - v^2).
- `width_in_h` = (pressed length / 2 - a) / h. Pressed = pressure greater than 0.02 p0.
- Sampling: FEBio uses the 'contact pressure' of each slave facet from the output file; gpufe uses the contact force of the surface nodes / the area share of each node. P' is the reaction force of the cylinder nodes.
Verdict of each leg (the `verdict` of the program):
- V8: `max(dev test, dev control) <= 0.01` is a pass (the aligned mesh must also pass).
- V9: `|peak| <= 0.05` and `|width_in_h| <= 1` is a pass.
- The leg verdict of an item = pass only if both decks that count for it pass; if one is not computable (算不出), the result is not computable.
Verdict of the whole registration (the line of the audit record) = the `shipped` leg: "pass (通過)" only if V8 and V9 both pass; if one fails, "fail (不通過)"; if one is not computable and the rest do not fail, "not computable (算不出)".
The other four legs each list their verdict, stating "which options are switched on"; they are not recorded as an item pass.

## Yardstick check (seven gates)
**V1 Dimension**: V8 is stress against stress (dimensionless ratio). V9 is pressure against pressure and length against element width. Each is the same kind of quantity the question asks about.
**V2 Null non-degenerate**: there is no null distribution. The control is the "mesh-aligned deck": FEBio's dev on the two counted decks is 2e-16 and 9e-13 (fact table), so this read-out returns 0 for a uniform solution; it is not always non-zero.
**V3 Null shape**: not applicable (no distribution). Denominator: the mean stress of V8 is 1.6 to 3.9 MPa and the p0 of V9 is about 2 to 3 MPa; neither is near zero.
**V4 Reachability**: reachable. V8: FEBio gets 0.27 % on `reg_patch_h1` (pass) and 1.2 % on `reg_patch_h2` (fail); so 1 % is marginally reachable for this kind of algorithm. V9: FEBio's peak is +2.6 % and +3.2 %, and its width is 0.34 and −0.01. The thresholds are those written in the plan (1 %; 5 % and 1 element); they were not set after seeing the gpufe results.
**V5 Comparability**: the two solvers use the same input file. The V9 sampling positions differ (facet centre against node); each is compared with the analytic solution, not with the other.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: effects known to be detectable: on the development decks the dev of the node algorithm is 12 % to 13 % (12 times the threshold); on the deck with a triangular master face, FEBio itself gets 30 % to 41 %. V9: the wide-rounding leg has a width of 1.3 elements. Differences smaller than one tenth of the threshold (0.1 %; 0.5 %; 0.1 element) are not interpreted.

## Gates and criteria (if the control fails, the result is void: end early and do not look at the main result)
- All five computations must have exit code 0; for each deck FEBio must end normally and the gpufe legs must converge to t = 1. A leg that does not converge is recorded as "not computable".
- V8: the dev of FEBio on the "mesh-aligned" control must be <= 1e-3 (the deck and the read-out are valid). If it fails, the whole deck is "not computable".
  - It is already known that `reg_patch_t1` (triangular master face) cannot pass this gate: the FEBio control is 37 %. So it is listed in advance as "description only". The reason is that a quadrilateral force distributed onto a triangular mesh is inherently not consistent; it is not that the deck is broken.
- V9: FEBio itself must pass (peak and width both inside the thresholds). If it fails, the whole deck is "not computable" (the deck has not been shown to reproduce the Hertz solution).
- Check after reading: the `reports` of `v0809_reg_readout.json` must be exactly the four counted names above, with the same parameters as this file.

## Background consistency (what this prediction must agree with)
- docs/GPUFE_VERIFICATION_PLAN.md: consistent. V10 says "formula differences are quantified by V2b, V8, V9"; this time V8 and V9 are added.
- results/gpufe_verify/v2/GPUFE_V2B2_CONCLUSION_AUDIT.md: consistent. There the resultant force of the node algorithm differs from FEBio; here we predict that it cannot transfer a uniform pressure on a non-matching mesh.
- results/gpufe_verify/gate1c/gate1c_report.json: consistent. The normal force of the block-on-block case has a fixed difference of 3.06 % from FEBio, recorded as the difference of two discretisations.
- results/gpufe_verify/v2/v0809_dev_patch_b_tet.json: consistent. With a triangular master face, the dev of the integration-point algorithm and that of FEBio agree to 5 digits (0.32486); we predict the same for `reg_patch_t1`.
- Zimmerman & Ateshian 2018 (J Biomech Eng 140:081013): open. The paper was not read; its numbers are not quoted here.

## Predictions in advance (record right and wrong)
These predictions come from the development decks (the same kind of problem at different sizes); they are not independent. What the registration adds is only "fixed decks, fixed program state".
1. Whole-registration verdict: fail.
2. V8: all five legs fail on the two counted decks. The dev of the three node legs is 8 % to 16 %; the two integration-point legs are 3 % to 9 %, and they also fail on the "mesh-aligned" control (4 % to 9 %). The control of the node legs is <= 1e-3.
3. `reg_patch_t1`: the dev of the two integration-point legs agrees with FEBio to within 1e-3 (FEBio is 0.406); the node legs are 0.4 to 0.55.
4. V9: `nodes`, `gauss_master`, `gauss_slave` pass, with |peak| <= 2 % and |width_in_h| <= 0.5. `shipped` and `nodes_wide` fail (width > 1), and their load is 10 % to 30 % higher than FEBio.
5. The P' of the two integration-point legs agrees with FEBio to within 0.1 %.

## What cannot be claimed
- We cannot say "the gpufe contact is wrong by X % on the formal decks": these are small blocks two elements thick, and the read-out is the maximum deviation of a single element.
- We cannot record the "pass" of the other legs as an item pass: the item verdict looks only at `shipped`. Whether a pass that needs options switched on counts is the PI's decision (pending item 61).
- We cannot state "FEBio fails the patch test" as a conclusion about the platform: here there are only numbers on these few small decks, listed as they are and handed to the PI.
- We cannot say this is an independent verification: the decks were written by ourselves, and similar decks were seen during development.
- We cannot change the solver defaults or the thresholds. Restriction R04 and the capability labels do not change.

## Output
- `results/gpufe_verify/v2/v0809_reg_patch_h1.json`, `v0809_reg_patch_h2.json`, `v0809_reg_patch_t1.json`, `v0809_reg_hertz_1.json`, `v0809_reg_hertz_2.json`
- `results/gpufe_verify/v2/v0809_reg_readout.json`
- Log files `results/gpufe_verify/v2/logs/v0809_*`
- Conclusion audit `results/gpufe_verify/v2/GPUFE_V8V9_CONCLUSION_AUDIT.md`
