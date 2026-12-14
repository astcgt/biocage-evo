<!-- translation of results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md; source sha256 60f57065120086ebf2a51ed5b2ea060d17f43908f12a2274352315c3336e8aa8 -->
# GPUFE_V11 conclusion audit

**Audit time**: 2026-12-14 18:01 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V11_PREREGISTRATION.md
**Verdict**: pass (通過)

## Conclusion sentence

V11 (during sliding, tangential force / normal force = mu) is registered as "pass". The Newton solver, node algorithm, shipped default, ran to the end on 8 decks (mu 0.2, 0.3, 0.35, 0.5; normal force about 7 N and 28 N), and the ratio differs from mu by at most 1.27 % (threshold 2 %).
The leg with rounding changed to 1e-5 mm and the residual floor of FEBio also passes, with a difference of at most 1.06 %.
On the same decks, the own ratio of FEBio 4 (without stick-memory) exceeds 2 % on 6 decks and is up to 15 % low; these are FEBio numbers and do not enter the gpufe verdict.

## 1. Method

- Physical quantity measured by the instrument: the tangential component / normal component of the reaction force of the top face (the nodes with prescribed displacement) (N / N, dimensionless), taken for every increment of the sliding segment (t >= 0.85).
- Physical quantity of the truth / comparison object: the friction coefficient mu in the input file (dimensionless); the Coulomb law says the two are equal during sliding.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each leg on each deck is one definite number against a line fixed in advance (2 %); there is no sampling distribution; the denominators are normal forces of 7 N and 28 N, not near zero.

- Sample size: n = 8 decks x 2 legs; the 9 registered names each ran once, all exit codes are 0.
- Coverage: all 16 leg results converged to t = 1, and the fraction of stuck nodes in the sliding segment is 0 everywhere. Only one kind of deck: flat on flat, static step, displacement control, dragged 0.3 mm.
- Denominator / null distribution shape: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v11_reg_readout.json).

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: contradicting. The status column of the plan says "not passed: mu 0.2 stops at t 0.04". Handling: that was the solver state of November; this time both mu 0.2 decks run to the end (differences 0.27 % and 1.05 %); the registered result prevails, and the status column of the plan must be updated.
  - results/gpufe_verify/gate1c/gate1c_report.json: consistent. Another solver (relaxation method) is also at about 0.5 % on the same kind of deck.
  - results/gpufe_verify/v2/v11_dev_mu03.json: consistent. The development deck (indentation 0.02 mm) differs by 0.50 %, which lies inside the range 0.25 % to 1.27 % of this time; the heavier the press, the larger the difference.
  - results/gpufe_verify/v2/GPUFE_V8V9_CONCLUSION_AUDIT.md: open. There the wide rounding makes the Hertz force 20 % larger; here, at indentation 0.01 mm, the normal forces of the two legs differ by only 0.1 %. The penetration of the two decks is different (here about 0.004 mm, the same order as the rounding width; Hertz is 4e-5 mm). The directions are consistent, but this was not checked one by one.

## 4. Logic

1. The 9 registered names each ran once with exit code 0; the read-out file lists the 8 decks and parameters written in the registration (evidence: results/gpufe_verify/v2/v11_reg_readout.json)
2. Control passes: the own err of FEBio reproduces the fact table (all 8 decks agree to the fourth decimal; 6 exceed 2 %, the largest 0.1515), so this read-out can see a ratio that deviates from mu (evidence: results/gpufe_verify/v2/v11_reg_c.json, results/gpufe_verify/v2/v11_facts_c.json, results/gpufe_verify/v2/v11_reg_h.json, results/gpufe_verify/v2/v11_facts_h.json)
3. `shipped` leg: all 8 decks converged, no stuck node in the sliding segment, and err is 0.0027, 0.0025, 0.0025, 0.0027 (indentation 0.01) and 0.0105, 0.0127, 0.0122, 0.0109 (indentation 0.04), all <= 0.02 -> pass (evidence: results/gpufe_verify/v2/v11_reg_a.json, results/gpufe_verify/v2/v11_reg_f.json, results/gpufe_verify/v2/v11_reg_readout.json)
4. `narrow` leg: err is 0.0025 to 0.0027 and 0.0098 to 0.0106 -> pass (evidence: results/gpufe_verify/v2/v11_reg_readout.json)
5. Predictions right and wrong: the verdict of item 1 is right, but the range is wrong (predicted 0.3 % to 1 %, actual 0.25 % to 1.27 %). Item 2 is wrong: on two decks the two legs differ by 0.24 and 0.29 percentage points (predicted less than 0.1). Item 3 is half wrong: at indentation 0.01 the normal forces of the two legs differ by only 0.13 % (predicted 5 % or more); at indentation 0.04, "within 2 %" is right. Item 4 is right (evidence: results/gpufe_verify/v2/GPUFE_V11_PREREGISTRATION.md, results/gpufe_verify/v2/v11_reg_a.json)

## 5. Scale

- This effect: the largest err of the `shipped` leg is 0.0127 (mu 0.3, indentation 0.04 mm).
- Effect known to be detectable in the same data: threshold 0.02; on the same decks the err of FEBio reaches 0.15.
- Ratio: 0.635 (0.0127 / 0.02). It is not a marginal pass, but it is not wide either: when the indentation goes from 0.01 to 0.04 mm, err rises from 0.27 % to 1.27 %. Heavier loads were not tested.

## 6. What cannot be claimed

- We cannot say "friction has been fully verified": there is only one kind of deck. Stick holding (V12), local sliding (V13), torsion (V14) and energy (V15) have not yet been tested.
- We cannot extrapolate to larger normal forces: err rises with indentation, and indentations above 0.04 mm were not tested.
- We cannot state "FEBio computes friction wrongly" as a conclusion about the platform: these are small decks without stick-memory, the cause is inferred and not tested, and the formal decks have that option.
- We cannot say the tangential force on the formal decks is accurate: the formal decks are dynamic steps, curved, and moment-driven.
- We cannot lift restriction R04 or change the capability labels; neither the defaults nor the thresholds were changed.
