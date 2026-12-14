<!-- translation of results/gpufe_verify/v2/GPUFE_V2B_CONCLUSION_AUDIT.md; source sha256 422dc96c7c938c007c4e901d9483b2dea7f2e1a200649377a059f820789c7e9a -->
# GPUFE_V2B conclusion audit

**Audit time**: 2026-12-14 16:40 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V2B_PREREGISTRATION.md
**Verdict**: not computable (算不出)

## Conclusion sentence

This registration of V2b is judged "not computable", the same for all three contact methods: of 48 units only 16 can be counted, and the registration requires at least 39. The cause is my rule for choosing data, not the solver. I checked only that the files exist. I did not first check how far the FEBio windows ran. Of the 24 FEBio windows, 19 did not reach the end (12 of them have fewer than 6 states), and in 4 designs the sliding interface carries almost no force.
V2b of the plan stays unverified. The threshold was not changed.
As description only, not a verdict: on the 207 countable states (6 designs), the default method (nodes) differs from FEBio in the resultant force by up to 77 %. The integration-point methods differ by up to 3.9 % (master normal) and 1.5 % (slave normal), and in the resultant moment by up to 1.0 % and 0.9 %.

## 1. Method

- Physical quantity measured by the instrument: feed the FEBio displacement field into the gpufe contact formulation, and compute the resultant force (N) of the sliding interfaces of the cage upper and lower surfaces, and the resultant moment (N·mm) about the face centre.
- Physical quantity of the truth / comparison object: the net contact force of that face (N) that FEBio outputs itself in the same state, and the resultant moment (N·mm) computed from the traction of each facet times its area.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each face in each state is one definite number against one line fixed in advance (5 %). There is no sampling distribution. The denominator is handled with the 5 N floor and max(|M_f|, |F_f|·r_g), so it does not degenerate. The verdict this time is decided by "the number of countable units", which is a count, not a statistic.

- Sample size: n = 12 designs, 24 FEBio windows, 48 units (design × window × face); 26 registered names were each run once, and all ended normally. There are 16 countable units (6 designs: p005, p016, p090, p106, p119, p141), and 207 counted states.
- Coverage: the 32 units not counted have causes that can overlap: 24 units sit in windows with fewer than 6 states (12 windows; 5 of them have only the single state t 3.5); 18 units have a sliding interface force below 5 N in the whole window; 10 have both causes. In the four designs p020, p030, p034 and p044 the forces on both faces and in both windows are 0.5 N or less. Only 5 of the 24 windows reached t 4.0, and 19 did not (numbers computed from results/gpufe_verify/v2/v02b_facts_v2b.json).
- Denominator / shape of the null distribution: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v02b_v2b_readout.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - results/gpufe_verify/VERIFICATION.md: consistent. The development table in section V20 says the nodal method differs a lot on hard-face designs and the integration-point methods are close to FEBio. The 16 units counted this time point the same way, but did not reach the number of units needed for a verdict.
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. The threshold of V2b (≤ 5 %) was not changed, and V2b is still unverified.
  - results/gpufe_verify/v2/GPUFE_V20B_CONCLUSION_AUDIT.md: consistent. In that one, the 5 reserved design windows were all complete. Only this time did we see that most windows in the coverage set were not complete. The two do not conflict (those 5 were chosen in advance because they had read-outs).
  - results/gpufe_verify/v2/v02b_dev_p137_flexion.json: consistent. The e_F of the development trial run (nodes 0.08 to 0.70, integration points within 0.017 and 0.012) agrees with the range of the counted states this time.
  - results/gpufe_verify/v2/GPUFE_V20_CONCLUSION_AUDIT.md: contradicting. The lesson of that one was "facts that can be known by reading only the FEBio files must be checked before registration". This time I checked only that the files exist and did not check the number of states or the force. The same kind of mistake was made again. Handling: I added the FEBio-read-only fact-check program gpufe/verify/v02b_febio_facts.py, and the unit list of the next registration will be listed by it in advance.

## 4. Logic

1. All 26 registered names have a start record and an end record, and all exit codes are 0. Gate 1 (same node set) passes in full, and gate 3 (all 24 reports present) passes (evidence: results/gpufe_verify/v2/v02b_v2b_readout.json)
2. The control (sensitivity) passes: on the development window p131 extension, the counted states of the nodal method have e_F up to 0.66, above 0.05, so the program can see a known difference (evidence: results/gpufe_verify/v2/v02b_v2b_ctl_p131_extension.json)
3. There are 16 countable units, fewer than 80 % of 48 (39). As registered, all three methods are judged "not computable" (evidence: results/gpufe_verify/v2/v02b_v2b_readout.json)
4. The cause of the units not counted is the FEBio data itself: for example both windows of p080 have only the single state t 3.5, and the sliding interface force of p020 is below 0.5 N. The countable units listed by the FEBio-files-only fact check are exactly these 16 (evidence: results/gpufe_verify/v2/v02b_v2b_p080_flexion.json, results/gpufe_verify/v2/v02b_v2b_p020_flexion.json, results/gpufe_verify/v2/v02b_facts_v2b.json)
5. Description (not part of the verdict): on the 207 counted states, the nodal method exceeds 5 % in 15 of 16 units (largest e_F 0.77, p106 flexion lower surface). The two integration-point methods exceed in 0 units (largest e_F 0.039 at p090 extension lower surface, 0.015 at p106 flexion lower surface; largest e_M 0.010, 0.009) (evidence: results/gpufe_verify/v2/v02b_v2b_readout.json, results/gpufe_verify/v2/v02b_v2b_p106_flexion.json)
6. Predictions right or wrong: all four are wrong. The actual verdicts for "nodes fail 95 %", "master normal pass 75 %" and "slave normal pass 85 %" were all not computable; for "44 or more counted units 70 %" the actual number was 16 (evidence: results/gpufe_verify/v2/GPUFE_V2B_PREREGISTRATION.md)

## 5. Scale

- This effect: 16 countable units.
- Known detectable effect in the same data: the lower limit written in the registration, 39 (80 % of 48).
- Ratio: 0.41 (16 ÷ 39). It is far from the limit and is not a borderline case. No reasonable percentage would reach it.

## 6. What cannot be claimed

- Do not say that V2b passes, and do not say which method passes or fails: the verdict is not computable.
- Do not take the descriptive numbers on the 207 states (3.9 %, 1.5 %) as a verdict. The rule for which units count was not met, so these numbers can serve only as the basis for the prediction of the next registration.
- Do not lower the "80 %" or reduce the "6 states" afterwards and then say this one passes. To test again, register again, list the unit names in advance with facts from the FEBio files only, and use designs that have not been used.
- Do not say the FEBio windows of these 12 designs are "wrong". They are windows in the platform coverage set that did not finish. How far they ran is a fact on the FEBio side.
- Do not use this to change the verdict of V20, lift restriction R04, or change a capability label.
