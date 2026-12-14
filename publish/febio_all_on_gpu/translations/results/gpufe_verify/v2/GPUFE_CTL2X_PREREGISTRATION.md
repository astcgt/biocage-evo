<!-- translation of results/gpufe_verify/v2/GPUFE_CTL2X_PREREGISTRATION.md; source sha256 8060480e4abd47757e30e40ba295acba73c086fad5038ce1fc877376a60604d6 -->
# Pre-registration of GPUFE_CTL2X

Written: 2026-12-13 18:41 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
The three items of stage 1 that already passed registration (V3 material stress, V4 objectivity, V5b normal force continuous at the stick-slip switch) each carry a "deliberately wrong control". The independent audit (`human_study/qa/audits/QA_AUDIT_2026-12-13_gpufe.md`, point 5) pointed out that these three controls do not follow item 4 of section 2 of the verification plan: the error injected by the control should be 2 times the threshold, and the read-out must catch it. The errors injected by the original controls were 20 times to tens of millions of times the threshold (the control of V4 is always very large whenever there is a rotation; the control of V5b does not pass through the function under test; the control of V3 moves only one stiffness).
This registration asks only one thing: **can these three read-outs tell apart an error of "2 times the threshold"? And at the same time, do they avoid reporting an error of "half the threshold" as exceeding?** The original pass verdicts of the three items are not judged again.

## Data and construction (fixed in advance)
- Program: `gpufe/verify/v_ctl2x.py` and `gpufe/` at commit `6a10f6d`. GPU 0, 2 CPU threads. Each command is run only once.
- The injected amounts are computed in advance from the thresholds (c = 2 and c = 0.5), not backed out from read-outs. The error is placed on the output of the program under test, and the read-out formula is the same as the program of the original registration.
- V4 (threshold 1e-8): `v_ctl2x.py v4 <input file> <original registered label> <new label>`, with the same two input files as STAGE1A:
  1. `human_study/al_v2/pilot_mu03rN/p131/w_extension/case.feb`, original label `stage1a_prod`, new label `ctl2x_prod`.
  2. `snapshot/reference/fsu_intact/ar_pos_z/fsu.feb`, original label `stage1a_fsu`, new label `ctl2x_fsu`.
  Defect (a): the x component of the node force of each element group (and of the springs) is multiplied by 1 + ε (a gain error in the fixed coordinate system, present in both evaluations); ε = c × 1e-8 ÷ geometry factor, where the geometry factor |f Qᵀ M − f M Qᵀ| / |f| is computed from the force of the unrotated state. Defect (b): ε |f_node| e_x is added to each node force, to test the net force read-out. Defect (c): defect (a) is applied to the whole model, to test the net moment read-out.
- V5b (threshold 1 %): `v_ctl2x.py v5b ctl2x stage1a`. Defect: the normal force returned by `contact.sliding_fn` is multiplied by 1 + ε when the node is not in the stick state, with ε = c × 0.01 ÷ (1 − c × 0.01). Three rounding widths (0.005, 1e-4, 1e-5 mm), ten penetrations. Rows with no contact force, or in which stick and sliding do not both occur, cannot be injected and are counted separately.
- V3 (threshold 1e-6): `v_ctl2x.py v3 v3_p105_ext ctl2x_p105_ext` and `v_ctl2x.py v3 v3_p093_flex ctl2x_p093_flex`. They use the single-element models left by the original registered run (`results/gpufe_verify/v2/runs/v03_<label>/mat*/case.feb`) and the same FEBio stress file (`stress.txt`). **FEBio is not run.** Defect: every modulus of that material (E, E1, E2, E3, G12, G23, G31, G, k) is multiplied by 1 + c × 1e-6 (the stress of these materials is linear in the whole set of moduli).

## Read-out (fixed in advance)
Each case has three kinds of read-out, with the same formula as the original registered program:
- Without injection: it must reproduce the original registered value (V4: the worst value ≤ 1e-8, and it differs from the original value by no more than half of the original value, because both are of the order of rounding error; V5b: the same as the original value, that is 0; V3: the worst value of each material differs from the original value by no more than one thousandth).
- Injected at 2 times the threshold: the read-out must be larger than the threshold (caught).
- Injected at 0.5 times the threshold: the read-out must not be larger than the threshold (no false alarm).

