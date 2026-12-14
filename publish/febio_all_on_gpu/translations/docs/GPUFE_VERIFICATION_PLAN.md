<!-- translation of docs/GPUFE_VERIFICATION_PLAN.md; source sha256 ede2b7e476cb994011fab5d72d0bd114970c54b77ae9adc6dc56208afa16aa64 -->
# gpufe verification plan (own GPU solver vs FEBio)
Version v0.2, 2026-11-05 (v0.1 revised after independent review; review record in section 9). **Stage 0 has triggered the stop-loss. From stage 1 on, we wait for the PI to decide (`human_study/PI_PENDING_DECISIONS.md`).** The thresholds are registered here in advance. A change must be entered in `docs/DECISIONS.md` with a reason. Do not change a threshold to make a test pass.
**Note 2026-12-13**: The "Status" columns of the tables in section 4 and the stop-loss statement in the line above show the state of 2026-11-05. They are left unchanged on purpose (section 10). For the current state, read only `results/gpufe_verify/VERIFICATION.md`. The thresholds have not changed.
Results go in `results/gpufe_verify/v2/`, code goes in `gpufe/verify/`. A threshold marked "Prop" is a proposal. Stage 1 starts only after the PI agrees.

## 1. Purpose (this decides how strict the verification must be)
gpufe is the L1 quick screen of the evo loop: it ranks designs fast and rejects clearly bad designs. FEBio L2 then confirms the selected designs. Restriction R04 stays until the conditions in section 8 are met.
There are two final criteria: it must not let through a design that should fail, and it must be fast enough over FEBio plus cuDSS to be worth using.
Out of scope: validation against experiments (gpufe inherits the Herron validation of the model only to the extent that equivalence is proven); the scope limits of R07 and R08 stay as they are.

## 2. Logic line (analogy: checking a new scale)
First check the scale with standard weights (analytical solutions, physical laws). Then compare it with the old scale (FEBio), but first learn how accurate the old scale is. However accurate the new scale is, there is no reason to buy it if it is slower than the old one. So measure speed first.
1. **Layers**: is the code right (code verification), then how large is the numerical error of this calculation (solution verification), then is it good enough for the use (context of use). Basis: ASME V&V 10-2019, ASME V&V 40-2018, Oberkampf & Roy 2010, Anderson, Ellis & Weiss 2007.
2. **Name the source of truth for each item**: an analytical solution or a law comes first. FEBio serves only as the reference for "are the equations the same". The reference for friction is the law (PI 2026-10-27).
3. **Measure the error of the reference itself**: with the same input, FEBio friction can differ, 0.456 vs 0.637 mm (p077 / p139, same sha256). Quasi-static frictional contact may in theory have non-unique solutions (Klarbring 1990; Andersson & Klarbring 2001), so path sensitivity is not always a bug. The friction comparison is made against a band.
4. **A test must be able to discriminate**: each test records that the feature was really used (facet force > 0, sliding fraction > 0). For a negative control, the injected amount is 2 times the threshold of that test, and the test must catch it. (If the injection is too small, failing to catch it does not mean the test is good. If it is too large, the test does not discriminate either.)
5. **Guard against fooling ourselves**: thresholds are registered in advance. One solver setting runs through all gates, with no tuning per problem. Every report carries the git hash, the input sha256 and the settings (`gpufe/verify/prov.py`). When the code changes, the lower layers rerun. No statistical test is used to judge a deterministic error. We compare the worst case against the threshold.

## 3. Preparation work (not tests, but nothing runs without it)
| ID | Work | Reason |
|---|---|---|
| P1 | Implement the single-axis rotation drive of the generic rigid joint. A partial rotation specification must not be skipped silently (newton.py:216-217) | The drive of the production window is exactly this. feb.py currently drops the whole block |
| P2 | Make the time curves of both the friction coefficient and the penalty take effect | Production μ rises from 0 to 0.35 only during t 2–2.3. feb.py drops `fric_coeff lc`, so gpufe uses 0.35 from t 0 |
| P3 | Define what the L1 approximation targets | The production window is dynamic (density term). gpufe is static. The two equations differ. The PI must decide whether L1 aligns with the static limit or with some density |

## 4. List
Truth: L = analytical solution / law; F = FEBio; I = internal consistency. Threshold source: PI = you set it; Exist = already registered; Prop = proposal.

