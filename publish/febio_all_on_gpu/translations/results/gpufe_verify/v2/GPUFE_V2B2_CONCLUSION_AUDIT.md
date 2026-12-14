<!-- translation of results/gpufe_verify/v2/GPUFE_V2B2_CONCLUSION_AUDIT.md; source sha256 61b2ec21280b977258244e6b5b0cec78153495286d6552f8284ab54ce9810a4b -->
# GPUFE_V2B2 conclusion audit

**Audit time**: 2026-12-14 17:02 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V2B2_PREREGISTRATION.md
**Verdict**: fail (不通過)

## Conclusion sentence

Second registration of V2b: the nodal method (computing the contact force at the nodes of the slave surface, the default value of `contact_points`) is judged "fail". All three methods use the FEBio penalty rule (`auto_penalty_modulus="febio"`) and the rounding width 1e-5 mm. These two are not the shipped defaults, so what was measured is "the nodal method with the FEBio penalty", not "the whole shipped default". The penalty rule of the shipped default (`exact`) was not measured on these states. On FEBio's own states, the resultant sliding force it computes on the cage faces differs from FEBio by up to 87 %, and 11 of 12 units exceed 5 %.
The two option methods (computing at the slave integration points) are each judged "pass (通過)": the resultant force differs by up to 1.9 % (thrust along the master normal) and 1.1 % (along the slave normal), the resultant moment by up to 1.0 % and 0.7 %, and all 12 units are within 5 %.
V2b of the plan as a whole still does not pass: the nodal method fails; whether "passes only when an option is on" counts is for the PI to decide; the tied interface and the facet joint have no FEBio numbers to compare and were not tested. The threshold was not changed, and the nodal method was not changed.

## 1. Method

- Physical quantity measured by the instrument: feed the FEBio displacement field into the gpufe contact formulation, and compute the resultant force (N) of the sliding interfaces of the cage upper and lower surfaces, and the resultant moment (N·mm) about the face centre.
- Physical quantity of the truth / comparison object: the net contact force of that face (N) that FEBio outputs itself in the same state, and the resultant moment (N·mm) computed from the traction of each facet times its area.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each face in each state is one definite number against one line fixed in advance (5 %). There is no sampling distribution. The denominator is handled with the 5 N floor and max(|M_f|, |F_f|·r_g), so it does not degenerate.

- Sample size: n = 4 designs (p087, p091, p108, p136), 12 units listed in advance, 131 counted states; 10 registered names were each run once, and all ended normally.
- Coverage: all 12 units are counted, the list is the same as in the registration, and the sha256 of the fact file is the same. Of the 12 units, 10 come from windows where FEBio did not reach t 4.0. Designs whose sliding interface carries no force (about one third of this set) cannot be tested. Only frictionless sliding interfaces.
- Denominator / shape of the null distribution: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v02b_v2b2_readout.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - results/gpufe_verify/v2/GPUFE_V2B_CONCLUSION_AUDIT.md: consistent. The descriptive numbers of the first one (not computable) were 77 % for nodes and 3.9 % and 1.5 % for integration points. This time, on 4 other designs, they are 87 %, 1.9 % and 1.1 %. The direction and the size agree.
  - results/gpufe_verify/VERIFICATION.md: consistent. The development table in section V20 had already seen that the nodal method differs a lot from FEBio in force on hard-face designs.
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. The plan wrote for V10: "quantified by V2b, and the Gauss formulation is ported only if a threshold is exceeded". This time we measured that the nodal method exceeds, and the Gauss formulation (integration points) does not.
  - results/gpufe_verify/v2/GPUFE_V20B_CONCLUSION_AUDIT.md: consistent, but this must be kept apart: that one compared the verdict read-outs after solving. A pass of the integration-point methods here does not mean V20 will pass. The development of V20 already saw windows where the formulation agrees and the read-out still differs by 4 % to 8 %.
  - results/gpufe_verify/v2/v20_dev_table_all.json: open. On the same state the force difference of the nodal method reaches 87 %, but its verdict read-outs after solving differ by at most 6.1 % over the 14 development windows. Both hold at the same time. Why the force difference is so large and the read-out difference so small has not been investigated.

## 4. Logic

1. All 10 registered names were run only once, with exit code 0. Gate 1 (same node set) and gate 3 (all 8 reports present, and the fact file sha256 and the list of 12 units are the same as in the registration) both pass (evidence: results/gpufe_verify/v2/v02b_v2b2_readout.json, results/gpufe_verify/v2/v02b_facts_reserve.json)
2. The control passes: on the development window p131 extension the e_F of the nodal method reaches 0.66, above 0.05, so the program can see a known difference (evidence: results/gpufe_verify/v2/v02b_v2b2_ctl_p131_extension.json)
3. Nodal method: 122 of the 131 counted states exceed 5 %, and 11 of 12 units exceed (only the p087 extension lower surface does not); the largest e_F is 0.87 at the p091 extension lower surface, and the largest e_M is 0.35, so fail (evidence: results/gpufe_verify/v2/v02b_v2b2_readout.json, results/gpufe_verify/v2/v02b_v2b2_p091_extension.json)
4. Integration points, master normal: 0 states exceed; the largest e_F is 0.0185 and the largest e_M is 0.0097, both at the p108 extension lower surface, so pass (evidence: results/gpufe_verify/v2/v02b_v2b2_readout.json, results/gpufe_verify/v2/v02b_v2b2_p108_extension.json)
5. Integration points, slave normal: 0 states exceed; the largest e_F is 0.0106 and the largest e_M is 0.0067, in the same unit, so pass (evidence: results/gpufe_verify/v2/v02b_v2b2_readout.json)
6. Predictions right or wrong: all four are right (nodes fail 97 %; master normal pass 88 %; slave normal pass 92 %; all 12 units counted 97 %). "The most likely place to fail is the p091 lower surface" did not happen, and the largest value is at the p108 lower surface. These predictions had already seen the data of the first one before registration, so they do not count as independent predictions (evidence: results/gpufe_verify/v2/GPUFE_V2B2_PREREGISTRATION.md)

## 5. Scale

- This effect: the largest relative difference of the integration-point method (master normal) from the FEBio resultant force is 0.0185.
- Known detectable effect in the same data: the threshold 0.05 (the PI's tolerance); on the same states the difference of the nodal method reaches 0.87.
- Ratio: 0.37 (0.0185 ÷ 0.05). It has a distance from the threshold and is not a borderline pass. The read-in self-consistency error is at the level of 0.001, one order of magnitude smaller than this difference, so it can be measured.

## 6. What cannot be claimed

- Do not say "V2b passes": the nodal method fails; the pass of the option methods covers only two frictionless sliding interfaces; the tied interface and the facet joint were not tested.
- Do not say "the gpufe contact is the same as FEBio", and do not say "after the option is turned on, the verdict read-outs will be the same as FEBio". The development of V20 saw the opposite case.
- Do not say the nodal method "computes wrongly". It is another way of discretising, and its read-outs after solving differ from FEBio by at most 6.1 % on the development windows. What was measured here is only "on the same state, its resultant force differs from FEBio".
- Do not change the solver default to the integration-point method on our own. The items that have already passed (V3, V4, V7, V19, V22) were all run with the nodal method, so changing the default means those items need to be confirmed again. This is the PI's decision.
- Do not say this covers the whole tied class: 4 designs, 12 units. Frictional contact was not tested (friction of the integration-point method is not implemented yet).
- Do not lift restriction R04 or change a capability label.
