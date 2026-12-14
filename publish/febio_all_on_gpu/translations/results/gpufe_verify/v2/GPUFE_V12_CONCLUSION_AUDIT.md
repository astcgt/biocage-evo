<!-- translation of results/gpufe_verify/v2/GPUFE_V12_CONCLUSION_AUDIT.md; source sha256 a27b24fddce3e47c2d964124621f27750b1fea823fd5938202412046f376c59f -->
# GPUFE_V12 conclusion audit

**Audit time**: 2026-12-14 18:41 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V12_PREREGISTRATION.md
**Verdict**: fail (不通過)

## Conclusion sentence

V12 (no drift while stuck) is registered as "fail" (looking at the shipped default). When a soft block (10 MPa) is under a constant force of 0.9 times the friction limit, the current algorithm drifts 0.047, 0.082 and 0.115 mm in the holding segment (10, 20, 40 increments), which exceeds 0.01 mm, and the more increments, the more it drifts; after loading three times in a row it slides a further 0.021 to 0.024 mm. For the other three reports (soft block at 0.5 times, hard block of 650 MPa at 0.5 and 0.9 times) the current algorithm stays within 0.0023 mm (shipped default at most 0.0018 mm; 0.0023 is the leg with narrowed rounding).
With the option `friction_anchor='return_map'` (default off) switched on, all four reports pass: the drift is at most 0.00073 mm, and the difference between increment counts is at most 0.00025 mm.

## 1. Method

- Physical quantity measured by the instrument: the difference of the position of the rigid plate along the direction of the tangential force between two moments (mm): the drift of the holding segment, the accumulation of repeated loading, and the difference among the three increment counts.
- Physical quantity of the truth / comparison object: the exact answer of the stick state is 0 mm (no motion under a constant force, independent of the increment count); threshold 0.01 mm.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each computation is one definite displacement difference against a line fixed in advance (0.01 mm); there is no sampling distribution and no denominator.

- Sample size: n = 4 reports x 6 computations (2 histories x 3 increment counts) x 4 legs = 96 gpufe results; the 5 registered names each ran once, all exit codes are 0.
- Coverage: all 96 results converged to t = 1. One kind of deck (block on block, static step, force control, mu 0.3, normal force 6 N); stiffness 10 and 650 MPa; tangential force 0.5 and 0.9 times the limit.
- Denominator / null distribution shape: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v12_reg_readout.json).

## 3. Background

- This conclusion must be consistent with the following earlier results / literature:
  - docs/GPUFE_VERIFICATION_PLAN.md: consistent. The plan says the current algorithm drifts 0.03 to 0.06 mm at 0.9 uN and names the return-mapped anchor as the fix; this time it is 0.047 to 0.115 mm (normal force 6 N).
  - results/gpufe_verify/v2/v12_dev_E10_r09b.json: consistent. On the development deck (normal force 4 N) the current algorithm gives 0.026 to 0.077 mm and the option below 0.0005 mm.
  - results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md: consistent. V11 tests "keeps sliding", and the current algorithm passes; V12 tests "stays stuck", and the current algorithm fails close to the limit. The two do not conflict: while it keeps sliding, taking a new anchor at every step does not affect the ratio.
  - results/gpufe_verify/v2/v17h_block_slip_onset.json: consistent. The behaviour of FEBio 4 (without stick-memory) taking a new anchor at each increment and drifting has been recorded before; this time it drifts 0.11 to 0.46 mm on the soft block at 0.5 times.

## 4. Logic

1. The 5 registered names each ran once with exit code 0; the read-out file lists the four reports and parameters written in the registration (evidence: results/gpufe_verify/v2/v12_reg_readout.json)
2. Control passes: the drift of FEBio on the hold history of `reg_E10_r05` is 0.1141, 0.2281, 0.4562 mm, the same as the fact table (within 0.001), so this program can see drift (evidence: results/gpufe_verify/v2/v12_reg_E10_r05.json, results/gpufe_verify/v2/v12_facts_E10_r05.json)
3. The default path is not changed by the option: the two decks that can be reproduced bit for bit are bit-for-bit identical to the registered results (evidence: results/gpufe_verify/v2/v07_repeat_dev_v12_T.json, results/gpufe_verify/v2/v07_repeat_dev_v12_F.json)
4. `shipped` leg on `reg_E10_r09`: holding-segment drift 0.047, 0.082, 0.115 mm; accumulation of repeated loading 0.021, 0.024, 0.024 mm, and the holding segment after it 0.012, 0.017, 0.034 mm; the difference among the three increment counts is 0.067 mm -> fail. The other three reports have a maximum of 0.0013, 0.00001, 0.0018 mm -> pass. The leg as a whole fails (evidence: results/gpufe_verify/v2/v12_reg_E10_r09.json, results/gpufe_verify/v2/v12_reg_readout.json)
5. The `narrow` leg goes in the same direction: `reg_E10_r09` has a maximum of 0.108 mm -> fail; the other three reports have a maximum of 0.0023 mm (evidence: results/gpufe_verify/v2/v12_reg_E10_r09.json, results/gpufe_verify/v2/v12_reg_E650_r09.json)
6. `rmap` leg: the four reports have a maximum of 0.0003, 0.00073, 0.0000, 0.00004 mm, and the difference between increment counts is at most 0.00025 mm -> pass. `rmap_narrow`: the drift of all four reports is 0.0000 mm, and the difference between increment counts is at most 0.0002 mm -> pass (evidence: results/gpufe_verify/v2/v12_reg_readout.json, results/gpufe_verify/v2/v12_reg_E10_r09.json)
7. Predictions right and wrong: items 2, 3, 4, 5 are right. The verdict of item 1 is right, but the range is wrong: the predicted drift was 0.02 to 0.10 mm, and the actual value reaches 0.115 mm (evidence: results/gpufe_verify/v2/GPUFE_V12_PREREGISTRATION.md, results/gpufe_verify/v2/v12_reg_E10_r09.json)

## 5. Scale

- This effect: on `reg_E10_r09` the smallest failing number of the current algorithm is 0.0117 mm (holding segment after repeated loading, 10 increments); the largest is 0.115 mm (holding segment, 40 increments).
- Effect known to be detectable in the same data: threshold 0.01 mm; on the same report the maximum with the option on is 0.00073 mm.
- Ratio: 1.17 (0.0117 / 0.01). This is the cell closest to the threshold; the other failing cells of the `shipped` leg are 1.7 to 11.5 times the threshold, so it is not a marginal fail.

## 6. What cannot be claimed

- We cannot say "V12 passes": the item verdict looks at the shipped default. It passes only with the option on; whether to make it the default is the PI's decision, and changing the default means V11 and the gates must be confirmed again with the new default.
- We cannot say "how much the slip of the formal decks was overestimated": these are small blocks, static steps, force control. How much the current algorithm drifts on the formal decks (dynamic steps, stiff PLCL) has not been measured; here the drift of the hard block (650 MPa) is only 0.002 mm.
- We cannot say "FEBio drifts, so the platform verdict is wrong": the formal FEBio decks have stick-memory on; the FEBio here has it off.
- We cannot say this is an independent verification: the decks are of the same kind as the development decks, with only the normal force and the stiffness changed; the numeric threshold for "independent of the increment count" was set by me.
- We cannot lift restriction R04 or change the capability labels; neither the defaults nor the thresholds were changed.