### A. Purpose first
| ID | What to verify | How to verify | Threshold | Status |
|---|---|---|---|---|
| V22 | Is it worth it (stop-loss) | Run tied p062 over the whole course, record against FEBio plus cuDSS with the same input, with timing per part. gpufe refactorises at every iteration, FEBio does not | ≥ 5 times faster and a completion rate not lower than FEBio (Prop) | **Not passed, stop-loss**: tied p062 FEBio plus cuDSS 844 s to t 9.5; gpufe 2164 s, stopped at t 9.05. 72 % of the time is in matrix factorisation. FSU flexion 44 s vs 72–122 s |

### B. With the same input, does it solve the same equations
| ID | What to verify | How to verify | Truth | Threshold | Status |
|---|---|---|---|---|---|
| V1 | File reading drops nothing silently | Classify every tag and attribute (used / ignored with a reason / defect). Echo nodes, materials and curves against FEBio. An auto penalty that finds no element must report an error. Stage-switch tests (lc16, lc17, ramp force, cage_hold release, tied plus sliding both effective) | F | 0 defects (Prop) | **Not passed**: `gpufe/verify/v01_reader_audit.py` lists 4 classes of defects in the production window |
| V2a | Same internal force in the same state | Output the FEBio static state with 12 or more significant digits (log format or dmp), feed it into gpufe, compare element stress and internal force. Measure the noise floor first | F | ≤ 1e-4 or the noise floor (Prop) | New test. xplt is float32, noise is about 2e-3 MPa, so it cannot be used directly |
| V2b | Same contact resultant | Resultant force and moment per interface. FEBio reruns with rtol > 0. The nodal and Gauss formulations and the normal difference (p50 / p90 / max 1.3° / 5° / 16°, reference configuration) cause differences | F | ≤ 5 % (PI tolerance) | New test |
| V3 | Materials are right over the production strain range | Take the F distribution from the production xplt, sweep 200 F for each parameter set of each material | F | ≤ 1e-6 (Prop) | Verified only with 1 F per material |
| V4 | Objectivity | Superimpose a rigid rotation. Stress must rotate with it and produce no false force | L | ≤ 1e-8 (Prop) | New test |

### C. Newton method and numerical error
| ID | What to verify | How to verify | Truth | Threshold | Status |
|---|---|---|---|---|---|
| V5 | Tangent and residual are consistent | Taylor remainder, avoiding the stick-slip switch points; F-0028 | I | Convergence order 1.9–2.1 (Prop); a deliberate approximation must be stated | New test |
| V5b | Force is continuous at the stick-slip switch | Same position, same normal force in stick and in sliding. DELTA sweep | I | Difference ≤ 1 % (Prop) | **Known defect**: the stick normal uses k·g, sliding uses a smooth function (DELTA 0.005 mm). At g = 5.4e-5 mm the normal force of the sliding branch is only about 0.5 % (by hand, to be measured) |
| V6 | One stopping criterion passes everything | Tolerance ladder 0.05 → 5e-4 N. Compute the force and moment balance of the whole model independently. The absolute floor of 0.05 N must not by itself declare convergence (newton.py:283) | I | Difference of the last two steps ≤ 0.1 % (Exist); one setting passes all gates | **Not passed**: the bending beam needs 1e-7 N, and sliding runs to completion only at 0.05 N |
| V7 | Reproducible | Same input, same GPU, twice; and once on another GPU | I | ≤ 1e-6 (Prop) | New test; FEBio does not pass this item |

### D. Contact (analogy: first check flat on flat, then round on flat)
| ID | What to verify | How to verify | Truth | Threshold | Status |
|---|---|---|---|---|---|
| V8 | Uniform pressure transfer | Contact patch test (Taylor & Papadopoulos 1991), using the public model of Zimmerman & Ateshian 2018 §3.3, with the fine surface in one pass as primary | L + F | Pressure deviation ≤ 1 % (Prop) | New test |
| V9 | Curved contact | Hertz (same model as Zimmerman §3.4) | L | Peak pressure ≤ 5 %, contact width difference ≤ 1 element (Prop) | New test |
| V10 | Effect of the formulation difference | gpufe uses node-to-triangle, FEBio uses Gauss integration on the surface. Viceconti 2000 shows that the contact formulation changes the micromotion prediction. Quantified by V2b, V8 and V9. The Gauss formulation is ported only if a threshold is exceeded | F | ≤ 5 % on the verdict metric (PI) | Press-fit force already differs by 4.1–10 %, and V5b may be part of the cause |