## Ruler checks (seven gates)
**V1 Dimension**: the read-out is a relative difference of force or stress (dimensionless), the same kind of quantity as the threshold. The question asks about "the discriminating power of the read-out relative to the threshold", the same kind of quantity.
**V2 Null non-degeneracy**: the read-out without injection (of order 1e-12 to 1e-8) is the null. The two read-outs with 2 times and 0.5 times injection must fall on the two sides of the threshold, and the three are not the same constant. Development results (tuning file p014): 2.0e-8 / 5.0e-9 against threshold 1e-8; 2.0e-6 / 5.0e-7 against threshold 1e-6; 2.0 % / 0.5 % against threshold 1 %.
**V3 Null shape**: this is not a statistical test, and there is no distribution. The denominators are the same as in the original registration (V4: the internal force norm of each group; V5b: the largest normal force; V3: the largest stress of that time step, with a floor of 1e-6 times the largest stress of that material).
**V4 Reachability**: the threshold comes from the plan and is not set by results. The double-precision rounding (of order 1e-12) is far smaller than the differences to be told apart (half the threshold to 2 times), so it is reachable in principle. The largest error of V3 without injection is 1.5e-8, and added to 5e-7 it is still below 1e-6.
**V5 Comparability**: the three read-outs differ only in the injected amount. The state, the input and the formula are all the same.
**V6 Composite score**: not applicable (there is no weighted sum).
**V7 Scale contrast**: the known detectable effect is the injected amount itself (2 times the threshold). There is no middle zone of "amplitude not large enough": if the 2 times is not caught or the 0.5 times raises a false alarm, it is a fail (不通過).

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- Gate: the read-out without injection must reproduce the original registered value (with the tolerances above). If it cannot be reproduced, the program or the input differs from the original registration, and that case is void (write "cannot be judged"). We do not look at the injected rows.
- Each case passes (通過) when all 2-times rows are caught and all 0.5-times rows raise no false alarm.
- Overall verdict: write "pass" only when all five commands (V4 two, V5b one, V3 two) pass. If any one fails, write "fail", and mark the original pass verdict of the corresponding item (V3, V4 or V5b) in `VERIFICATION.md` as "discriminating power of the read-out not proven".
- A pass this time **does not** add to the count of passed plan items.

## Background consistency (whom this prediction must agree with)
- `docs/GPUFE_VERIFICATION_PLAN.md`: consistent. Item 4 of section 2 requires the injected amount to be 2 times the threshold; this one does so. The thresholds are unchanged.
- `results/gpufe_verify/v2/GPUFE_STAGE1A_CONCLUSION_AUDIT.md`: consistent. The erratum has already withdrawn the statement "the control proves discrimination". This one fills that gap, and the original verdict is not judged again.
- `results/gpufe_verify/v2/GPUFE_V3_CONCLUSION_AUDIT.md`: consistent. Same as above. The original control moved only the first stiffness, and was 20 to 200 times the threshold.
- `results/gpufe_verify/v2/v_ctl2x_v4_dev_p014.json`: consistent. Development result (tuning file): every row caught at 2.0e-8, no false alarm at 5.0e-9.
- `results/gpufe_verify/v2/v_ctl2x_v3_dev_p014.json`: consistent. Development result: caught at 2.000e-6 to 2.003e-6, no false alarm at 5.000e-7 to 5.03e-7.
- `results/gpufe_verify/v2/v_ctl2x_v5b_dev.json`: consistent. Development result: caught at 0.0200, no false alarm at 0.0050. V5b has no input file, so the registered run and the development run are the same computation. It can count only as a record, not as a blind test.
- `human_study/DECISIONS.md`: consistent. Restriction R04 stays. The result of this one does not lift R04.

## Predictions made in advance (right or wrong, both recorded)
- Probability that all five commands pass: 95 %. The most likely places to go wrong: the fibre material group of the full segment file (this defect was not run during development), and the cortical bone, which has the largest error without injection in the two V3 states (1.5e-8).

## What must not be said
- Do not say V3, V4 and V5b are therefore "more right": this one says only that the read-outs can tell apart errors on the two sides of the threshold. It does not say the programs under test have no errors.
- Do not say the read-outs catch all kinds of errors: only one kind of defect was injected (V4: a gain error in the fixed coordinate system; V5b: a proportional error of the normal force of the sliding branch; V3: a proportional error of the whole set of moduli). The statement that the original control of V4 "cannot fail" does not change.
- Do not say the main read-out of V5b therefore has testing power: the normal force of the new formulation is computed before the stick-slip branch, so by its construction the main read-out is always 0, and V5b is still a regression check.
- Do not count this as a new passed item. The pass count is unchanged (3 of 23 numbered items pass in full, plus the sub-item V5b).
- Do not say gpufe is "verified": R04 stays.

## Output
`results/gpufe_verify/v2/v_ctl2x_v4_ctl2x_prod.json`, `v_ctl2x_v4_ctl2x_fsu.json`, `v_ctl2x_v5b_ctl2x.json`, `v_ctl2x_v3_ctl2x_p105_ext.json`, `v_ctl2x_v3_ctl2x_p093_flex.json`, `GPUFE_CTL2X_CONCLUSION_AUDIT.md`.
