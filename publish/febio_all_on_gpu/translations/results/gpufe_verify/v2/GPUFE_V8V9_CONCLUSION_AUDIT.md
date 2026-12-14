<!-- translation of results/gpufe_verify/v2/GPUFE_V8V9_CONCLUSION_AUDIT.md; source sha256 d590928edf0285a2d7696a397fac63ce452dd291b0751d8bfdef0c4a7b2348a1 -->
# GPUFE_V8V9 conclusion audit

**Audit time**: 2026-12-14 17:35 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V8V9_PREREGISTRATION.md
**Verdict**: fail (不通過)

## Conclusion sentence

V8 (contact patch test) and V9 (Hertz) were registered together, and the whole registration is judged "fail" (looking at the shipped-default leg).
V8: the five gpufe settings all fail 1 % on the two decks with non-matching meshes. The maximum element stress deviation of the node algorithm is 10 % to 16 %; that of the integration-point algorithm is 7 % to 11 %, and it is also 5 % to 7 % when the mesh is aligned. FEBio itself gets 0.27 % and 1.2 %.
V9: the shipped default (static-step rounding width 0.005 mm) fails: the contact width is larger by 1.03 and 1.21 elements, and the load is 20 % and 25 % higher than FEBio. When the rounding width is changed to 1e-5 mm, the value used by the dynamic steps of the formal workflow, the node algorithm and both integration-point algorithms pass: peak pressure within 1 %, width within half an element.

## 1. Method

- Physical quantity measured by the instrument: V8 is the relative deviation of the element-average Cauchy stress szz (MPa) from the top-face reaction force divided by the area (MPa); V9 is the sampled pressure (MPa) on the contact face and the pressed half-width (mm).
- Physical quantity of the truth / comparison object: the exact solution of V8 is a uniform szz (MPa); for V9 it is the peak pressure p0 (MPa) and half-width a (mm) of the Hertz line-contact solution, computed with the load of each solver itself.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each leg of each deck is one definite number against a line fixed in advance (1 %; 5 % and 1 element); there is no sampling distribution; the denominators are a mean stress of 1.6 to 3.9 MPa and a p0 of 1.9 to 3.5 MPa, not near zero.

- Sample size: n = 4 counted decks (two for V8, two for V9) plus 1 description-only deck; for each deck, FEBio 1 run and gpufe 5 legs; the 6 registered names each ran once, all exit codes are 0.
- Coverage: all legs converged to t = 1. Only frictionless, one pass, small strain, static steps. V8 is a block two elements thick; V9 is plane strain, with a / h of 8.7 to 12.3.
- Denominator / null distribution shape: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v0809_reg_readout.json).

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. V10 says formula differences are quantified by V2b, V8, V9; V8 and V9 are added here. Deviation: the public model named by the plan was not used (the paper cannot be fetched; the public FEBio test suite is in 4.0 format and the reader accepts only 2.5), and our own decks of the same kind were used.
  - results/gpufe_verify/v2/GPUFE_V2B2_CONCLUSION_AUDIT.md: consistent. There the resultant force of the node algorithm differs from FEBio; here it cannot transfer a uniform pressure on a non-matching mesh.
  - results/gpufe_verify/gate1c/gate1c_report.json: consistent. There the control row with low load and wide rounding differs from FEBio by 209 %; here the wide rounding makes the Hertz contact width larger by more than one element.
  - results/gpufe_verify/v2/v0809_meshcheck_nl3.json: contradicting. The registration says "the deck with a triangular master face cannot pass the gate; the deck is not broken". The check after the run shows that this sentence was wrong: that tetrahedral mesh is not a conforming mesh (each cell is cut into 5, always in the same orientation, so the diagonals of neighbouring cells do not match; there are 216 boundary triangles, there should be 84). For a single block with no contact, the FEBio deviation alone is already 32 %. Handling: `reg_patch_t1` is void and none of its numbers is used; it was never counted in the verdict, so the verdict does not change.
  - results/gpufe_verify/v2/v20_dev_table_all.json: open. The local stress deviation of the node algorithm here is 10 % to 16 %, but on the V20 development windows its verdict read-out differs from FEBio by at most 6.1 %. How much of the local stress difference enters the verdict read-out has not been checked.

## 4. Logic