### E. Friction (the truth is the law, PI 2026-10-27)
| ID | What to verify | How to verify | Truth | Threshold | Status |
|---|---|---|---|---|---|
| V11 | F/N = μ when sliding | Block drag with μ 0.2, 0.3, 0.35, 0.5, Newton method. Control: Zimmerman §3.9, accuracy of the back-calculated μ (0.296–0.299 for 0.3) | L | ≤ 2 % (Exist) | **Passed (registered 2026-12-14 as GPUFE_V11)**: 8 decks, at most 1.27 % difference. Old state (November): μ 0.2 stopped at t 0.04 |
| V12 | Stick does not drift | Constant force 0.5 and 0.9 μN hold, and 3 cycles. Beyond the limit, switch to displacement control (a constant force has no quasi-static equilibrium). Increments 10 / 20 / 40. E 10 and 650 MPa. Measure only the drift in the hold phase (the elastic displacement T/ε does not count). F-0015 changes to return-map anchor (Wriggers 2006) | L | Hold-phase drift ≤ 0.01 mm (Exist NUM-13), and independent of the number of increments | **Partly not passed** (registered 2026-12-14, normal force 6 N): with the default setting on the soft block (10 MPa) at 0.9 μN the hold-phase drift is 0.047 / 0.082 / 0.115 mm (increments 10 / 20 / 40), and the other three cells are ≤ 0.0018 mm. With `friction_anchor='return_map'` on (default off), all four cells are ≤ 0.00073 mm and independent of the number of increments. Audit `results/gpufe_verify/v2/GPUFE_V12_CONCLUSION_AUDIT.md`. Whether to make it the default: pending item 63 |
| V13 | Partial slip | Cattaneo–Mindlin: c/a = (1 − Q/μP)^(1/3). Same material, a/h ≥ 20, displacement with far-field correction (Johnson 1985) | L | c/a difference ≤ 2 elements and ≤ 10 % (Prop) | New test |
| V14 | Torsion plus shear | Use the solved pressure distribution to compute μ∫p r dA as the reference (the pressure under a rigid disc on an elastic body is not uniform, π/4 μNR is 18 % higher than 2/3, so using the formula gives a false failure). Limit surface (Goyal 1991) | L | ≤ 2 % (Prop) | New test |
| V15 | Energy and coordinate invariance | Rotating the whole contact pair by 10° must not cause slip. Dissipation ≥ 0. External work = strain energy plus dissipation | L | Slip ≤ 0.001 mm, energy difference ≤ 1 % (Prop) | **Pass (通過)** (registered 2026-12-14, shipped default): displacement difference after a 10-degree rotation 7e-12 mm; worst energy balance 0.76 %; lowest dissipation on the books −0.45 % (allowed −1 %); difference of sliding dissipation within 0.19 %. Audit `results/gpufe_verify/v2/GPUFE_V15_CONCLUSION_AUDIT.md`. Not tested: rigid-body rotation of the whole contact pair during the computation |
| V16 | The difference can be explained | gpufe adds the FEBio anchor rule (including the reset after the first line search, see V17), with the same increments fixed. Compare the friction force / normal force ratio, which avoids the normal difference of V10 | F | Ratio difference ≤ 1 % (Prop) | **Partly not passed** (registered 2026-12-14): with the FEBio rule added (including the reset after the line search) gpufe against shipped FEBio differs by 0.32 %, 0.31 % and 1.05 % on three decks. The third exceeds the threshold by 0.05 percentage points (on the sliding plateau, cause not investigated). Without the reset after the line search the difference is 10.4 %. Audit `results/gpufe_verify/v2/GPUFE_V16_CONCLUSION_AUDIT.md`. The deviation in the test method: see pending item 65 |

