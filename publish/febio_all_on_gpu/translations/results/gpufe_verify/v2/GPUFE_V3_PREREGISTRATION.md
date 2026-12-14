<!-- translation of results/gpufe_verify/v2/GPUFE_V3_PREREGISTRATION.md; source sha256 eecb479167d7aaf84bf4b761da9626c43e615718352824ead35445b11274e132 -->
# Pre-registration of GPUFE_V3

Written: 2026-12-13 17:59 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
V3 of the verification plan: for each material, over the strain range that production calculations actually meet, does the stress computed by gpufe equal the stress of FEBio?
Gate 1 checked only one deformation state per material. If a material formulation is wrong at large strain or for some parameter set, gate 1 cannot see it, and the results of the whole model will be silently off.
Method: from one solved production state, take the deformation gradients that actually occur in each material, 200 for each. Let FEBio compute a single-element model with the same material settings, and compare the stress one by one.

## Data and construction (fixed in advance)
- gpufe: `gpufe/` at commit `b05337d`. Program `gpufe/verify/v03_materials.py`. GPU 0, 2 CPU threads. Each one is run only once.
- Two reserved inputs and their solved states (the t 4.0 states left by the registered computation of V21D; the material parameters of these two designs were not used during development):
  1. `human_study/al_v2/pilot_mu03rN/p105/w_extension/case.feb`, state `results/gpufe_verify/v2/runs/v21d_p105_ext/final.pt`, label `v3_p105_ext`.
  2. `human_study/al_v2/pilot_mu03rN/p093/w_flexion/case.feb`, state `results/gpufe_verify/v2/runs/v21d_p093_flex/final.pt`, label `v3_p093_flex` (flexion, the moment reaches up to 3000 N·mm, and the strain is larger than in extension).
- Sampling (fixed by the program): for each material take the 20 integration points with the largest strain, and take the other 180 evenly by the rank of their strain size.
- FEBio: a single-element model (displacement prescribed on all nodes, uniform deformation, one deformation gradient per time step), with stress written out with 12 significant digits. It uses the same FEBio executable as gate 1. This is a single-element computation of a few seconds, not a FEBio case of the platform.
- The states come from gpufe and not from FEBio result files: the strain in a FEBio result file is single precision, and here we need only "deformation gradients that cover the actual range". Who solved them does not affect the comparison.

## Read-out (fixed in advance)
- For each material: the largest |stress difference| among the 200 samples ÷ max(the largest stress component of that sample, 1e-6 × the largest stress among the 200 samples of that material).
  The floor of the denominator is a necessary correction found during development: some samples contain undeformed elements (stress 1e-12 MPa). There, the rounding error of the prescribed displacement (1e-12 MPa) is the whole stress, and dividing by it has no meaning.
- Threshold: each material ≤ 1e-6 (the "Prop" threshold of the plan, already adopted).

## Ruler checks (seven gates)
**V1 Dimension**: the read-out is the stress difference divided by the stress (dimensionless). The question asks whether the stresses are the same, so it is the same kind of quantity.
**V2 Null non-degeneracy**: the control is the gpufe stress after the first stiffness parameter of the material is raised by one part in ten thousand, against the same FEBio stress, one for each material. It should be clearly larger than the threshold.
**V3 Null shape**: this is not a statistical test. Can the denominator degenerate? Yes (undeformed samples). It was handled with the floor, written in the read-out definition.
**V4 Reachability**: the development result on the tuning file was at worst 2.6e-8, and the control was 1.7e-5 to 2.0e-4. The threshold 1e-6 lies between the two, so it can be reached and can also be failed. The threshold comes from the plan.
**V5 Comparability**: both sides read the same material settings and the same set of node displacements. FEBio writes the stress with 12 significant digits, so the floor of the relative difference is about 1e-12.
**V6 Composite score**: not applicable.
**V7 Scale contrast**: known detectable effect = the control row (stiffness difference of one part in ten thousand → stress difference of 1.7e-5 or more). A read-out above 1e-6 is a fail (不通過).

## Gates and criteria (if the control fails, the result is void, we end early and do not look at the main result)
- Control: the control row of each material is > 1e-6. If the control row of any material is ≤ 1e-6, the result of that material is void (the read-out cannot see a wrong material constant).
- The FEBio single-element computation must end normally. Otherwise that material is "not computable (算不出)".
- Pass (通過): every material of both input files is ≤ 1e-6, the controls all hold, and FEBio ended normally in all cases. If any one fails, the verdict is "fail" and we say which one.

## Background consistency (whom this prediction must agree with)
- `docs/GPUFE_VERIFICATION_PLAN.md` V3: consistent. The threshold follows the plan. The plan says "take F from the production xplt". This time we take it from the solved states of gpufe, and the reason is written above.
- `results/gpufe_verify/v2/v03_materials_dev_p014.json`: consistent. The development result on the tuning file (six materials, 4.7e-12 to 2.6e-8).
- `results/gpufe_verify/gate1/gate1_report.json`: consistent. Gate 1 had one deformation state per material, difference < 5e-12.
- `results/gpufe_verify/v2/GPUFE_V21D_CONCLUSION_AUDIT.md`: consistent. This time we use the states left by V21D only as the source of the deformation gradients. V21D failing and the material formulation being right are two separate things, but if this one fails, it is the first candidate cause of the V21D flexion difference.
- `human_study/DECISIONS.md` 2026-11-06 item 3 and restriction R04: consistent. The result of this one does not lift R04.

## Predictions made in advance (right or wrong, both recorded)
- Probability that every material of both passes: 90 %.
- If it fails, the most likely cause is the cage soft material with the largest strain in the flexion state (pre-strained Gent, whose formulation is most sensitive near the stretch limit).

## What must not be said
- Do not say the fibre material of the full segment is verified: the production friction files have no fibre material, and this one does not cover it (gate 1 had only one deformation state).
- Do not say it covers the material parameters of all designs: there are only the parameter sets of two designs, plus the development result of the tuning design.
- Do not say element integration or assembly is right: each sample here is a single element under uniform deformation.
- Do not say gpufe is "verified": R04 stays.

## Output
`results/gpufe_verify/v2/v03_materials_v3_p105_ext.json`, `v03_materials_v3_p093_flex.json`, `GPUFE_V3_CONCLUSION_AUDIT.md`.