1. The 6 registered names each ran once with exit code 0; the counted list of the read-out file is the four written in the registration, with the same parameters (evidence: results/gpufe_verify/v2/v0809_reg_readout.json, results/gpufe_verify/v2/v0809_reg_patch_h1.json)
2. V8 gate passes: the FEBio dev on the mesh-aligned control is 2e-16 and 9e-13, so the decks and the read-out are valid (evidence: results/gpufe_verify/v2/v0809_reg_patch_h1.json, results/gpufe_verify/v2/v0809_reg_patch_h2.json)
3. V8 shipped-default leg: dev 0.160 and 0.100, above 0.01 -> fail; the other four legs also fail (node 0.160 to 0.164 and 0.100 to 0.110; integration point 0.110 and 0.073, control 0.068 and 0.054) (evidence: results/gpufe_verify/v2/v0809_reg_patch_h1.json, results/gpufe_verify/v2/v0809_reg_patch_h2.json)
4. V9 gate passes: the FEBio peak difference is +2.6 % and +3.2 %, and the width difference is 0.34 and −0.01 element (evidence: results/gpufe_verify/v2/v0809_reg_hertz_1.json, results/gpufe_verify/v2/v0809_reg_hertz_2.json)
5. V9 shipped-default leg: peak difference −3.0 % and −3.1 % (within 5 %), width difference +1.03 and +1.21 elements (above 1) -> fail; the leg that changes only the residual floor is the same (+1.03, +1.20) (evidence: results/gpufe_verify/v2/v0809_reg_hertz_1.json, results/gpufe_verify/v2/v0809_reg_hertz_2.json)
6. V9, the three legs with rounding 1e-5: peak difference +0.2 % and −0.9 % (node), −0.1 % and −0.6 % (master normal), −0.1 % and −0.8 % (slave normal); width difference −0.15 to +0.49 element -> each passes (evidence: results/gpufe_verify/v2/v0809_reg_hertz_1.json, results/gpufe_verify/v2/v0809_reg_hertz_2.json)
7. The description-only deck (triangular master face) is void: the mesh check shows that its tetrahedral mesh is not conforming, and the deviation of a single block alone is 0.32; its numbers (FEBio 0.406 and so on) come from the mesh, not from the contact (evidence: results/gpufe_verify/v2/v0809_meshcheck_nl3.json, results/gpufe_verify/v2/v0809_meshcheck_nl5.json)
8. Predictions right and wrong: items 1, 4, 5 are right. Item 3 is void (the deck is invalid). Item 2 has the right direction (all five legs fail; the node control <= 1e-3; the integration point also fails on the control), but the range is wrong in two places: the node legs reach 16.4 % on the first deck (predicted upper limit 16 %), and the integration-point legs reach 11.0 % (predicted upper limit 9 %) (evidence: results/gpufe_verify/v2/GPUFE_V8V9_PREREGISTRATION.md, results/gpufe_verify/v2/v0809_reg_readout.json)
9. Development after registration (not a verdict): a conforming triangular master face was used (each cell cut into 6; the deviation of a single block is 0). The FEBio deviation is 1.4 % to 4.9 %; the two integration-point algorithms agree with FEBio (to two to five digits); the node algorithm is 10 % to 19 % (evidence: results/gpufe_verify/v2/v0809_dev_patch_c_kuhn1.json, results/gpufe_verify/v2/v0809_dev_patch_c_kuhn2.json)

## 5. Scale

- This effect: the width difference of the shipped-default leg in V9 is 1.03 elements (first deck; second deck 1.21).
- Effect known to be detectable in the same data: threshold 1 element; on the same deck, the three legs with rounding 1e-5 are 0.15 to 0.34 element, and FEBio is 0.34.
- Ratio: 1.03 (1.03 / 1). The first deck is a marginal fail; the second deck (1.21) together with a load 20 % to 25 % higher is a clear difference. V8 is not marginal: the dev is 10 to 16 times the threshold.

## 6. What cannot be claimed

- We cannot say "V9 passes": the item verdict looks at the shipped default, and the shipped default fails in the static step. "Passes after rounding 1e-5" must state the setting; the dynamic steps of the formal workflow already use 1e-5, but the dynamic steps were not tested here.
- We cannot say "the gpufe contact is wrong by 10 % to 16 % on the formal decks": these are small blocks two elements thick and the value is the maximum deviation of a single element; the resultant force is not wrong (the top-face reaction force differs from FEBio by 0.6 % and 5.5 %, and by 0.1 % to 0.5 % with rounding 1e-5).
- We cannot say "the integration-point algorithm is better, so we should switch": it fails on the aligned mesh (inferred cause: gpufe cuts a quadrilateral master face into two triangles; not measured directly), and there is no friction.
- We cannot use any number of `reg_patch_t1`: that deck is void. The sentence "FEBio deviates by 37 % to 41 % on a triangular master face" is withdrawn. The numbers on the conforming mesh (step 9) are development results, not verdicts.
- We cannot say this is an independent verification: the decks were written by ourselves, and similar decks were seen during development; the public model named by the plan was not used.
- We cannot change the solver defaults, cannot change the thresholds, and cannot lift restriction R04 or change the capability labels.