### F. FEBio reference band
| ID | What to verify | How to verify | Output | Status |
|---|---|---|---|---|
| V17 | Uncertainty of FEBio friction | (a) Hold at a fixed angle and measure the drift per increment directly, predicted value 2T/ε. (b) Repeat with the same input. (c) Fixed-step density ladder (1e-6, 1e-7, 1e-8, 1e-9). (d) rtol on and off | A band; the suspicion in section 5 is confirmed or refuted | (a) At a fixed angle the cage drifts 0.06–0.18 mm, which violates the law. Fixed-density increment ladder: p139 extension 21 increments 0.462, 202 increments 0.616 mm, not converged; rtol does not solve it. Hold phase differs only in the number of increments: p062 54 increments 0.047, 355 increments 0.303 mm; p139 71 increments 0.167, 251 increments 0.461 mm, confirmed as an increment artefact. (e) Block: drift is proportional to the number of increments and inversely proportional to stiffness |

### G. Whole model
| ID | What to verify | How to verify | Truth | Threshold | Status |
|---|---|---|---|---|---|
| V18 | Gate 2, full segment in six directions | Rotation control (PI 2026-10-28; the gate2 code is still moment control). The main angle is prescribed, so it must pass the comparison; therefore compare M(θ) (normalised by 1.5 N·m), the θ at which the target is reached, the coupled rotation, the resultant facet force vector, and the ligament force. The AL tolerance of the FEBio reference is tightened to 0.02. It counts only if facet force > 0. "The two controls have the same end point" holds only for the full segment without friction. Verify it first with FEBio, and do not extrapolate it to the cage | F | Target θ 5 % (Exist), M(θ) 5 % (Prop), facet force 10 % (Prop) | 1 of 6, and the only direction that passed did not reach contact |
| V19 | Output connects to the verdict code | gpufe outputs the FEBio format and goes through the same e03 / e04 / e05 / e07. Feeding FEBio data must give the same result as the original | F | Identical (Prop) | None yet |
| V20 | Gate 3, tied cage | p062 plus radial plus family B, 3 designs in total, inserted into the two windows, compare the verdict metrics | F | ≤ 5 % (PI), 0 verdict flips | Not run |
| V21 | Gate 4, friction cage | Increment convergence ≤ 2 % (PI); penalty ≤ 5 % (PI); μ sweep monotonic; μ → large converges to the one-sided no-slip solution (not tied: 38–47 % of the area of a tied surface is in tension, F-0021); compare with the FEBio band | L + I + F | Outside the band by more than 5 % counts as a mismatch, unless the cause is already quantified | Not run |
| V23 | Release safety | Three classes (pass, grey zone (灰區), fail (不通過)). The width of the grey zone is taken from the band of V17. False releases 0. Sample L2 audits in each generation so that evolution does not exploit numerical loopholes (F-0015). The statistical power must be stated clearly: 0 false releases among 10 fails only guarantees a false-release rate ≤ 26 % (95 %) | F | At least 30 fail samples (upper limit about 10 %), false releases 0 (Prop) | Not run |

## 5. Problems found this time
- **File reading silently drops** the production rotation drive, the friction coefficient curve and the analysis type (P1–P3).
- **Gate 2 did not follow the PI rotation control of 10-28**. The "1 of 6" is a number from the old control. The facet force of gate2 also sums only the |force| of the first pass (gate2_fsu.py:43).
- **The friction formulation differs from FEBio**: node vs Gauss; keeping the stick point vs resetting at every increment. FEBio also resets once more at the first line search (derived from reading the code, consistent with the factor of 2 in 0.0151 vs 0.0075 mm, not measured).
- **The normal force is discontinuous at the stick-slip switch** (V5b).
- **FEBio translation grows with the number of increments (measured on two designs)**: with fixed density 1e-6 and only the step limit changed, at t 3.5, before any rotation, p139 grows from 0.004 to 0.147 mm and p062 from 0.006 to 0.133 mm; at t 3.9, p139 goes from 0.462 to 0.616 mm. The reviewer's hand-calculated production ε (40 to 50 thousand) underestimates this effect: the ε of the p139 surface layer is about 7400. There is no fine-step limit value yet.
- **Density has little effect on the moment**: p062 extension at t≈3.9 has moment 584 for 1e-6 and 550 N·mm for 1e-9, and neither reaches 1500. The 6224 of fric3 is a single false state (the largest of c3ramp2 at the same density is 589).

## 6. Order and stop-loss
1. **Stage 0 (in progress)**: V22 speed, V1 file-reading audit, V17(a) hold test, provenance.
2. **Stop-loss point**: when the V22 result is out, if it is not clearly faster than FEBio plus cuDSS and we cannot say where the speed is gained, stop and ask the PI whether to keep investing. This saves most of the work compared with the earlier placement in stage 4.
3. Stage 1: P1–P3 (the PI must decide P3), V3, V4, V5, V5b, V7, V2a.
4. Stage 2: V6, V8–V16. The friction law and the stopping criterion are settled here and the settings are frozen.
5. Stage 3: V2b, V18, V19, V20.
6. Stage 4: V21, V23.

## 7. Approaches not adopted, and why
- Manufactured solution (MMS, Roy 2005): when the discretisation is the same as FEBio, V2a and V3 are more direct. MMS does not easily cover friction with a history band. Add it when V2a cannot locate a difference.
- Kinetic energy ratio check: the old gate 5 was for explicit solvers. The current Newton method has no inertia term (F-0026).
- Using FEBio friction as the truth (rejected by the PI on 2026-10-27).
- V17 does not use a three-point extrapolation of the number of increments → 0 (three points cannot support an extrapolation, and the path is not monotonic).

## 8. Conditions for lifting R04
V1–V23 all pass, or the items not passed are accepted in writing by the PI; independent cross-check; `results/gpufe_verify/VERIFICATION.md` rewritten (F-0026).

## 9. Literature and review
**Bibliographic data checked online**: Zimmerman & Ateshian 2018, J Biomech Eng 140(8):081013 (public model repo.febio.org project 68); Andersson & Klarbring 2001, Phil Trans R Soc A 359:2519–2539 (full text not read); Klarbring 1990 (abstract only, relayed); Laursen & Simo 1993, IJNME 36(20):3451–3485; Alart & Curnier 1991, CMAME 92(3):353–375; Goyal, Ruina & Papadopoulos 1991, Wear 143(2):307–330; Viceconti et al. 2000, J Biomech 33(12):1611–1618; Anderson, Ellis & Weiss 2007, CMBBE 10(3):171–184; ASME V&V 10-2019; Oberkampf & Roy 2010; Roy 2005, J Comput Phys 205:131–156; Zavarise & De Lorenzis 2009.
**Seen only as secondary citations**: Taylor & Papadopoulos 1991. **Textbooks not checked this time**: Johnson 1985; Wriggers 2006. **Already in `paper/LITERATURE.md`**: ASME V&V 40 / FDA 2023, Maas 2012.
**Independent review (2026-11-05, the reviewer had not seen the conclusions and read only the code and the plan)**: 12 findings, 11 adopted into this version. Not all were adopted: for "density makes a large difference in the moment", after rereading drive.txt I confirmed only that 6224 is a single false state; 18755 was not reproduced, and the plateaus of the two densities differ by about 6 %. "Do friction only if the PI still needs it" was not adopted, because the PI made friction a design gate on 2026-11-03, but "measure speed first" was adopted. The reviewer ran no code, and hand calculations in the numbers are marked as such.

## 10. 2026-12-13 development resumed (v0.3 addendum, all other clauses unchanged)
- On 2026-12-13 the PI instructed us to finish the GPU implicit solver. Reading: the pause of 11-06 is lifted, and development and verification continue; restriction R04 is unchanged, and the lifting conditions in section 8 are unchanged.
- All thresholds marked "Prop" are adopted at the values written in this document (self-authorised (revocable), the PI can withdraw it) and are not adjusted by results.
- P1 rewritten: the production window no longer uses a rigid joint. It uses the relative prescribed angles of the rigid body (`prescribed type="relative"`, all three angles prescribed at the same time, translation free). This is what gpufe must support. A partial angle specification must still report an error and must not be skipped.
- P3 (originally to be decided by the PI) takes the recommended value first: gpufe solves the same equations as the production file, that is, steps whose analysis is dynamic carry the density term and the FEBio time-integration parameters. In addition, the read-out difference of the same problem in the static limit is reported as a sensitivity. Reason: first make "both sides solve the same equations" hold, so that differences can be attributed. It is listed as a pending item, and the PI can change it.
- The object of V1 changes to the current production files (`pilot_mu03rN` and the like: μ 0.3, relative-angle drive, stick memory, full Newton, min_residual). The defect list of 11-05 must be redone.
- The retest of V22 follows `results/gpufe_verify/v2/GPUFE_V22_PREREGISTRATION.md` (keep input p063, consistency gate of the solution).
- Write a conclusion audit for every gate before stating its result (`postflight --check`).
