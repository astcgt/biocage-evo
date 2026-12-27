# gpufe (in-house GPU implicit solver) - verification record

Status of 2026-12-24: **closed** (section "Closing" below; independent audits, both in the platform repository: 2026-12-13, `human_study/qa/audits/QA_AUDIT_2026-12-13_gpufe.md`; the closing records, 2026-12-24, `human_study/qa/audits/QA_AUDIT_2026-12-24_gpufe_closing.md`, see the paragraph "Independent audit of the closing records" of that section). Plan: `docs/GPUFE_VERIFICATION_PLAN.md` (23 items, V1-V23; "done" = section 8 of the plan; section 11 of the plan says how section 8 is read at the closing).

**Closed, not verified.** The verification plan was closed on 2026-12-24 with items that are unfinished or not passed, under a general answer of the PI as this line read it (section "Closing"). Closing ends the work; it is not a pass. The closing sentence, as `gpufe/verify/status.py` prints it:

> closed: 2026-12-24; 8 of the 23 numbered items passed in full; 14 gpufe items (V2, V5, V6, V8, V9, V10, V12, V13, V14, V16, V18, V20, V21, V23) ended as unfinished or not passed, each accepted by a written general answer of the PI (2026-12-22, 2026-12-23, 2026-12-24) that this line read as the recommended option of platform pending items 61, 62, 80, 92 and 93; none of the answers names an item by its number; each can be revoked; the solver is not verified; restriction R04 stays, and the accepted option says for good: gpufe results are not used to rank a design or to give a verdict, the label GPUFE stays suspended, design verdicts stay on FEBio; the acceptance closes the plan and lifts nothing

**Not complete, and closed in that state. Of the 23 numbered items 8 passed in full (V1, V3, V4, V7, V11, V15, V19, V22) and 2 sub-items passed (V2a, V5b); V1: passed with a gap that the PI accepted (the general answer of the PI of 2026-12-22 ("all as recommended"), platform pending item 75, option A): the plan names load curves against FEBio, but no FEBio output lists curve points; node sets and surfaces were not compared; the interpolation of smooth curves was not tested here; V7: passed only with the option deterministic on (off by default; on for runs that are compared: PI decision on pending item 52, option A, 2026-12-14, taken from the record in the platform DECISIONS of 2026-12-14 10:5x); with the default settings two runs differ by 1.2e-4 mm and 0.003 mm and the item does not pass; V15: the plan says dissipation >= 0; the registration allowed -1 % of the external work and read -0.45 %, which a later development run traced to the starting point of the test's own books (touching surfaces already carry a contact force of 3.2 N from the rounded penalty; with the books started there the lowest value is -0.0001 %); 160 increments were chosen from development runs; a rigid rotation of the contact pair during a run was not tested (accepted by the general answer of the PI of 2026-12-22 ("all as recommended"), platform pending item 66, option A); V19: the first registered verdict was not passed (the check "a run with and without plot output is the same run" failed 2 of 2); a second registered check (state bit-identical before and after every plot call, 580 of 580) passed, and the status was raised by the rule written in that registration: self-authorised, the PI can set it back to part; V2a: passed by the rule of its registration (2026-12-23, GPUFE_V2A) with the proviso written there: only the element stress was compared; the assembly of the nodal internal forces was not compared independently, and the rigid resultant has only a development number of one static design. What was compared: FEBio node positions of the same state put into gpufe; 2 designs not used in the development of V2a (one had been used in the development of the V1d check, both had been read by the V1 reader checks), 3 states each up to t 2, 51 judged block-states, largest relative difference 1.41e-5 against the threshold 1e-4; the controls (one parameter per material changed by 0.1 %) read 3.5e-4 to 1.0e-3 at the last state. Also listed by the registered runs, not judged, not part of the registered proviso: resultant on the driven rigid bodies of the two dynamic designs, relative 4.5e-8 to 5.9e-7 (contains an inertia term that was not checked). The cage blocks carry load only in the last state; 3 cage blocks of p146 at t 1.5 were not judged (noise floor above the rule). V5 itself is a
development result. The plan table has 25 rows (count sentence and item status: `status.json`, checked by
`gpufe/verify/status.py --check`). The registered comparison with FEBio on friction decks (V21a, a part of V21)
failed twice: with gpufe's own increments (V21A) and with FEBio's time points (V21D).**
**Restriction R04 stays: gpufe results are not used to rank a design or to give a verdict.** The acceptance of 2026-12-24 is for closing only. It lifts nothing.

What the solver is now: total-Lagrangian finite elements on the FEBio input decks of this project, Newton method with the
cuDSS direct solver on one GPU, static and dynamic steps (FEBio's generalized-alpha time integration), tied and sliding
penalty contact with Coulomb friction (consistent non-symmetric tangent), rigid bodies with FEBio's kinematics.

## Status of each item

Words used: PASSED = registered before the run, run once at a committed code state, conclusion audit checked. For V21C,
V21D, stage 1A and V3 the code state is proven by a git status record before and after the run; for V22 and V21A no such
record was kept (the result files carry a dirty flag; the reasons are written in their audits and cannot be re-checked).
FAILED = the same, with a failing result. DEV = development results only (V5: four registrations, none with a verdict that moves the status).
OPEN = no registered check has passed: the item was not started, or (V6) its registered checks were not passed (V6R) or could not be judged (V6W); the registration V6R fixed the word OPEN for V6 in both outcomes. The closing of 2026-12-24 changes no status word: an accepted item keeps its word (OPEN, DEV, part, FAILED), and its row says who accepted it and when.

| Item | Question | Threshold | Status | Evidence |
|---|---|---|---|---|
| P1 | relative prescribed rigid rotation; a partly constrained rotation must not be skipped silently | - | done (code) | `gpufe/newton.py` `_prescribe_rigid` (raises for 1 or 2 constrained axes) |
| P2 | load curves of the friction coefficient and of the penalty take effect | - | done (code) | `gpufe/solver.py` `_update_friction`; V1 value checks |
| P3 | which equations gpufe approximates | - | chosen: the production equations (dynamic steps); PI pending item 47 | gate 1e |
| V22 | worth it (stop rule): speed and completion on the tied decks | >= 5 times FEBio + cuDSS, C3 history within 5 % | PASSED: p062 9.3 times, hold-out p063 9.4 times, C3 within 2.7 % / 2.3 % | `v2/GPUFE_V22_CONCLUSION_AUDIT.md` (with an erratum: FEBio's thx / thy / thz are the rotation vector; verdict unchanged); regression on the working tree that became commit b6cc2c6: `v2/v22_speed_regress2_p062_tied.json` (961 iterations, as registered) (same 961 iterations, same 2.7 %) |
| V1 | the reader drops nothing silently | 0 defects | PASSED with a gap accepted by the PI (general answer of 2026-12-22, platform pending item 75, option A; the registered rule had kept the item at DEV until that answer). Earlier record: whole-tree audit, 0 defects and 0 unknown entries on the production friction decks (p014, p038 extension / flexion, p026) and the tied decks; restart step equals the last deck step. 2026-12-14: Step/Constraints is read (rigid joint, one form; others raise), 0 defects and 0 unknown on the p000 tied windows; the stick-memory restart check now applies only to decks with friction (it failed on a tied deck, where it has no meaning). 2026-12-22: echo check registered (GPUFE_V1B, passed): every value that FEBio 4 echoes at the head of its log against what gpufe holds after reading the same input, on 110 hold-out run folders (friction 42, tied 57, 8-cycle 9, older format 2): 113584 values, 0 defects (equal 73656, not in the equations 20786, fixed value 19040, replaced by FEBio 102); four planted defects (three values changed by 0.1 %, one node dropped) were all found. The 102 replaced values: FEBio sets `knmult` = 1 on a sliding contact with friction whatever the input holds, and uses it in the slip direction; gpufe has no such term (a candidate cause, not tested, for differences against FEBio with friction). The echo does not hold node coordinates, connectivity, load-curve points or the prestrain gradient: not checked. Auto penalty: a contact facet without an owning deformable element now raises an error (before: penalty 0 without a message); deterministic test of five cases passed; 0 such facets on 7 production decks. 2026-12-22, second registration (GPUFE_V1D, passed), three checks on hold-out inputs. (1) Stage switch: the real driver walks through every step and increment and is stopped at the first residual evaluation of each increment (nothing is solved); the state it has switched on is compared with the state the test builds from the XML on its own: 27 decks (friction 6, tied 8, 8-cycle 3, older format 1, hold-out load windows 6, joint-driven windows 3), 12610 increments, 611300 comparisons (rigid modes and force targets, positions of prescribed rigid bodies, node fixes such as `cage_hold`, the penalty factor each contact pass really receives, friction coefficient, ties, prestrain, tolerances, joints), 0 differences; a known motion and a known reaction are planted at the end of every step so that the reference of a relative prescription and the start of a ramped force can be seen; seven planted errors (for example a switch one increment late, a penalty factor 0.1 % off, a relative prescription read as absolute) were all found wherever they apply; tied and sliding contact on the same pair are both on in 9 decks. (2) Tag audit on 121 decks: 0 defects, 0 unknown entries. (3) Mesh against the FEBio plot file on 110 run folders: 28080474 coordinates equal bit for bit in single precision, 14952266 elements and 7150 springs with the same nodes, 0 differences; four planted defects found. Two more unsupported forms now raise an error instead of running silently: a surface load inside a step of a multi-step deck (it would stay on in later steps) and a rigid degree of freedom that is fixed after it moved (it would be put back to zero); deterministic tests passed; with the errors in place the stage-switch check ran the 27 decks of GPUFE_V1D again with 0 differences and no error (other decks were not probed). Why V1 stays DEV (written in the registration before the run): the plan names load curves against FEBio, and no FEBio output lists curve points; node sets and surfaces were not compared; the error paths are solver changes outside the plan; both go to the PI. Also not checked: the ramp start against a solved reaction, smooth load curves, the tangent's on / off switches | `v2/v01_reader_audit_dev.json`, `v2/v01_reader_audit_dev_holdout.json`, `v2/v01_reader_audit_tied_v22.json`, `v2/GPUFE_V1B_PREREGISTRATION.md`, `v2/GPUFE_V1B_CONCLUSION_AUDIT.md`, `v2/v01b_echo_reg.json`, `v2/v01c_auto_penalty_error.json`, `v2/GPUFE_V1D_PREREGISTRATION.md`, `v2/GPUFE_V1D_CONCLUSION_AUDIT.md`, `v2/v01d_stage_switch_reg.json`, `v2/v01_reader_audit_v1d_reg.json`, `v2/v01f_mesh_plot_reg.json`, `v2/v01e_step_load_error.json`; programs `gpufe/verify/v01b_echo_check.py`, `gpufe/verify/v01c_auto_penalty_error.py`, `gpufe/verify/v01d_stage_switch.py`, `gpufe/verify/v01e_step_load_error.py`, `gpufe/verify/v01f_mesh_plot.py` |
| V2 | same state, same forces (two parts: V2a, V2b) | see V2a, V2b | part: V2a registered 2026-12-23, passed with a proviso (row V2a: element stress only); V2b registered, the node rule not passed (row V2b) | rows V2a, V2b |
| V2a | same internal forces for the same state | <= 1e-4 or the noise floor | PASSED with a proviso (registered 2026-12-23, GPUFE_V2A; the rule and the status mapping were written in the registration): **only the element stress was compared.** FEBio (CPU, the build of the production windows) ran two designs that were not used in the development of V2a (`pilot_cyc8g56GNdt` p066, p146; p066 had been used in the development of the V1d stage-switch check and both had been read by the V1 reader checks; all steps dynamic; four cage mixture blocks) on a copy of the input file that only adds 12-digit log records (copy minus additions byte-identical to the source), to the first record after t 2. The node positions that FEBio printed at t 1.0, 1.5 and 1.995 were put into gpufe; its own material kernel gave the element-mean Cauchy stress. rel = largest stress-component difference in an element block / largest FEBio stress component of the block: 51 of 54 block-states judged, largest 1.41e-5 (p066) and 1.25e-5 (p146) against 1e-4; in the last state, the only one where the cage blocks carry load (0.98 to 3.05 MPa), at most 3.7e-6 and 6.0e-6. Controls (one stiffness number of one material x 1.001: E1 of cortical bone, E of trabecular bone and of material 5, G of the four cage mixtures) read 3.5e-4 to 1.0e-3 in their own block at the last state, the registered control gate, for all 7 materials (2.8e-4 to 1.0e-3 over all three states). Not judged by the noise rule (noise floor above 3e-5, not required blocks): three cage blocks of p146 at t 1.5 (rel 3.9e-5 to 5.8e-5 at 1.2 to 1.5 times the noise floor, stress scale 1.4e-4 to 2.2e-3 MPa). The largest readings sit in small-stress cage blocks at 1.2 to 1.6 times the noise floor; the bone blocks show a small repeatable difference above the noise floor (at most 6e-6), cause not examined. Proviso as written in the registration: "only the element stress is compared; the assembly of the nodal internal forces is not compared independently, the rigid resultant has only a development number of one static design". Also listed by the registered runs (wording added after the results; not judged, not part of the registered proviso): resultant force and moment on the driven rigid bodies of the two dynamic designs against FEBio, relative 4.5e-8 to 5.9e-7, with an inertia term that was not checked. Not covered: states after t 2 (release and load windows), contact, friction, convergence. Two checks that the read-out program does not make were made by hand (FEBio 24.7 and 23.1 min under the 45 min cap; all numbers finite). Deviations: the copy has no launch-preflight record of its own (the source case is valid); the scheduler placeholder of the lane was admitted 10 min after FEBio started; the hourly operations agent of the development tree re-pinned the threads of the FEBio process of p146 to four cores about 20 s before the lane stopped that run (the comparison is made on the state that FEBio printed, so the verdict does not depend on it) | `v2/GPUFE_V2A_CONCLUSION_AUDIT.md`, `v2/v02a_reg_readout.json`, `v2/v02a_reg_p066.json`, `v2/v02a_reg_p146.json`; development on p014: `v2/v02a_dev_p014_all.json` |
| V2b | same contact resultants | <= 5 % | part: registered twice 2026-12-14 (FEBio states of the platform set `tied_cov_split`, t >= 3.5; force and moment of each cage face against FEBio's own 'contact force' and traction). First (GPUFE_V2B): not computable, 16 of 48 units judged. Second (GPUFE_V2B2; 4 designs chosen from FEBio-only facts, 12 fixed units, 131 states, sliding force 5.6-92.7 N): node rule (`contact_points="nodes"`, the default point rule; run with `auto_penalty_modulus="febio"` and rounding 1e-5 mm, both non-default) **not passed**, max e_F 0.87, 11 of 12 units above 0.05; integration-point laws (options `contact_points="gauss"`, off by default, frictionless only) within 0.05: master normal max e_F 0.019, slave normal max 0.011. Tied interfaces and facet joints not tested (FEBio writes no force for them). Whether a result with an option on counts: PI pending item 61 | `v2/GPUFE_V2B_CONCLUSION_AUDIT.md`, `v2/GPUFE_V2B2_CONCLUSION_AUDIT.md`, `v2/v02b_v2b2_readout.json`; section "V2b" below |
| V3 | materials right over the production strain range | <= 1e-6 | PASSED: 12 material blocks (9 distinct parameter sets; the 6 cage sets were not used in development) of two solved hold-out states (p105 extension, p093 flexion; strain measure up to 0.94), 200 deformation gradients each against one-element FEBio models: worst 1.5e-8 (set by undeformed samples through the denominator floor); above the floor 2e-12 to 4e-12 for the cage materials and 3.4e-10 at most for bone. The control of the registered run (first stiffness parameter + 1e-4) is 20 to 200 times the limit. Control as the plan asks, registered afterwards (CTL2X): all moduli + 2e-6 reads 2.0000e-6 to 2.0002e-6 (flagged), + 5e-7 reads 5.0000e-7 to 5.0019e-7 (not flagged), 12 blocks. The fibre material of the intact segment is not covered | `v2/GPUFE_V3_CONCLUSION_AUDIT.md`, `v2/GPUFE_CTL2X_CONCLUSION_AUDIT.md` |
| V4 | objectivity | <= 1e-8 | PASSED: 7.6e-13 on a production friction deck (p131), 9.2e-13 on the intact segment deck (fibre material; the same model as in development, another load file). The control row of the registered script cannot fail and proves nothing. Control as the plan asks, registered afterwards (CTL2X): a frame-fixed gain error sized to 2e-8 reads 2.000e-8 (flagged) and one sized to 5e-9 reads 5.000e-9 (not flagged) in all 14 rows of the two decks. Element forces and springs only; contact objectivity is V15 | `v2/GPUFE_STAGE1A_CONCLUSION_AUDIT.md`, `v2/GPUFE_CTL2X_CONCLUSION_AUDIT.md` |
| V5 | tangent consistent with the residual | order 1.9-2.1; deliberate approximations stated | DEV: registered four times (2026-12-22 and 2026-12-23), no verdict that moves the status. First (GPUFE_V5; Taylor remainder with the master vertex normals held at the base state, contact pairs that switch state left out pair by pair, seeds 11-13): undetermined. 7 of 8 states pass with judged orders 1.996-2.004 (five small decks; a production release step with 251 stick and 1340 slip nodes; a tied production model with 293 frictionless nodes); the eighth, the dynamic load-window state of a production friction model (p079), is not resolved on 2 of 3 seeds (orders 1.81-1.94, still rising when the round-off floor is reached; no first-order plateau, bound 4.3e-5). Second (GPUFE_V5D; step-free: K v against the forward-mode derivative of the residual, 11 states, seeds 21-23): void by its own method gate (the reading of the symmetrised small deck, contact part, was to fall in 1e-3..1e-2; the three seeds read 6.0e-3, 5.0e-3 and 1.03e-2). Observed in the void registration, not a registered pass: with the normals held, the difference is at most 5.8e-16 of the whole-model K v on all 9 states (three of them dynamic load-window states with friction) and, for the contact part with its own denominator, at most 5.8e-14 on friction models and 3.7e-12 on the tied model; a planted error of 1e-6 reads 1.00e-6 in 27 of 27. Two deliberate approximations of the tangent, both measured: (1) master vertex normals are constants: as shipped the Taylor order is 1; size 1.3e-6 to 1.5e-3 of the whole-model K v on models with friction contact (3e-9 to 2e-8 on the tied model, where 2 frictionless nodes touch), 2.8e-5 to 5.5e-3 of the contact part; (2) where no friction is active and `matrix` is not 'general', the frictionless contact tangent is symmetrised: order 1; 1.0e-3 to 2.5e-3 of the whole-model K v on a small deck; on the tied production model p005 1.4e-3 in the sub-test with frictionless contact only and 1.8e-6 with the whole-model denominator. The tied production decks run with (2) by default. Inferred, not tested: the residual is computed without these approximations, so they can change the iteration path and the iteration count, and a converged answer only within the stop tolerance (the stop rule is the open item V6). Open for the PI (platform pending item 73): what to do with the void registration, whether stated approximations satisfy the item, whether the step-free criterion (threshold 1e-8, not in the plan) may stand beside the Taylor order; answered by the PI 2026-12-22 (new registration; pass with caveat after it passes; the step-free criterion may stand beside the Taylor order; no default change). Third registration 2026-12-22/23 (GPUFE_V5E; the instrument checks are a gate inside the program: exact tangent of a frictionless state 3.9e-16 to 4.4e-16, planted error 1e-6 read as 1.0000e-6, symmetrised tangent read as its own asymmetry within 2.1e-17; gate passed): not computable. 8 of 9 states are within 1e-8 with the normals held (all terms at most 5.7e-16, contact terms at most 5.8e-14, 24 controls each 1.0000e-6): four small decks, the release step of p117, the load windows of p105, p125, p110; stick, slip and frictionless contact covered; three states with dynamic friction. The ninth state, the tied design p011, was not reached: gpufe with shipped settings stops at t 3.35 with a residual of 1.0e7 N. Fourth registration 2026-12-23 (GPUFE_V5F, the tied class only; opened without a separate PI decision, flagged for the PI): not computable; the three tied designs p009, p018, p021 were not reached either (stops at t 3.50 to 3.55). Not a regression: the tied design p007 of the second registration still runs on the present code and reads 5.6e-16 (development check). Development runs on p011 (no verdict): in three configurations the last accepted increment was accepted by the displacement and energy ratios with a residual of 7e6 to 8.6e6 N (the deck sets rtol = 0; the stop rule has no residual test), so the stop rule accepted a diverged state; this joins item V6. No further registration of this kind before the divergence is handled or the PI decides **Closed 2026-12-24 in this state**: listed as an item accepted by the PI as unfinished (general answer of 2026-12-24, "important: all by the recommendations, straight to the end (put into the harness)", to a report that recommended option A of platform pending item 93; read as A; the PI can revoke with "93 B" or "93 C: ..."). The acceptance is for closing only; R04 stays. | `v2/GPUFE_V5E_PREREGISTRATION.md`, `v2/GPUFE_V5E_CONCLUSION_AUDIT.md`, `v2/v05e_reg_readout.json`, `v2/v05e_regsym_readout.json`, `v2/GPUFE_V5F_PREREGISTRATION.md`, `v2/GPUFE_V5F_CONCLUSION_AUDIT.md`, `v2/v05f_reg_readout.json`, `v2/v05d_dev_regress_p007.json`; program `gpufe/verify/v05e_tangent_gate.py`; `v2/GPUFE_V5_PREREGISTRATION.md`, `v2/GPUFE_V5_CONCLUSION_AUDIT.md`, `v2/v05c_reg_readout.json`, `v2/v05c_regsym_readout.json`, `v2/GPUFE_V5D_PREREGISTRATION.md`, `v2/GPUFE_V5D_CONCLUSION_AUDIT.md`, `v2/v05d_reg_readout.json`, `v2/v05d_regsym_readout.json`; programs `gpufe/verify/v05c_taylor_normals.py`, `gpufe/verify/v05d_tangent_ad.py`; earlier `v2/v05_tangent_w_extension.json` |
| V5b | force continuous at the stick / slip switch | <= 1 % | PASSED: normal force identical in stick and slip (difference 0) for the rounding widths 0.005, 1e-4, 1e-5 mm. With the present law (one normal-force function for both states) the difference is 0 by construction: this is a regression check against a return of the old law, a deterministic formula check for which registration has no blind value. Control registered afterwards (CTL2X): the normal force of a node not in stick times 1.0204 reads a spread of 2.00 % (flagged), times 1.0050 reads 0.50 % (not flagged), 23 rows; not a blind test (no input file). One node on a flat facet only | `v2/GPUFE_STAGE1A_CONCLUSION_AUDIT.md`, `v2/GPUFE_CTL2X_CONCLUSION_AUDIT.md` |
| V6 | one stop rule passes every gate | last two levels within 0.1 % | OPEN (gates 1b-1d still use the relaxation solver with their own tolerances). Exploratory count on the six registered windows (no verdict): the final residual is at or below the 0.05 N floor in 1286 of 1293 static increments and in 647 of 770 dynamic increments (median 0.01 to 0.04 N), so the floor, which the plan does not allow as the only criterion, can have decided most increments; the reports do not keep which criterion fired (upper bound). Development 2026-12-14 (no verdict): the solver now records which rule accepted each increment. With the Newton solver and the tolerances of the deck, gates 1b and 1e FAIL at the 0.05 N floor (2e-3 to 9e-3 against 1e-3) and gates 1b-1e pass with the floor off; but with the floor off the full p014 friction deck stopped once at t 2.425 (no convergence, residual 0.045 N) and needed 2991 instead of 1333 iterations the other time, and the tied p062 deck needs 1367 instead of 961. So no single rule passes every gate and finishes the friction decks yet. Inside the load windows the 0.05 N floor changes the slip by 0.7 of the 0.1 % bound (bound = 0.1 % of max(slip, 0.031 mm)) on p014 and p062 Development 2026-12-22 (no registration, no verdict; design p014 unless named): the solver has an option `cycle_accept` (off by default) that accepts an increment when the iterates swing between two states with a node amplitude at or below the limit; a unit test of eight sequences passed. Rule C (floor off, deck tolerances, cycle limit 3.1e-5 mm): gates 1b-1e pass; the extension decks of p014, p026, p038, p079 finish (5 two-state patterns in all, 3.8e-6 to 8.3e-6 mm, all in the release step). But C is not converged against its tolerance: against tolerances / 10 the slip differs by 2.5 times the 0.1 % bound in the load window (same 30 increments at every level; two identical runs differ by 7.6e-14 mm there); the ratio tests accept residuals of 0.1 to 2.4 N in dynamic steps; the moment balance reads 1.35e-3 against 1e-3 at 1 of 30 window increments. Rule D (C with tolerances / 10): gates pass as one fixed setting; in the window it agrees with / 100 (0.40 of the bound), balance 3.9e-4, 13 % more iterations; but the full run stops in the release step at t 2.945 (60 iterations, residual 0.027 N, no two-state pattern, after 6 cuts). In the release step the two levels did not use the same increments (0.01 at deck tolerances; 0.005 at / 10 after one cut at t 2.015, never regrown), so one more run, C on the increments of the / 10 run, separated the two effects: tolerance effect at equal increments at least 1.4 times the bound (4.3e-5 mm at t 2.935, 187 shared times); increment effect at deck tolerances at least 11 times the bound (3.5e-4 mm at t 2.93). Both are lower limits: each is largest at the last compared time, the run on the fine increments stopped at t 2.935 (the read-out was planned up to t 2.94), and the rest of the step was not measured (two runs on the same increments differ by 6.2e-6 mm; report `v2/v06d_release_separation_dev_p014.json`). C on the 0.005 increments stops in the same way at t 2.935 (60 iterations, residual 0.033 N, not a two-state pattern, after 6 cuts), while the runs of C on 0.01 increments finish (p014 twice, p026, p038, p079; none of the five had a cut in the release step, and one cut would put a run on the 0.005 increments). Both stall residuals (0.027 and 0.033 N) are below the shipped 0.05 N floor, which may be why the shipped rule finishes (inferred, not tested). So the stall was seen with the 0.005 increments at both tolerance levels and not with 0.01 increments (inferred from these runs of one design; the mechanism was not investigated), and the slip in the release step is not converged in the increment size (the increment ladder is item V8). An increment grows back only after an increment of 6 iterations or fewer without a cut, which these steps never give, so one cut halves the rest of a step. So no single stop rule passes with the present solver; the static release step is the obstacle. Registered comparisons need deterministic runs, which do not fit on GPU 0 while another account holds 20 GB there. The way forward is a PI decision (platform pending item) 2026-12-23 (development, design p014, no registration, no verdict): the cause of the stall in the release step was found. At each increment start the anchors of the re-anchored friction nodes were placed with the facet normal, while the force law uses the interpolated vertex normal (angle between the two on the nodes in contact, two contact surfaces of design p014: median 1.3 to 1.5 degrees, 90th percentile 3.6 to 4.0, largest 7.3 to 9.0). The stick trial then starts at 7 to 8 times the friction limit (median), and every increment starts with a residual that does not shrink with its size (0.17 to 0.21 N at t 2.93, force scale 1.26 N; 0.12 to 0.14 N at t 2.5, force scale 5.1 N). The new option value friction_anchor='return_map_law' (default unchanged) places the anchors with the normal of the force law: the first residual is proportional to the increment size (0.0514 N at 5e-3, 0.0128 N at 1.25e-3); the release step takes 100 increments / 396 iterations and 199 / 764, without a cut or a cycle acceptance (before: 186 / 3545, then the stall). Rule E = C + this option: release-step noise 0.03, increment effect 0.03, tolerance effect 0.01 of the bound (before 0.2, 11.2, 1.4, measured to t 2.935); gates 1b to 1e (four) pass, each with its own deck tolerances; four full runs finish. Not shown for the dynamic window steps. The tolerance ladder of the windows with E does not close (slip as a vector; deck tolerances against / 10: 2.9 times the bound in the load window, 9.5 in the rotation step; / 10 against / 100: 106 and 144; the / 100 level is 2.7e-3 mm away at t 3.10, 5.5e-3 mm at t 3.20, 4.4e-3 mm at t 3.5 and 6.4e-4 mm at the end of the window, 0.78 of the bound there). But these runs do not isolate the tolerance: runs with identical settings differ by 4.3 to 7.6 times the bound in the load window and 2.4 to 41 in the rotation step, and two runs at equal tolerances with different earlier increments by 46 (270). The large differences go with a cut in the rotation step at a different time (the / 100 run was cut at t 3.075, just before it leaves the other two); two runs with the same cuts still differ by 2.4 (4.3) times the bound. So the cause is not separated (stop rule, increment path after a cut in a dynamic step, or run-to-run differences without the deterministic option). Balance (larger of the force and the moment ratio, as on 2026-12-22): 8.0e-3 at deck tolerances and 1.2e-3 at / 10, both over the limit 1e-3; 2.4e-4 at / 100 (force alone 2.3e-3, 3.5e-4, 5.2e-5); other runs with the deck tolerances read 3.7e-3 to 3.7e-2. Registered 2026-12-23 (platform pending item 83 option A: one block of 4 GPU hours). GPUFE_V6W (p014, both dynamic steps from one stored state, one list of increments, deterministic option on; verdict on tolerances / 10 against / 100): cannot be judged. The list of increments could not be held (both deterministic runs were cut at t 3.08125 with max_newton 240), the / 10 leg was stopped by the operator and the / 100 leg was not started. Listed, not judged: the deterministic repeat differs by 0 (3 times before the cut); two runs with equal settings and the option off differ by 7.2 times the bound before the first cut. GPUFE_V6R (release step, rule E, deterministic option on, three designs gpufe had not computed before: p065, p067, p076; two listed designs, p051 and p060, were lost to the operator's handling and are not counted): not passed. Repeat 0; tolerance effect at most 4.2e-4 of the bound, measured on the halved increments only (the deck increments were not run with tighter tolerances); increment effect 22 to 58 times the bound (6.8e-4 to 1.8e-3 mm at a slip of 0.003 to 0.006 mm). The difference is made in the first increment of the step and stays constant to t 3 (cause not tested, two candidates not separated: the increment size itself, or a first deck increment that is accepted before the friction states settle: its accepted residual is about 1e-3 N against 1.5e-7 N or less on the halved list; the development comparison on p014 had not halved the first increment, so it could not see this). Rule E therefore does not hold in the release step, and the windows have no rule. V6 stays OPEN in both parts. Development block of 2026-12-24 (platform pending item 92, option A; no verdict; section "Closing"): the first increment of the release step halved three times on the three designs of V6R. The slip at t 2.01 grows with every halving; the difference between the two finest levels is still 13 to 17 times the bound; tolerances / 10 on the deck increment changes the slip by 0.03 to 0.1 % of the first difference (that leg lowered the residual at acceptance by only 2.3 to 6.5 times). Two designs read first order in the increment, one does not on its first halving. No further registration follows; that is this line's reading of the PI's answer of 2026-12-24 (option A of item 92 as shown named one more registration for a first-order outcome). **Closed 2026-12-24 in this state**: listed as an item accepted by the PI as not passed (general answer of 2026-12-24, "important: all by the recommendations, straight to the end (put into the harness)", to a report that recommended option A of platform pending item 93; read as A; the PI can revoke with "93 B" or "93 C: ..."). The acceptance is for closing only; R04 stays. | `v2/v06_floor_count_explore.json`, `v2/v20_window_dev_v6_p014_r0.json`, `v2/v20_window_dev_v6_p014full_r0_a.json`, `v2/v20_window_dev_v6_p062_r0.json`, `v2/v06_meas2_dev_cyc.json`, `v2/v06_meas2_dev_D.json`, `v2/v06c_cycle_unit.json`, `v2/v20_window_dev_v6c_p014_b.json`, `v2/v20_window_dev_v6c_p026_ext.json`, `v2/v20_window_dev_v6c_p038_ext.json`, `v2/v20_window_dev_v6c_p079_ext.json`, `v2/v20_window_dev_v6c_w3_t1a_p014.json`, `v2/v20_window_dev_v6c_w3_t1b_p014.json`, `v2/v20_window_dev_v6c_w3_t10_p014.json`, `v2/v20_window_dev_v6c_w3_t100_p014.json`, `v2/v20_window_dev_v6c_tight3_p014.json`, `v2/v06e_stall_probe_log1.json`, `v2/v06f_anchor_probe_e25_tiny.json`, `v2/v06h_anchor_equal_dev_p014.json`, `v2/v12b_dev_E10_r09.json`, `v2/v16b_dev_a.json`, `v2/v06d_release_separation_dev_E_p014.json`, `v2/v20_window_dev_v6h_fine_p014.json`, `v2/v20_window_dev_v6h_p014_a.json`, `v2/v20_window_dev_v6h_p014_b.json`, `v2/v20_window_dev_v6h_tight_fine_p014.json`, `v2/v20_window_dev_v6h_w_t1_p014.json`, `v2/v20_window_dev_v6h_w_t10_p014.json`, `v2/v20_window_dev_v6h_w_t100_p014.json`, `v2/v06_meas2_dev_E.json`, `v2/v06e_stall_probe_elog5.json`, `v2/v06e_stall_probe_elog1.json`, `v2/GPUFE_V6W_PREREGISTRATION.md`, `v2/GPUFE_V6W_CONCLUSION_AUDIT.md`, `v2/v06w_window_read_v6w_reg.json`, `v2/GPUFE_V6R_PREREGISTRATION.md`, `v2/GPUFE_V6R_CONCLUSION_AUDIT.md`, `v2/v06r_release_read_v6r_reg.json` |
| V7 | reproducible | <= 1e-6 | PASSED with the option `deterministic` on (PI decision on pending item 52, option A, 2026-12-14: off by default, on for runs that are compared; taken from the record in the platform DECISIONS of 2026-12-14 10:5x). Registered 2026-12-14. With the option `deterministic` (off by default: ordered scatter-add of the array library and the deterministic mode of the linear solver) repeated runs are bit-identical: tied p063 on the same GPU twice and on another GPU of the same model (340 increments, 940 iterations), friction p038 extension over its full length on the same GPU twice (240 increments, 2033 iterations); largest difference 0 against the threshold 1e-6; controls (2e-6 caught, 5e-7 not) as expected. With the default settings the same two inputs run twice differ by 1.2e-4 mm and 0.003 mm: not passed. Cause (development probe): the element force assembly and the linear solve differ in the last bits from call to call, and the stop rule turns that into different iteration counts. Cost of the option: tied p062 154 s against 103 s (5.5 against 8.2 times FEBio), friction p014 1012 s against 549 s, 7 to 15 GB device memory per factorisation. With the default settings the item does not pass; V22 keeps its pass at the default settings. Not covered: another GPU model, a friction deck on another GPU | `v2/GPUFE_V7_CONCLUSION_AUDIT.md`, `v2/v07_repeat_v07_T.json`, `v2/v07_repeat_v07_F.json`, `v2/v20_window_dev_v7_p062_base.json`, `v2/v20_window_dev_v7_p062_floor_det_a.json`, `v2/v20_window_dev_v7_p014_det_a.json` |
| V8 | uniform pressure passes the interface (patch test) | <= 1 % | FAILED: registered 2026-12-14 (own decks). Largest element stress deviation on meshes that do not match: node rule 10 to 16 %, integration-point options 7 to 11 % (and 5 to 7 % on matching meshes); FEBio 0.27 % and 1.2 % | `v2/GPUFE_V8V9_CONCLUSION_AUDIT.md`, `v2/v0809_reg_readout.json`; section "V8 and V9" below |
| V9 | curved contact (Hertz) | peak <= 5 %, width <= 1 element | part: registered 2026-12-14 (own decks, static steps). Shipped defaults (rounding 0.005 mm) not passed: width 1.03 and 1.21 elements too large, load 20 and 25 % above FEBio. With rounding 1e-5 mm (the value of the dynamic production steps; `contact_delta=1e-5`) the node rule and both integration-point options within 1 % of the peak and 0.5 element | `v2/GPUFE_V8V9_CONCLUSION_AUDIT.md`, `v2/v0809_reg_readout.json` |
| V10 | effect of the contact formulation difference on a verdict metric | <= 5 % on the verdict metric (PI) | OPEN. The plan takes the numbers from V2b, V8 and V9 (see those rows: V2b part not passed, V8 not passed, V9 part not passed); the effect on a verdict metric is not yet measured as its own registered check. Which law the solver keeps: platform pending item 61. When and how V10 is measured: platform pending item 86 (2026-12-23; proposed after the window repeatability question of V6 is settled, because the verdict metrics are read in the load window) **Closed 2026-12-24 in this state**: listed as an item accepted by the PI as unfinished (not run) (general answer of 2026-12-24, "important: all by the recommendations, straight to the end (put into the harness)", to a report that recommended option A of platform pending item 93; read as A; the PI can revoke with "93 B" or "93 C: ..."). The acceptance is for closing only; R04 stays. | rows V2b, V8, V9 |
| V11 | sliding: tangential / normal force = mu | <= 2 % | PASSED: registered 2026-12-14. Newton solver, node rule, shipped defaults, two-block deck of gate 1c (static steps, displacement control), mu 0.2, 0.3, 0.35, 0.5 at normal forces of about 7 N and 28 N: within 1.27 % (0.27 % at 7 N); with rounding 1e-5 mm within 1.06 %. One deck family; heavier loads not tested. FEBio 4 without the stick-memory option reads up to 15 % below mu on 6 of the 8 decks (a FEBio fact, not part of the verdict; cause inferred, not tested) | `v2/GPUFE_V11_CONCLUSION_AUDIT.md`, `v2/v11_reg_readout.json` |
| V12 | stick: no drift under a held tangential force | hold drift <= 0.01 mm, independent of the increment count | part: registered 2026-12-14 (block deck of the verifier role; static steps, force control, mu 0.3, normal force 6 N; hold and three load cycles; 10, 20, 40 increments). Shipped defaults **not passed**: a soft block (10 MPa) at 0.9 of the friction limit drifts 0.047 / 0.082 / 0.115 mm in the hold (grows with the increment count) and 0.021 to 0.024 mm over three cycles; the soft block at 0.5 and a 650 MPa block at 0.5 and 0.9 stay within 0.0018 mm. Cause: a node that slipped is re-anchored at its projection at the start of every increment and drops its tangential force. With the option `friction_anchor="return_map"` (off by default; the anchor keeps the stretch of the friction limit, Wriggers 2006) all four cases are within 0.00073 mm and within 0.00025 mm between the increment counts. Default path with the option in the code: gates 1 to 1e pass, the two deterministic V7 decks are bit-identical to the registered runs. Whether the option becomes the default: platform pending item 63. FEBio 4 without the stick-memory option drifts 0.11 to 0.46 mm on the soft block at 0.5 (a FEBio fact, not part of the verdict) **Closed 2026-12-24 in this state**: listed as an item accepted by the PI as not passed in part (general answer of 2026-12-24, "important: all by the recommendations, straight to the end (put into the harness)", to a report that recommended option A of platform pending item 93; read as A; the PI can revoke with "93 B" or "93 C: ..."). The acceptance is for closing only; R04 stays. | `v2/GPUFE_V12_CONCLUSION_AUDIT.md`, `v2/v12_reg_readout.json`, `v2/v07_repeat_dev_v12_F.json`, `v2/v07_repeat_dev_v12_T.json` |
| V13-V14 | friction benchmarks (partial slip; torsion with shear) | see plan | OPEN. Friction exists only in the node rule, so V13-V14 test the node rule (rounding widths as separate configurations); which law the solver keeps is platform pending item 61. Related gate results: gate 1c (Coulomb ratio within 0.5 %; normal force 3 % above FEBio at every load, cause open), gate 1d (stick memory). Not run: the items stop in their present state. Accepted as unfinished: the general answer of the PI of 2026-12-23 11:3x ("all as recommended, to completion") was given to a report whose decision table recommended option C of platform pending item 80 (the pending file itself still showed option A first; read as C; the PI can revoke with "80 A" or "80 B"). | `gate1c/gate1c_report.json`, `gate1d/gate1d_report.json` |
| V15 | frame invariance and energy books of the friction contact | slip <= 0.001 mm, energy <= 1 % | PASSED: registered 2026-12-14, shipped defaults. Block decks (10 and 650 MPa, 0.5 and 0.9 of the friction limit, normal force 8 N, 160 increments) and two sliding decks. A: the whole deck turned by 10 degrees gives the turned answer within 7e-12 mm. B: contact forces at a turned and shifted state are the turned forces (3e-13), same stick flags. C1: external work + contact work = strain energy within 0.76 %. C2: the dissipation books never fall below -0.44 % of the external work (allowance -1 %, set by this registration; in full stick the exact value is 0 and the registered read-out shows -0.3 to -0.45 %. A development run after the registration traced this to the starting point of the test's own books: surfaces that touch at zero gap already carry 3.2 N of contact force from the rounded penalty, and with the books started there the lowest value is -0.0001 %; `v2/v15_dev_b0_E650_r05_n160.json`). C3: sliding dissipation = mu x normal force x travel within 0.19 %. Each read-out has a control that fired. The leg with `friction_anchor="return_map"` passes too. Not tested: a rigid rotation of the pair during a run. The drift of V12 is a positive dissipation, so this item does not see it | `v2/GPUFE_V15_CONCLUSION_AUDIT.md`, `v2/v15_reg_readout.json` |
| V16 | the friction difference to FEBio is explained by the anchor rule | ratio difference <= 1 % | part: registered 2026-12-14 on the three sliding decks where FEBio keeps the fixed increments. Only the third deck carries a difference to explain (on the first two the shipped defaults already agree with FEBio to 0.32 % and 0.31 %, whatever the anchor rule). gpufe with FEBio's rule (new stick point for every node in every increment and again after the first line search; put in by the test program, no solver change) against FEBio 4 as shipped: 0.32 %, 0.31 %, **1.05 %** of mu; the third deck is above 1 %, on the sliding plateau (cause not examined). Before sliding the ratios agree within 0.001; without the second reset the third deck differs by 10.4 %, with the shipped defaults by 7.4 %. The second reset was read from FEBio's code before; this is the first measurement. Second pair (not in the plan, platform pending item 65): `friction_anchor="return_map"` against the stick-memory FEBio build: 0.39 %, 19.2 % (that FEBio run dips to 0.24 in one increment), not computable (that FEBio run does not finish) **Closed 2026-12-24 in this state**: listed as an item accepted by the PI as not passed in part (general answer of 2026-12-24, "important: all by the recommendations, straight to the end (put into the harness)", to a report that recommended option A of platform pending item 93; read as A; the PI can revoke with "93 B" or "93 C: ..."). The acceptance is for closing only; R04 stays. | `v2/GPUFE_V16_CONCLUSION_AUDIT.md`, `v2/v16_reg_readout.json` |
| V17 | uncertainty of FEBio's own friction result | see plan | not a gpufe item; see the plan and `v2/v17*.json` | |
| V18 | intact segment, six directions | see plan | OPEN. Development: the rotation drive of the windows (FEBio generic rigid joint, one prescribed Ry) can now be run; LB / AR windows (prescribe_Rx / Rz) still raise **Closed 2026-12-24 in this state**: listed as an item accepted by the PI as unfinished (not run) (general answer of 2026-12-24, "important: all by the recommendations, straight to the end (put into the harness)", to a report that recommended option A of platform pending item 93; read as A; the PI can revoke with "93 B" or "93 C: ..."). The acceptance is for closing only; R04 stays. | `v2/v20_joint_toy.json` |
| V19 | output through the verdict programs | identical | PASSED after a second registered check (status raised by the rule written in that registration; self-authorised, the PI can set it back to part). First registration 2026-12-14, total verdict NOT PASSED: A, the plan criterion (FEBio data through the gpufe plot-file writer, same output of e03 / e04 / e05 / e07) passed 3 of 3 (tied p063, friction p038 extension, p093 flexion; bit-identical files, one-float-step controls caught); B (exporter stress and strain on FEBio displacements, bound 1 % or three times the float32 storage noise) passed 3 of 3, worst 0.64 of the bound; C read-in (gpufe run directories through the verdict programs) passed 2 of 2; C 'a run with and without plot output is the same run' FAILED 2 of 2 (1.2e-4 mm tied, 0.003 mm friction). Repeats without plot differ as much, so that check cannot separate the plot output from the scatter of the solver. Second registration (V19S): fingerprint of the whole solver state (about 34 000 arrays and values, bit-exact) before and after every plot call: the same at 240 of 240 increments (friction p038 extension, full run) and 340 of 340 (tied p063); controls (plot change not undone, one value moved by one float step, one random number; 41 in all) all caught. Limits: the fingerprint does not see the inside of the GPU libraries; two runs of the same input still differ (V7); tied decks driven by a joint are not covered (gpufe has no joint and writes no drive.txt) | `v2/GPUFE_V19_CONCLUSION_AUDIT.md`, `v2/GPUFE_V19S_CONCLUSION_AUDIT.md` |
| V20 | tied cage, three designs, verdict indicators | <= 5 %, no verdict flip | part FAILED on hold-out designs (GPUFE_V20B, registered 2026-12-14). Configuration: the two options that copy FEBio (`auto_penalty_modulus="febio"`: FEBio's automatic contact penalty counts the shear terms twice, down to 0.33 times on tilted facets; `retie_at="restart"`: a FEBio restart forms the tie again), both off by default. Five hold-out designs (p039, p046, p121, p131, p137), ten FEBio restart windows, all gpufe runs finished, gates passed, 0 verdict flips (target reached 10 of 10 equal, worst motion 5 of 5 equal). 34 of 35 counted numbers are within 5 %: N_total <= 0.8 %, e05 peak <= 2.7 %, drive moment <= 1.9 %, mu_squeeze <= 3.6 % in nine windows; one number is outside: mu_squeeze of p121 extension, -6.07 % (0.01617 against 0.01722; net push 2.53 against 2.81 N at a total normal force of 214 N). Cause not found; the FEBio reference residual of that window (2.4 %) does not explain it. Development designs had shown <= 1.2 % on mu_squeeze: optimistic. First registration (GPUFE_V20): void at its gates, verdict '算不出', three errors of the checking tools, no hold-out run. The hold-out designs are used up. The plan's designs (p062 + radial + family B) were replaced by the hold-out designs: PI pending item 58; items 53, 54, 57. The item stops in this state (part FAILED); the third registration of item 59 is not made (26 FEBio reference windows are missing and the new tied designs do not finish on gpufe); the divergence guard is not tried again. Accepted as unfinished: the general answer of the PI of 2026-12-23 11:3x ("all as recommended, to completion") was given to a report whose decision table recommended option C of platform pending item 80 (the pending file itself still showed option A first; read as C; the PI can revoke with "80 A" or "80 B"). | `v2/GPUFE_V20B_PREREGISTRATION.md`, `v2/GPUFE_V20B_CONCLUSION_AUDIT.md`, `v2/v20b_readout.json`, `v2/v20b_traj_p121_extension.json`, `v2/GPUFE_V20_CONCLUSION_AUDIT.md`, `v2/v20_autopen_check_dev_p000.json` |
| V21 | friction cage | outside the band by more than 5 % = disagreement unless the cause is quantified | part V21a FAILED twice (V21A, V21D, below); cause test V21C void; increment convergence, penalty sensitivity, friction-coefficient sweep OPEN (increment convergence: development runs say it will not pass in the follower-load step) **Closed 2026-12-24 in this state**: listed as an item accepted by the PI as not passed and unfinished (general answer of 2026-12-24, "important: all by the recommendations, straight to the end (put into the harness)", to a report that recommended option A of platform pending item 93; read as A; the PI can revoke with "93 B" or "93 C: ..."). The acceptance is for closing only; R04 stays. | `v2/GPUFE_V21A_CONCLUSION_AUDIT.md`, `v2/GPUFE_V21C_CONCLUSION_AUDIT.md`, `v2/GPUFE_V21D_CONCLUSION_AUDIT.md` |
| V23 | release safety (no false pass) | >= 30 failing samples, 0 false passes | OPEN **Closed 2026-12-24 in this state**: listed as an item accepted by the PI as unfinished (not run) (general answer of 2026-12-24, "important: all by the recommendations, straight to the end (put into the harness)", to a report that recommended option A of platform pending item 93; read as A; the PI can revoke with "93 B" or "93 C: ..."). The acceptance is for closing only; R04 stays. | |

## Closing (2026-12-24)

**What was decided.** PI, 2026-12-24 00:3x: 「重要：都根據建議，做到直接結束（放入harness）」 ("important: all by the recommendations, straight to the end
(put into the harness)"). The answer was given to the report of this line of 2026-12-23 14:4x. That report asked for decisions on platform pending
items 92 and 93 and recommended option A in both. The answer is a general one. This line read it as follows (platform DECISIONS 2026-12-24 00:37; the PI
can revoke each line): item 92 option A (one development block on V6, at most 1 GPU hour, no verdict), then no further registration; item 93 option A (the items below stop in their present state, and the plan is closed).

One point of that reading goes against the letter of option A of item 92 as the PI saw it: for a first-order outcome that option said "I propose one
more registration". This line did not propose it, on two grounds: the words "straight to the end", and the sentence of option A of item 93 that V6 is
closed in the same way after the block. The block leans to first order in two of three designs (below). The PI can ask for that registration.

**What closing means, and what it does not mean.**
- It means: the work on the plan has ended. A new decision of the PI is needed before any item is started again.
- It does not mean that the solver is verified. 8 of the 23 numbered items passed in full. The solver is not verified.
- It lifts nothing. Restriction R04 stays: gpufe results are not used to rank a design or to give a verdict. Option A of item 93 says in words that
  the acceptance is for closing only, that R04 stays for good, that the label GPUFE stays suspended and that design verdicts stay on FEBio.
- Section 8 of the plan is headed "condition for lifting R04" and names acceptance by the PI as one way to meet it. That section is not used here:
  the acceptance was given under an option that excludes lifting R04 (plan, section 11).
- No default and no threshold changed. The options `friction_anchor="return_map_law"` and `diverge_guard` stay in the code, off by default.
- One earlier answer points the other way and is left as it was: platform pending item 63 (make `friction_anchor="return_map"` the default, the
  option with which V12 passes) was read as option A on 2026-12-22, so the direction is accepted; the change itself needs the separate word "63 改"
  from the PI, which was not given. The default is unchanged, and the closing does not change it.

**How each item ended.**

| Items | Ended as | Accepted by |
|---|---|---|
| V1, V3, V4, V7, V11, V15, V19, V22; sub-items V2a, V5b | passed (V1, V7, V15, V19, V2a with the caveats of the count sentence above) | - |
| V2 (part V2b), V8, V9 | not passed (V2 and V9 in part) | PI 2026-12-22, general answer, platform pending items 61 and 62, option A |
| V13, V14, V20 | unfinished (V13, V14 not run; V20 not passed in part) | PI 2026-12-23, general answer, platform pending item 80, read as option C |
| V6 | not passed (registration V6R not passed; registration V6W cannot be judged; development block below) | PI 2026-12-24, general answer, platform pending items 92 and 93, option A |
| V5, V10, V12, V16, V18, V21, V23 | unfinished or not passed (rows above) | PI 2026-12-24, general answer, platform pending item 93, option A |
| V17 | not a gpufe item | - |

Every acceptance above is a general answer of the PI ("all as recommended") that this line read as the recommended option. None is an answer to one
item by its number. Each can be revoked.

**What the open items have in common (this line's reading, inferred, not tested as one cause).** In the dynamic load windows with friction the
answer of gpufe is not stable yet. Measured parts of that statement: the fixed increment list of a window could not be held (V6W); without the
option `deterministic` two runs of the same setting differ by 7.2 times the V6 bound (V6W, listed); the release step depends on its first
increment (V6R and the block below); runs on tied load windows diverge or do not finish (V5, V20); the comparison with FEBio on friction decks failed twice (V21a).
The items that passed are in the first row of the table above; what each of them covers, and what it does not cover, is in its own row.

**V6 development block (2026-12-24 00:39 to 00:48; platform pending item 92, option A; no registration, no verdict).** Question: the registered
check V6R had found that halving the increments of the release step changes the slip by 22 to 58 times the bound, all of it in the first
increment. Is that an error of first order in the increment, or was the first deck increment accepted too early? Runs: rule E, option
`deterministic` on, the three stored t 2 states of V6R (p065, p067, p076), first increment of the release step 0.01 / 0.005 / 0.0025 / 0.00125
(the first two levels are the registered runs of V6R), read at t 2.01 and checked at t 2.02; one more leg per design with the deck increment and
tolerances / 10. Nine new runs on the three designs (to t 2.02; the option text had said t 2.05) after one stand-in run on p014; all finished, no cut.
The classes and their bands were fixed in the read-out program before the first run (`gpufe/verify/v06j_first_increment_read.py`, tested on altered
copies of older reports). The repository cannot prove that order: program and reports are in one commit (3a3a7d6), and the program was copied into
the repository after the runs; the working copy is dated 00:39:00 and the first run started at 00:39:36, in a work folder that is not kept.

| Design | slip at t 2.01 (mm) at first increment 0.01 / 0.005 / 0.0025 / 0.00125 | successive differences over the bound | ratio of differences (first, second) | tolerances / 10 on the deck increment: change over the first difference | class |
|---|---|---|---|---|---|
| p065 | 0.00268 / 0.00421 / 0.00516 / 0.00565 | 50.1 / 30.9 / 15.7 | 0.62, 0.51 | 0.00028 | increment, first order |
| p067 | 0.00156 / 0.00219 / 0.00290 / 0.00329 | 22.1 / 24.1 / 13.0 | 1.09, 0.54 | 0.00058 | neither (first ratio above 0.70) |
| p076 | 0.00292 / 0.00470 / 0.00572 / 0.00624 | 58.1 / 33.1 / 16.8 | 0.57, 0.51 | 0.00095 | increment, first order |

Overall class by the rule written before the runs: **mixed** (the three designs do not share one class).
- The slip grows with every halving and has not settled: the difference between the two finest levels is still 13 to 17 times the bound. No
  level that was run is inside the bound.
- From the second halving on, the differences halve in all three designs (0.51 to 0.54). That is consistent with a first-order error in the
  increment; it rests on one ratio per design. p067 does not show it on its first halving, so the statement does not hold for the deck increment
  of that design.
- Tolerances / 10 on the deck increment changes the slip by 0.03 to 0.1 % of the first difference. So the first deck increment was not simply
  accepted too early at that depth. Limit: that leg was accepted at 1.6e-4 to 4.9e-4 N, only 2.3 to 6.5 times below the residual at which the run with the deck tolerances was accepted; the
  runs on the finer lists reached 2.6e-9 to 1.0e-5 N in their first increment. A much tighter stop rule on the deck increment was not run.
- How fine the first increment would have to be is known only as an order of magnitude: roughly 100 to 250 sub-steps of the first deck
  increment (inferred by extrapolation, not run). With a ratio of exactly 0.5 the pair of levels 64 and 128 reads 0.98, 0.81 and 1.05 of the bound;
  with each design's own measured ratio (0.508, 0.539, 0.508) it reads 1.05, 1.10 and 1.12, so all three need the pair 128 and 256. The estimate
  sits on the threshold and rests on one ratio per design.
- Not measured: whether FEBio's own answer changes with the first increment of this step; the effect of the residual at which the stored t 2
  states were accepted (2.2e-3, 2.0e-4, 4.7e-5 N), which the ladder cannot separate from the two causes above.
- Reports: `v2/v06j_first_increment_dev.json`, `v2/v20_window_dev_v6f_*.json`. Every pair of levels was checked with
  `gpufe/verify/refine_check.py` (the first increment is refined, and every time of the coarser run is in the finer run).

**Put into the harness** (PI: "put into the harness"; read by this line as the project's own verification harness, nothing wider):
`gpufe/verify/refine_check.py` (run by hand on a pair of reports; it exits non-zero when the first increment is not refined; the development comparison of
2026-12-23 had missed exactly that), `REGRUN_MIN_FREE_MIB` in `gpufe/verify/regrun.sh` (a start is refused while the card lacks free memory, and
the run name is not used up), the closed state in `gpufe/verify/status.py --check`, and new rules in `harness/WORKFLOW.md` of the public
repository (tolerance leg on every compared list; ordering check before a variant is called a limit; a second reader before a public push;
how a plan is closed).

**Independent audit of the closing records (2026-12-24, before the public push).** File: `human_study/qa/audits/QA_AUDIT_2026-12-24_gpufe_closing.md`
of the platform repository. It checked these records against the PI's answers and against the result files. It did not check whether the solver is
right. It recomputed the block's numbers from the 15 reports and found them equal. It found no sentence that lifts or weakens R04, no changed
default, threshold or status word. Its findings were all sentences, and they are corrected in this version: the legend "OPEN = not started" was
wrong for V6 (and "no registration" for V5); "the PI closed" and "no further registration (PI)" presented this line's reading as the PI's words; the
acceptance text of V12 said that item 63 was not answered; "changes nothing" for the tolerance leg; the extrapolation at exactly 0.5; "written
before the runs" stated without proof; a pointer to an audit that the section did not name. It also showed that `status.py --check` accepted an
empty `closed` block and a one-character acceptance; the check is tighter now and still cannot tell whether an acceptance text is true. Not
verifiable, stated by the audit: the reports that the PI answered were not stored as files, so "what the PI was shown" is read from the pending
file and the decision log; for item 80 the pending file marked option A as recommended and this line read option C from its own report table.
A second reader outside this line read excerpts of the records before these corrections and asked for corrections of the same kind.
"Corrected" is this line's own statement: the corrected text was not read again by the auditor or by an outside reader before the public push
f9c8f6b. An outside reading of the corrected text after that push found three more points, corrected in the next public commit: a pointer of the
plan to this section, which the public record does not have; the plan's note on which rows of its status column are old (now compared row by
row with the earliest committed version of the plan); the wording "below the deck tolerances" for the tolerance leg.

**Later work (not started; only a new decision of the PI starts it).** Items V5, V6, V10, V12, V13, V14, V16, V18, V20, V21, V23 were not finished and stay as possible later work that only a new decision of the PI starts. The nearest step would be a registered check of a sub-stepped first increment of the release step, with FEBio's own dependence on that increment measured beside it.

## After the closing: reopened work (2026-12-24 to 2026-12-28; development and registered checks; the two screen checks and the look at the slide ended NOT PASSED; the PI closed the screen line on 2026-12-28)

This section adds to the record. It changes nothing above it: the status file, the count sentence, the closing sentence and the state of every
item are as they were on 2026-12-24. The solver is not verified. Restriction R04 stays.

**What was decided.** The section "Closing" says that a new decision of the PI is needed before any item is started again. PI, 2026-12-24 about 01:50
and 01:58, typed in this line's session: 「把gpufe優化到有利用價值，盡量優化」 ("optimise gpufe until it has use value, as far as possible") and
「V10、V18、V23；V5、V12、V16、V21 的後續；初始猜測模型的訓練；改預設或門檻；Hugging Face 推送；新 repo ／ 這些都嘗試過了嗎？如果沒有，完成到結束」
("V10, V18, V23; the follow-up of V5, V12, V16, V21; training of the start-guess model; changes of defaults or thresholds; a Hugging Face push; a new
repository / were these all tried? If not, carry them to the end"). PI, 2026-12-25 about 15:48: 「繼續」 ("go on"). This line read these messages as
that new decision (platform DECISIONS 2026-12-24 02:25 and 2026-12-25 16:23; the PI can revoke each line of the reading). Not read into them: lifting
R04, a change of the capability label. A threshold of a registered verdict is not moved; a default changes only where a registered check supports it.

**Purpose of the new work (reading of this line).** One use: gpufe as a first screen of the production friction verdict. gpufe may settle a design as
"pass" only when both windows gave an answer and the read-out is clear of the limits by a guard (post below 0.40 mm against the limit 0.45 mm; u_h
below 0.90 mm against 1.0 mm). Every other design goes to FEBio as today; gpufe never gives "fail" or "grey". Whether this holds is the question of a
registered check (below). Until its result exists and the PI decides, nothing changes in how gpufe may be used.

**A defect found in the solver (2026-12-24).** In the release step the production friction decks put two loads on the z translation of C3: the ramp
of the stored reaction to zero over the step, and the follower preload on its own load curve. `gpufe/solver.py` kept one entry per rigid degree of
freedom, so the later load replaced the earlier one, and the axial reaction (+87 N in p036) was dropped in the first increment instead of over the
step. FEBio adds the two loads (checked against its rigid-body output at six times for p036). The x force and the moments were ramped correctly. The
defect was found by splitting the friction read-out by deck part (`gpufe/verify/fit_path.py`) and then read in the code. Every earlier gpufe run that
went through the release step of a production friction deck had it. The verdicts recorded in this file are verdicts on the code as it was, and they
stay as recorded. That this defect explains the finding of V6 that the increment effect is made in the first increment of the release step is
inferred, not tested: no V6-type read has been made with the correction. Its part in the differences recorded for V21 has not been examined.

**Correction as an option, default unchanged.** `rigid_force_sum` (default off = the behaviour so far; on = loads on one degree of freedom of a
rigid body are added). Development check on p036 with the option on: the z translation of C3 follows FEBio's within 0.001 mm through the release
step; the movement of the cage in the first increment is 0.0005 to 0.0012 mm (FEBio 0.0003 to 0.0021 mm; with the option off 0.0017 to 0.0170 mm).

**Tuning table with the option on (development, no verdict; `v2/fit_table_dev_fit3_.json`).** The read-out and the class rule of the production
friction verdict were applied to both codes (`gpufe/verify/fit_read.py`; on FEBio's output it gives the stored verdict values). 17 windows of 13
designs that gpufe had run before, each window counted once: 17 of 17 in the same class as FEBio. Extension, 13 windows, post at the range-of-motion
point, gpufe minus FEBio: median of the absolute difference 0.008 mm, 90th percentile 0.032 mm, largest 0.046 mm; p036 went from +0.036 mm (shipped
defaults) to -0.004 mm. Flexion, 4 windows, u_h: mean -0.014 mm, largest absolute difference 0.043 mm. These designs were used to find the defect
and to choose the option, so these numbers are not a test.

**Not repaired.** Two designs with a sudden large slip at the evaluation point (p051, p075; both "fail" in both codes) are read 0.046 and 0.035 mm
too low in extension. Four option changes were tried on p051 and did not remove this (`time_points` on a 0.005 grid, `auto_penalty_modulus="febio"`,
`friction_anchor="return_map"`, the stop rule E of V6). No further option was tried on these two designs: the guard of the screen is there for a
miss of this size, and the registered check tests whether it is enough.

**Registered checks (both committed before any registered run; running; no result yet).**
- `v2/GPUFE_SCREEN_PREREGISTRATION.md` (2026-12-25): a gate on runs of tuning designs, then both windows of 33 designs that gpufe has never run
  (`v2/fit_split.json`; 15 more designs stay sealed for a later check). Not passed when gpufe settles any design that FEBio does not class as
  "pass"; passed only when in addition the FEBio wall time of the settled designs is above 2 times the gpufe wall time of all runs. Limits written in
  the registration: 8 of the 33 designs are not "pass" in FEBio, so a result without an unsafe settle bounds the rate of unsafe settles only below
  31 % (95 %); the result is for this design library and this verdict, not for new geometries.
- `v2/GPUFE_V18M_PREREGISTRATION.md` (2026-12-25): the intact segment in six directions under moment control against the stored FEBio curves (end
  rotation within 5 %, the criterion of the earlier gate 2). It is not the rotation-controlled V18 of the plan, which needs new FEBio references.

**Results of the two registered checks (2026-12-25 21:50; the header above, "running; no result yet", was true when it was written at 16:5x).**
- Screen check: VOID by its own gate. The 9 runs of tuning designs all gave an answer; one of the three gate conditions did not hold: the flexion
  u_h of p086 is read 0.057 mm low by gpufe against the bound 0.05 mm (half the guard). By the registration no test design was run, so there is no
  number on test designs, and this is not a result of the screen itself: a precondition on tuning-side runs did not hold. The forecast of this line
  ("the gate holds, about 80 %") was wrong. Over the 26 tuning windows gpufe reads a large slip low by about 5 % of its size (description after the
  fact, cause not found). Audit: `v2/GPUFE_SCREEN_CONCLUSION_AUDIT.md` (void). A second registration with guards set by a written rule from these
  windows is the next step; it does not exist yet.
- Six directions of the intact segment under moment control: all six runs ended; the end rotations at 1.5 N m are within 5 % of FEBio's in all six
  (flexion 0.00003 %, extension 1.45 %, lateral bending 0.53 % and 0.37 %, axial rotation 0.008 % and 0.19 %). The second registered criterion (largest
  deviation along the curve below 0.05 of the end value) reads 0.051 and 0.050 in axial rotation, so the registered program gives "not passed". This
  line reads the whole check as "cannot be judged": the registered read-out puts a chord through gpufe's 0.1 increments and reads it at FEBio's first
  output time, and for a code equal to FEBio this alone gives between 0 and 0.057 in axial rotation (found from FEBio's stored curves; amendment 1 of
  the registration, written after three of the six runs and before any registered report was opened; its table was corrected afterwards). Both words
  are in the audit, `v2/GPUFE_V18M_CONCLUSION_AUDIT.md`. This is not item V18 of the plan, and the state of V18 is not changed.

**Second screen check (`v2/GPUFE_SCREEN2_PREREGISTRATION.md`, registered 2026-12-25 with amendment 1; read 2026-12-26 13:13): NOT PASSED.**
- Guards set by a written rule from the 26 tuning windows (0.12 mm on the flexion u_h, 0.06 mm on the extension posterior displacement); 64
  runs on the 33 test designs (both windows of 31 designs, one window each of p027 and p074), all with an answer. Of the 31 counted designs gpufe settled 19; 18 are "pass" in FEBio and one is "fail"
  (p003). By the registered order one unsafe settle gives "not passed".
- p003, extension, at the same prescribed rotation: FEBio 0.813 mm, gpufe 0.368 mm (settle bound 0.39 mm). The same window exceeds the guard
  (under-read 0.444 mm against a room of 0.423 mm). The other 62 tested windows stay inside the guards (largest under-read 0.029 mm in extension,
  0.085 mm in flexion).
- Read from the reports, not tested: the posterior displacement passes zero at the same rotation in both solvers; after that it grows about
  twice as fast in FEBio (an average over the slide; the gap opens between 0.088 and 0.112 rad). This is one window, not a class: up to the evaluation point three other
  extension windows slide back by more than half a millimetre inside the window and gpufe follows them within 0.05 mm (p114, p113, and p051 of
  the tuning group). After the evaluation point, where the slide speeds up, gpufe reads less (corrected 2026-12-26 17:53 after the layer-B audit
  2026-12-26e; the rule does not read that part): at the end of the window the 11 windows with a FEBio value of 0.855 mm or more (a line drawn
  after the data were seen) read 0.095 to 0.211 mm less in gpufe, 7 % to 20 % of FEBio's value; the other 33 windows lie between -0.045 and
  +0.044 mm; p003 has no FEBio state there. Whether that and the under-read of p003 have one cause was not tested; neither "the other slides
  are followed, so not every slide-out reads low" nor "a fast slide always reads half" can be said. Up to the evaluation point p003 is the
  fastest slide of the set (largest increase of FEBio's posterior displacement over a span of 0.004 rad: 0.135 to 0.151 mm, by where the spans
  start; next p093 of the tuning group with 0.063 to 0.065 mm); after the evaluation point p093 and p114 reach about 0.12 mm. p003 is the only
  test window whose FEBio reference run ended in an error. The cause is not known. The earlier sentence "gpufe reads a large slip low by about
  5 %" is a figure at the evaluation point of the tuning windows (largest there: p051, about 8 %); in this window the under-read is 55 % of
  FEBio's value.
- Listed, not used to discount: the FEBio reference run of this window ended without convergence 0.0003 after its evaluation point; its value had
  been above the fail limit through 150 valid output rows, and the registration named it before any run.
- Consequence: the screen rule is not used to spare any design a FEBio run. No guard or limit was moved after the read. The ratio of FEBio wall
  time of the settled designs to gpufe wall time of all runs is 3.97 (different resources, cards shared); with this verdict it is not a result.
  Three of the seven forecasts of this line were wrong (no unsafe settle; no guard exceeded; "passed" at about 0.7). The 15 sealed designs are
  still untouched. Audit: `v2/GPUFE_SCREEN2_CONCLUSION_AUDIT.md`.

**Look at the running slide (`v2/GPUFE_SLIDE_PREREGISTRATION.md`, registered and read 2026-12-26): NOT PASSED; no visible effect.**
- Question: in the extension window of p003, does a smaller increment in the slide or another friction anchor remove the under-read? Eight runs
  from the stored state of the registered full run at t 3.5 (the resumed base equals the full run within 0.0002 mm), each one job of the shared
  scheduler. One point where the driver did not do what the registration says, without effect here: its gate does not refuse a start when a
  run name is already used, it skips that name (all eight names were new). The design was chosen after its answer was known: this is a look for a cause, not a test.
- Posterior displacement at the range-of-motion point: base 0.368 mm; must points every 0.001, 0.0005, 0.00025 from t 3.60: 0.358, 0.365,
  0.379 mm; anchor `return_map_law`: 0.368 mm; both: 0.360 mm; FEBio 0.813 mm. No setting moves the read-out by more than 0.011 mm (below the
  expanded uncertainty 0.031 mm of the platform); the under-read stays 0.433 to 0.454 mm. The control design p038 moved 0.0004 mm.
- By the rule frozen in the registration the screen line ends here: no further setting is tried on this question, no new screen rule, the 15
  sealed designs untouched. The cause of the under-read is not known. Not said: that the cause is not the time discretisation or the anchor
  (three increment sizes and one anchor, from t 3.5 on only), or that FEBio's slide speed is right (no FEBio run was made). Two of the seven
  forecasts of this line were wrong (a rising series with smaller increments; an under-read between 0.15 and 0.40 mm at the finest increment).
  Audit: `v2/GPUFE_SLIDE_CONCLUSION_AUDIT.md`.
- PI, 2026-12-28 (platform pending item 103, signed; platform DECISIONS of that day): the screen line is closed along option B of that item.
  gpufe stays a development tool; it spares no design a FEBio run; no further GPU time goes into the screen; no new screen rule; the 15 sealed
  designs stay unopened; the S6 first-iterate test is dropped; the results of 2026-12-26 are not exported. Restriction R04 and the capability
  label are unchanged. On the PI's word the plot files of the two checks were deleted on 2026-12-28 (68 files, 64.2 GiB), except those of every
  run of p003 and of the extension runs of p061, p100, p142 and p114. The reports under `v2/` are unchanged; a quantity that is not in a report
  can be read again for a deleted run only after a rerun. A reopening of the screen needs a new decision of the PI.

**What this section does not say.** It does not say that any item of the plan has passed or changed its state. Development numbers are not used to
rank a design or to give a verdict.

## First-iterate headroom (registered 2026-12-23; not one of the 23 items)

Question (the PI's idea of a learned first guess, platform pending item 81): with stop rule E, how many Newton iterations
does an increment save when its first iterate is the accepted answer itself? No predictor was tested and no model was
trained. Verdict of the registration GPUFE_HEADROOM by its written rule (a saving of at least 2 in both of two
repeats): **not passed**. The registration took this first iterate as the upper limit; the result shows that it is
not, so the true limit was not measured (audit revised the same day, verdict unchanged).

- First dynamic step of p014 (t 3 to 3.5, deck increments, max_newton 240, two runs with equal settings, deterministic
  option off): saving 1.236 and 1.592 with the accepted state as first iterate. In 5 of 10 increments of each run that
  solve is not accepted inside the baseline's number of iterations (such an increment is counted with the baseline's
  iterations). The two baselines took 241 and 207 iterations; accepted residuals up to 0.60 and 0.88 N.
- A first iterate at 90 % of the accepted increment does better than the accepted state itself: 1.331 against 1.236 in
  the dynamic step, 1.769 against 1.211 in the release step of p065 (t 2 to 2.1). Linear extrapolation of the two
  earlier states: 1.078 and 1.28.
- One cause, read from the code and not measured: the ratio tests of the stop rule divide by quantities of the same
  solve (the update summed since its first iterate; the energy of its first update). A start at the answer makes these
  references small, so the tests are harder to meet, and rule E has no absolute floor. A second candidate, not
  separated from the first: the accepted state is not a fixed point of the iteration (accepted at a residual of 0.1 to
  0.9 N; contact and stick states still change from it).
- Not to be said: that a learned first guess is of no use, or that a perfect start saves less than a factor of two as a
  limit of the method (one design, one step, one stop rule whose references move with the start).

Files: `v2/GPUFE_HEADROOM_PREREGISTRATION.md`, `v2/GPUFE_HEADROOM_CONCLUSION_AUDIT.md`,
`v2/v06i_headroom_read_headroom_reg.json`, `v2/stall_probe_headroom_reg_wa.json`, `v2/stall_probe_headroom_reg_wb.json`,
`v2/stall_probe_headroom_reg_rel.json`.

## V2b: contact resultant on the same state (registered twice, 2026-12-14)

Question: on a state that FEBio solved, does the contact law of gpufe give the force and the moment that FEBio gives? No gpufe
solve is involved: the FEBio displacements are put into gpufe and the contact force is evaluated once. Program
`gpufe/verify/v02b_contact_resultant.py`, judge `gpufe/verify/v02b_read.py` (threshold 0.05 on e_F and e_M, states with a force
of at least 5 N, at least 6 states per window; all frozen in the registrations). Reference per cage face: FEBio's own
'contact force' (net vector) and the moment of its facet tractions. Interfaces: the two frictionless sliding interfaces of the
cage (`cage_C3`, `cage_C4`). The tied interfaces and the facet joints are **not tested**: the FEBio plot file holds no force
for them.

Configuration of all three laws: `auto_penalty_modulus="febio"` and rounding width 1e-5 mm (what a window run uses). Both are
not the shipped defaults. So the row "node rule" is the default point rule with FEBio's penalty rule, not the whole shipped
default; the shipped penalty rule (`exact`) was not measured on these states.

- First registration (GPUFE_V2B, 8 designs taken by file existence): **not computable**. Only 16 of 48 units could be judged
  (rule: at least 39), because most FEBio windows of the set stopped early or carry a sliding force below 5 N.
- Second registration (GPUFE_V2B2): designs p087, p091, p108, p136 chosen from FEBio-only facts
  (`gpufe/verify/v02b_febio_facts.py`, list `v2/v02b_facts_reserve.json`), the 12 judgeable units fixed before the run.
  All 12 listed units were judged (131 states); control detected (node rule e_F 0.66 on the
  development window p131 extension).

| Law | Verdict | States above 0.05 | Units above | max e_F | max e_M |
|---|---|---|---|---|---|
| node rule (`contact_points="nodes"`, default point rule) | **not passed** | 122 of 131 | 11 of 12 | 0.871 (p091 extension cage_bot) | 0.353 |
| integration points, master normal (option) | within the threshold | 0 of 131 | 0 of 12 | 0.0185 | 0.0097 |
| integration points, slave normal (option) | within the threshold | 0 of 131 | 0 of 12 | 0.0106 | 0.0067 |

Per unit (max over its judged states, e_F / e_M):

| Unit | States | FEBio force, N | node rule | integration points, master normal | integration points, slave normal |
|---|---|---|---|---|---|
| p087 extension cage_bot | 7 | 41.6-67.4 | 0.047 / 0.009 | 0.0176 / 0.0029 | 0.0002 / 0.0002 |
| p087 extension cage_top | 7 | 43.3-71.3 | 0.063 / 0.018 | 0.0096 / 0.0013 | 0.0001 / 0.0002 |
| p091 extension cage_bot | 7 | 5.6-6.4 | 0.871 / 0.152 | 0.0128 / 0.0048 | 0.0059 / 0.0037 |
| p091 extension cage_top | 8 | 56.1-87.5 | 0.072 / 0.018 | 0.0087 / 0.0017 | 0.0001 / 0.0003 |
| p091 flexion cage_bot | 7 | 6.9-7.7 | 0.831 / 0.261 | 0.0089 / 0.0018 | 0.0005 / 0.0004 |
| p091 flexion cage_top | 8 | 56.1-92.7 | 0.066 / 0.009 | 0.0085 / 0.0014 | 0.0001 / 0.0003 |
| p108 extension cage_bot | 16 | 8.8-12.5 | 0.606 / 0.100 | 0.0185 / 0.0097 | 0.0106 / 0.0067 |
| p108 extension cage_top | 17 | 10.7-24.4 | 0.517 / 0.353 | 0.0042 / 0.0019 | 0.0004 / 0.0010 |
| p108 flexion cage_bot | 16 | 8.2-9.8 | 0.801 / 0.211 | 0.0129 / 0.0049 | 0.0063 / 0.0049 |
| p108 flexion cage_top | 17 | 10.7-27.9 | 0.517 / 0.353 | 0.0042 / 0.0027 | 0.0004 / 0.0023 |
| p136 extension cage_bot | 10 | 11.1-13.7 | 0.329 / 0.149 | 0.0154 / 0.0070 | 0.0090 / 0.0059 |
| p136 extension cage_top | 11 | 11.0-24.1 | 0.346 / 0.253 | 0.0073 / 0.0023 | 0.0004 / 0.0009 |

What this does and does not say:

- The node rule differs from FEBio most where the sliding force is small (5-28 N: e_F up to 0.87) and least where it is
  large (40-93 N: e_F 0.02-0.07). It is another discretisation of the same contact, not a coding error: gates 1b-1e pass.
- The same-state difference does not carry over to the verdict numbers one to one. In the development windows of V20 (own
  equilibrium, no verdict) the node rule is within 6.1 % of FEBio's mu_squeeze, the integration-point laws within 8.1 % and
  8.0 % (`v2/v20_dev_table_all.json`, `v2/v20_dev_table_m.json`). Why a large force difference gives a small read-out
  difference is not explained.
- The integration-point laws have no friction (the production decks use friction 0.3) and lost designs to non-convergence in
  the V20 development windows (p121 with master normal and rounding 1e-5 mm, p039 with slave normal).
- The solver default is unchanged. Every passed item (V3, V4, V7, V19, V22) ran with the node rule. Which law the remaining
  items use is the PI's decision (plan item V10; platform pending item 61).

## V8 and V9: contact patch test and Hertz line contact (registered, 2026-12-14)

Verdict of the registration (GPUFE_V8V9, judged on the shipped defaults): **not passed**. Program `gpufe/verify/v0809_contact_bench.py`:
own decks in the project's FEBio format, FEBio 4 and gpufe on the same input, static steps, frictionless, one pass, penalty factor
10 with automatic penalty (the setting of the cage faces in the production decks). Deviation from the plan: the public models named
there (Zimmerman & Ateshian 2018) were not used; the paper could not be fetched and the decks of the public FEBio test suite are in
format 4.0, which the reader does not accept. The decks of the registered run were chosen from FEBio-only facts
(`v2/v0809_facts_*.json`); gpufe had run other sizes of the same kind in development (`v2/v0809_dev_*.json`).

V8, patch test: two stacked blocks, all nodes held sideways, top face pushed down; the exact solution is a uniform stress. Number:
largest deviation of an element stress from the mean (threshold 1 %), on the deck with meshes that do not match ("test") and on the
same deck with matching meshes ("matching"; a configuration passes only if both are within 1 %).

| Solver and configuration | quad master 3 x 3 / 5 x 5: test, matching | quad master 5 x 5 / 8 x 8: test, matching | V8 |
|---|---|---|---|
| FEBio 4 | 0.27 %, 2.2e-14 % | 1.24 %, 8.8e-11 % | fail |
| gpufe, shipped defaults (node rule, rounding 0.005 mm, floor 0.05 N) | 15.95 %, 0.0013 % | 9.99 %, 0.024 % | fail |
| gpufe, node rule, rounding 0.005 mm | 15.95 %, 9.5e-07 % | 10.02 %, 5.7e-08 % | fail |
| gpufe, node rule, rounding 1e-5 mm | 16.41 %, 1.7e-08 % | 11.03 %, 6.1e-11 % | fail |
| gpufe, integration points, master normal, rounding 1e-5 mm | 10.98 %, 6.8 % | 7.33 %, 5.4 % | fail |
| gpufe, integration points, slave normal, rounding 1e-5 mm | 10.98 %, 6.8 % | 7.33 %, 5.4 % | fail |

- The node rule is exact on matching meshes and 10 to 16 % off when the meshes do not match.
- The integration-point options are 5 to 7 % off even on matching meshes with a quadrilateral master. Likely cause (inferred, not
  tested directly): gpufe splits each quadrilateral master facet into two triangles, FEBio uses the four-node facet.
- The force resultant is not affected: the top reaction of every configuration at rounding 1e-5 mm is within 0.6 % of FEBio.

**Withdrawn (2026-12-14, after the registered run): the third deck of the registration, `reg_patch_t1` (triangle master), is void.**
Its lower block was split into five tetrahedra per cell with one orientation (`gate1_patch.tets_from_hexes`). Neighbouring cells
then do not share their face diagonals: the mesh is not conforming (216 boundary triangles instead of 84), and the block alone,
without any contact, gives a stress deviation of 32 % in FEBio (`v2/v0809_meshcheck_nl3.json`, `v2/v0809_meshcheck_nl5.json`). The numbers
of that deck (FEBio 37 to 41 %) came from the mesh, not from the contact, and the sentence "FEBio itself is 37 to 41 % off with a
triangle master" is withdrawn. The deck was registered as "described only", so the verdict does not change. The same splitter is
used by the tetrahedral cases of gates 1, 1b and 1e; those compare gpufe with FEBio on the same input, so their comparison stands,
but their meshes are not conforming either (open point).

Development after the registration (no verdict): the same patch test with a conforming triangle master (six tetrahedra per cell,
`master=kuhn`; block alone: deviation 0e+00 and 2e-16). A quadrilateral face on triangles is never a matching mesh, so both columns
are tests; the second value is the upper block with the node positions of the lower block.

| Solver and configuration | triangle master 3 x 3 / 5 x 5: 5 x 5 on it, 3 x 3 on it | triangle master 5 x 5 / 8 x 8: 8 x 8 on it, 5 x 5 on it |
|---|---|---|
| FEBio 4 | 1.40 %, 4.91 % | 1.71 %, 3.12 % |
| gpufe, shipped defaults (node rule, rounding 0.005 mm, floor 0.05 N) | 15.63 %, 19.13 % | 10.79 %, 11.72 % |
| gpufe, node rule, rounding 0.005 mm | 15.64 %, 19.15 % | 10.76 %, 11.69 % |
| gpufe, node rule, rounding 1e-5 mm | 15.31 %, 18.89 % | 10.10 %, 11.20 % |
| gpufe, integration points, master normal, rounding 1e-5 mm | 1.40 %, 4.91 % | 1.74 %, 3.12 % |
| gpufe, integration points, slave normal, rounding 1e-5 mm | 1.40 %, 4.91 % | 1.74 %, 3.12 % |

- With a triangle master (the bone side of the production decks) the integration-point options give FEBio's numbers (equal to
  two to five digits); FEBio itself is 1.4 to 4.9 % off the uniform stress, the node rule 10 to 19 %.

V9, Hertz: a rigid cylinder on an elastic block in plane strain. Each solver against the Hertz solution at its own load: peak
pressure within 5 % and contact half width within one element h.

| Solver and configuration | R 30 mm: load N/mm, peak, width | R 80 mm: load N/mm, peak, width | V9 |
|---|---|---|---|
| FEBio 4 | 2.155, +2.6 %, +0.34 h | 2.043, +3.2 %, -0.01 h | pass |
| gpufe, shipped defaults (node rule, rounding 0.005 mm, floor 0.05 N) | 2.579, -3.0 %, +1.03 h | 2.547, -3.1 %, +1.21 h | fail |
| gpufe, node rule, rounding 0.005 mm | 2.581, -3.0 %, +1.03 h | 2.552, -3.2 %, +1.20 h | fail |
| gpufe, node rule, rounding 1e-5 mm | 2.153, +0.2 %, -0.15 h | 2.042, -0.9 %, +0.49 h | pass |
| gpufe, integration points, master normal, rounding 1e-5 mm | 2.155, -0.1 %, +0.34 h | 2.043, -0.6 %, +0.49 h | pass |
| gpufe, integration points, slave normal, rounding 1e-5 mm | 2.156, -0.1 %, +0.34 h | 2.043, -0.8 %, +0.49 h | pass |

- With the rounding width of the static steps (0.005 mm, the shipped default; the penetration here is 4e-5 mm) the contact carries 20
  and 25 % more load than FEBio at the same indentation and is more than one element too wide. With the width of the dynamic
  production steps (1e-5 mm) the node rule and both integration-point options are within 1 % of the Hertz peak.
- Not tested here: dynamic steps, friction, large strain.

## V20: tied cage against the FEBio restart windows (registered twice, 2026-12-14)

Verdict of the second registration (GPUFE_V20B): **not passed**. The first registration (GPUFE_V20) was void at its gates
(three errors of the checking tools; no hold-out design was run). Configuration of the gpufe runs: `auto_penalty_modulus="febio"`,
`retie_at="restart"`, `deterministic=true`; everything else default. Reference: FEBio restart windows of the platform set
`tied_cov_split`. Numbers are gpufe / FEBio - 1 on the output of the same verdict programs (`v2/v20b_readout.json`).

| window | target reached (both) | mu_squeeze | N_total | e05 peak | drive moment at the end |
|---|---|---|---|---|---|
| p039 flexion | yes | -1.55 % | +0.35 % | -1.85 % | |
| p039 extension | no | -1.83 % | +0.12 % | +2.59 % | +1.06 % |
| p046 flexion | no | +3.55 % | +0.77 % | -0.17 % | +0.46 % |
| p046 extension | no | +0.29 % | +0.30 % | +0.81 % | +1.90 % |
| p121 flexion | yes | +0.23 % | +0.37 % | -2.40 % | |
| p121 extension | no (read at t 3.95 in both codes) | **-6.07 %** | +0.21 % | +2.71 % | +1.19 % |
| p131 flexion | yes | +2.87 % | +0.08 % | 0.0013 absolute (floor) | |
| p131 extension | yes | +0.86 % | -0.70 % | -1.09 % | |
| p137 flexion | yes | +3.34 % | +0.39 % | -0.28 % | |
| p137 extension | no | -2.16 % | -0.14 % | +1.11 % | +1.02 % |

- 34 of 35 counted numbers are within 5 %, 0 verdict flips; one number outside means "not passed" by the registration.
  No threshold was moved. The five designs are used up as hold-out designs.
- The development designs had shown at most 1.2 % on mu_squeeze; the hold-out designs show up to 6.1 % with a spread of
  about 3 %. mu_squeeze is net push / total normal force and the net push is about 1 % of the normal force, so a force
  difference of 0.13 % of the normal force (0.28 N of 214 N on p121 extension) is 6 % of the read-out.

Development after the read-out (no verdict; p121 is a development design from here on):
- The failed number does not move with the window time step (halved: -6.07 %) or with the residual floor (ten times
  lower: -6.05 %) of gpufe (`v2/v19_gpufe_dev_v20c_p121_ext_dt2.json`, `v2/v19_gpufe_dev_v20c_p121_ext_r005.json`). Other
  numerical settings were not varied.
- The difference in net push is there from the middle of the window on and grows smoothly with the load (0.19 N at
  t 3.75, 0.28 N at t 3.95; `v2/v20b_traj_p121_extension.json`). gpufe gives 0.5 to 1.9 % more drive moment at the same
  rotation in all five windows that do not reach the target.
- Checked and not supported: a force residual of the FEBio reference as the cause. The FEBio states carry a force residual
  on the driven rigid body of 0.4 to 7.5 N (largest value in the window; gpufe 0.1 to 0.5 N), but the difference in net
  push in newtons does not follow it (correlation -0.12 over ten windows), and on p121 extension the difference is smooth
  through the two states the verdict filter drops.
- Cause on the gpufe side, measured on FEBio's own states (`gpufe/verify/v20b_laws_on_febio.py`, reports
  `v2/v20b_laws_on_febio_*_d1e-5.json`; rounding width of the penalty law 1e-5 mm as in the dynamic steps): the gpufe
  contact laws ('febio' penalty form, tie formed as FEBio does) are evaluated on the displacement field of FEBio and
  compared with the sliding contact force FEBio itself reports (top / bottom face, N).

  | design (face) | t | FEBio | gpufe law at the slave nodes | cage out of balance | gpufe law at the facet integration points | cage out of balance |
  |---|---|---|---|---|---|---|
  | p012 (soft) | 3.5 | 55.8 / 54.3 | 52.1 / 52.8 | 2.6 N | 55.7 / 54.1 | 0.5 N |
  | p131 (uniform stiff) | 3.5 | 19.6 / 18.6 | 16.3 / 6.4 | 9.4 N | 19.5 / 18.5 | 0.1 N |
  | p131 | 3.95 | 70.0 / 54.1 | 81.9 / 48.2 | 20.9 N | 69.8 / 53.9 | 0.6 N |
  | p121 (mixed) | 3.5 | 6.3 / 5.9 | 3.5 / 0.9 | 5.1 N | 6.2 / 5.9 | 0.1 N |
  | p121 | 3.95 | 18.5 / 12.6 | 26.8 / 11.0 | 16.0 N | 18.2 / 12.5 | 0.5 N |

  With the gap taken and summed at the slave nodes (tributary areas, penalty averaged to the nodes: the gpufe rule of all
  runs so far) the force on FEBio's state is 0.15 to 1.45 times FEBio's on stiff and mixed faces and 3 to 7 % low on the
  soft face, and the cage is out of balance by 3 to 21 N. With the new option `contact_points="gauss"` (gap and force at
  the integration points of the slave facets, penalty of the facet, current area: what FEBio does) the same law gives
  FEBio's force within 0.3 N and a cage in balance within 0.6 N on all three designs. The development designs of V20
  were soft-faced, which is why they agreed. (A first version of this table, made with the static-step rounding width
  0.005 mm by mistake, showed ratios of 1.7 to 6; those numbers were wrong and are withdrawn.)
- Second difference seen on the way: gpufe rounds the penalty law over 0.005 mm in static steps (1e-5 mm in dynamic
  steps). On stiff faces the penetration is below 0.001 mm, so in the static steps (insertion, release: where the tie is
  formed) the rounding changes the law. Tested with `contact_delta` (below): the read-out of p131 extension moves by
  about 1 % with the width; with 1e-5 mm in the static steps some designs do not converge at the end of the insertion.
- Development windows with the new option (no verdict; all seven designs are development designs now). mu_squeeze, gpufe /
  FEBio - 1, node rule (the registered runs and the earlier development runs) against `contact_points="gauss"` with the
  rounding width 1e-5 mm in every step (`v2/v19_gpufe_dev_v20i_*.json`, `v2/v19_gpufe_dev_v20h_p131_ext_gauss_d1e-5.json`;
  p121 with the default rounding, `v2/v19_gpufe_dev_v20g_p121_*.json`):

  | window | node rule | integration points | | window | node rule | integration points |
  |---|---|---|---|---|---|---|
  | p039 flexion | -1.55 % | -0.61 % | | p039 extension | -1.83 % | +0.38 % |
  | p046 flexion | +3.55 % | -0.30 % | | p046 extension | +0.29 % | +0.16 % |
  | p121 flexion | +0.23 % | +0.74 % (default rounding) | | p121 extension | -6.07 % | -0.24 % (default rounding) |
  | p131 flexion | +2.87 % | +2.04 % | | p131 extension | +0.86 % | +4.04 % |
  | p137 flexion | +3.34 % | **-8.07 %** | | p137 extension | -2.16 % | +0.46 % |
  | p012 flexion | +1.23 % | -0.39 % | | p012 extension | +0.03 % | +0.26 % |
  | p000 flexion | +0.61 % | -1.35 % | | p000 extension | -0.23 % | +0.07 % |

  Summary by configuration, every number read from the report files by `gpufe/verify/v20_dev_table.py`
  (`v2/v20_dev_table_all.json`; no configuration has run on all 14 windows with the new option, and the table above
  mixes two rounding widths):

  | configuration | windows | mu_squeeze: largest, mean | within 1 % | N_total largest | largest difference in mu_squeeze, in net push |
  |---|---|---|---|---|---|
  | node rule, default rounding | 14 | 6.07 %, 1.77 % | 6 | 0.77 % | 0.0034, 0.97 N |
  | integration points, rounding 1e-5 mm in every step | 12 (p121 does not run) | 8.07 %, 1.51 % | 8 | 0.90 % | 0.0007, 0.22 N |
  | integration points, default rounding | 5 | 5.22 %, 1.39 % | 4 | 0.84 % | 0.0007, 0.14 N |

  What this shows and what it does not. The option removes the large error on p121 extension and lowers the largest
  absolute difference in mu_squeeze from 0.0034 to 0.0007. It does not make every window agree within 5 %: p137 flexion
  (read-out 0.0090) is 8.07 % off and worse than with the node rule, p131 extension (0.0141) is 4.04 % off (5.22 % at
  the default rounding). N_total is not better (largest 0.90 % against 0.77 %). With the rounding width 1e-5 mm in the
  static steps p121 does not converge at t 1.99 (end of the insertion); with the default width it runs. (An earlier
  version of this paragraph said "N_total within 0.5 % everywhere" and "the contact law is now FEBio's"; the first was
  wrong for p131 extension, the second was not measured. Both are withdrawn.)
- Contact direction: a measured difference of the law that is NOT the cause of the residuals. gpufe pushes along the
  smoothed normal of the master surface at the closest point; FEBio pushes along the normal of the slave facet at the
  integration point. On FEBio's own states of the two windows with the largest differences
  (`v2/v20b_laws_on_febio_{p137_flexion,p131_extension}_*_d1e-5.json`) the in-plane part (x) of the sliding force on the
  cage, gpufe law minus FEBio, is -0.20 to -0.27 N (p137 flexion) and +0.21 to +0.59 N (p131 extension) from t 3.75 on
  with the master normal, and -0.06 N and -0.03 to -0.05 N with a further option `contact_normal="slave"` (FEBio's
  direction; needs `contact_points="gauss"`, frictionless only, default 'master'). The windows run with that option
  (`v2/v19_gpufe_dev_v20m_*.json`, table `v2/v20_dev_table_m.json`) did not move:

  | window | master normal | slave normal |
  |---|---|---|
  | p137 flexion | -8.07 % | -7.98 % |
  | p131 extension | +4.04 % | +4.11 % |
  | p131 flexion | +2.04 % | +2.12 % |
  | p000 flexion | -1.35 % | -0.54 % |

  Over the 10 windows that ran with rounding 1e-5 mm in every step: largest 7.98 %, mean 1.66 %, 7 within 1 %, N_total
  largest 0.91 %; p121 with the default rounding: -0.10 % and +0.30 %. Cost of the option: p039 stops at t 1.99 (end of
  the insertion) with it, where the master normal ran. It is not a candidate configuration for V20.
- General finding of this development: agreement of the contact force on FEBio's own states has not predicted agreement
  of the read-out, in either direction. The node rule is 9 to 21 N off on FEBio's states of p131 and gave +0.01 % and
  +0.86 % on p131 extension; the slave-normal law is within 0.1 N there and gives +4.11 %. The read-out is a small
  in-plane resultant (1.6 to 22 N in these windows) of normal forces of 177 to 354 N, read from the stresses of the cage
  face elements.
- Where the difference appears (one window each, `v2/v20b_traj_dev_v20m_*.json`; observations, no cause claimed):
  p137 flexion starts equal (net push 2.819 against 2.811 N at t 3.5) and differs inside the window (-0.08 N at t 3.55,
  +0.20 N at 3.75, -0.38 N at 3.80, -0.21 N at 4.0; the push passes through a minimum near zero in both programs).
  p131 differs at the window start already (+0.11 N at t 3.5) and keeps a drive-moment offset of 13 to 19 N mm through
  both windows. The continuous p131 flexion deck of the platform (no restart, `pilot_tie53c`; FEBio itself differs by
  +0.47 % from its restart window there) gives gpufe / FEBio +2.02 % against +2.12 % on the restart window
  (`v2/v19_gpufe_dev_v20n_p131_cont.json`): on that window the tie formed again at the restart is not the cause.
- State of V20 after this: three contact laws tried (slave nodes; integration points with the master normal; integration
  points with the slave normal). Differences of 0.0005 to 0.0007 in mu_squeeze (0.10 to 0.22 N in net push) remain on
  p131 and p137 with each integration-point law. No further solver option is added for V20 before the PI gives the rule
  of pending item 59.
- Checks of the solver change: the tangent of the new contact against the residual has order 2 down to a relative size of
  1.5e-5 (`v2/v05_taylor_dev_pt_p121_t3.75.json`); with the default options the two registered deterministic runs
  of V7 are repeated bit-identically (tied deck `v2/v07_repeat_dev_v20g_T.json`, friction deck
  `v2/v07_repeat_dev_v20g_F.json`: same increments, same iterations, largest difference 0.0) and gates 1 to 1e pass, so
  the default path of the solver is unchanged. Friction with the new option is not implemented in the tangent yet (the
  solver stops with a message).
- The read-out moves by about 1 % with the rounding width alone: p131 extension with the node rule is +0.86 % at the
  default width and +0.01 % at 1e-5 mm in every step (`v2/v19_gpufe_dev_v20h_p131_ext_nodes_d1e-5.json`; N_total
  -0.70 % in both); with the integration points it is +5.22 %, +4.05 % and +4.04 % at the default width, 1e-4 and 1e-5.
  So on this window the node rule is nearer to FEBio in mu_squeeze and the integration-point rule is nearer in the
  contact force on FEBio's own states. The two statements are about different things; no rule is better in every window.
- What a third registration needs: designs gpufe has not seen (the platform's tied coverage sets have such FEBio
  windows), and a decision of the PI on how a read-out near zero is judged. A relative limit of 5 % on a mu_squeeze of
  0.0090 is 0.00045 absolute. For scale, FEBio against FEBio on the platform side (not gpufe results; the platform
  records them): the same restart file run with other thread counts gives a spread of 0.00018 in mu_squeeze (p000
  flexion), and two solution paths of one design differ by 0.0004 to 0.0006 (capability NUM-07). The platform's own
  test of its items 53 and 57 uses a lower limit of 0.01 on the read-out for this reason. Pending item 59.

Penalty form of the other items: every registered item except V20B ran with the default `auto_penalty_modulus='exact'`
(V3, V4, V5b, V7, V19, V21A/C/D, V22). FEBio itself uses the lower form on tilted facets. One friction development
design (p014) was run with both forms from t 0: the slip before the window is 0.0335 mm ('exact') and 0.0385 mm ('febio')
against FEBio 0.0430 mm (22 % and 10 % low); the difference at the end of the window is 0.0029 and 0.0077 mm; the largest
difference in the window 0.0135 and 0.0126 mm (`v2/v20_window_dev_v21p_p014_ex.json`, `v2/v20_window_dev_v21p_p014_fb.json`).
On this friction deck the per-facet check of the 'febio' form FAILED its criteria (median 3e-4, but single facets up to
0.18 off, against 1.7e-3 on tied decks; the 'exact' form is 15 to 28 % off in the median; `v2/v20_autopen_check_dev_p014.json`),
so the form is not yet shown to be FEBio's penalty on friction decks, and one design does not decide whether it matters
for V21. The default stays 'exact'; the 'febio' form is switched on for runs that are compared with FEBio on tied decks
(self-authorised, same pattern as the option `deterministic`).

## V21a: friction production decks against FEBio (registered, 2026-12-13)

Three hold-out windows never run on gpufe before (p038 extension, p038 flexion, p026 extension), commit `64e776b`, default
options, one run each from t 0 to t 4.0. Read-out: slip vector = mean cage-node displacement minus mean C4-endplate-node
displacement. Limit L = max(5 % of FEBio's slip at the window end, 0.02 mm), for the window end and for every FEBio
output time inside the window.

| Deck | FEBio slip at the end (mm) | difference at the end (mm) | largest difference in the window (mm) | L (mm) | result |
|---|---|---|---|---|---|
| p038 extension | 0.785 | 0.013 (1.7 %) | 0.041 (5.2 %) | 0.039 | above L inside the window (by 0.0016 mm: at the limit) |
| p038 flexion | 1.331 | 0.028 (2.1 %) | 0.092 (6.9 %) | 0.067 | above L inside the window |
| p026 extension | 0.864 | 0.036 (4.2 %) | 0.036 (4.2 %) | 0.043 | within L |
| p014 extension (tuning deck, not evidence) | 0.831 | 0.0045 (0.5 %) | 0.024 (2.9 %) | 0.042 | within L |

Verdict: not passed. All runs complete. The end states agree within 5 %; the paths inside the window do not.
Where the difference starts (`v2/v21a_window_start.json`): equal at t 1; 0.004 mm at t 2 and t 3; at t 3.5 (end of the
follower-load step) FEBio's slip is 1.6 to 1.8 times gpufe's (vector: 0.098 against 0.053 mm for p038, 0.039 against
0.025 mm for p026; x component 0.093 against 0.047 and 0.032 against 0.017 mm). The free translation of C3 along x differs by 10-15 % of its largest value. Cause not quantified; candidates:
increment size in the dynamic steps (gpufe 0.05, FEBio 0.003-0.03), the rigid-body velocity that FEBio builds up in
static steps, the 0.004 mm difference at seating. These three hold-out windows are used up.
Note added later (verdict unchanged): the FEBio windows ran with stick memory, their parent runs (t 0 to 3.5, the same
dumps as `pilot_mu03/<design>_gpuN`) ran without it; gpufe keeps the stick point throughout.

## Cause of the difference before the window (development and V21C, 2026-12-13)

The C3 body is released at t 3.0 and bounces. How far it bounces, and how far the cage slips before the window, depends
on the time increments of the follower-load step. Tuning design p014, gpufe (development, not evidence):

| Increment of the follower-load step | C3 x peak (mm) | C3 z peak (mm) | slip x at t 3.5 (mm) |
|---|---|---|---|
| 0.05 (deck value, 10 increments) | 0.25 | 0.86 | 0.030 |
| 0.025 | 0.40 | 0.97 | 0.040 |
| 0.01 | 0.56 | 1.10 | 0.120 |
| 0.0025 (stopped by hand at t 3.16) | 0.60 | 1.12 | not reached |
| FEBio's own (first 0.05, then 0.0014 to 0.03; 60 increments) | 0.27 | 0.88 | 0.059 |

gpufe is not converged in time in this step (measured). For FEBio this is an inference, not a measurement: no FEBio run
at a second increment size was made; FEBio's value is the result of its automatic increments. The peaks of the 0.0025
row are lower bounds (the run stopped at t 3.16).
V21C (registered): gpufe on FEBio's 46 time points of this step, deck `physio_fric3/p014` (friction coefficient 0.35).
Void by its own gate: one of FEBio's intervals did not converge in gpufe and was cut in two. Descriptive numbers: slip
difference at t 3.5 0.0228 mm with the deck increments, 0.0036 mm with FEBio's time points.
Development run of the whole p014 window with FEBio's time points in both dynamic steps: difference 0.0028 mm at the
window end and 0.0135 mm at most (0.0045 / 0.0243 mm before), C3 x within 3.9 % (9.1 % before).

## V21D: second attempt, gpufe on FEBio's time points (registered, 2026-12-13)

Three new hold-out windows, solver tree of commit `a27e693`, option `time_points` = FEBio's converged times in the
follower-load step (log of the parent run) and in the window (log of the restart run); same read-outs and limits as V21A.

| Deck | FEBio slip at the end (mm) | difference at the end (mm) | largest difference in the window (mm) | L (mm) | C3 x / z | result |
|---|---|---|---|---|---|---|
| p105 extension | 0.829 | 0.005 (0.6 %) | 0.008 | 0.041 | 3.9 % / 0.2 % | within L |
| p093 flexion | 1.223 | 0.128 (10.5 %) | 0.128 | 0.061 | 8.7 % / 18.2 % | above L |
| p110 flexion | 0.408 | 0.0235 | 0.0235 | 0.0204 | 7.6 % / 1.5 % | above L by 0.003 mm (at the limit) |

Verdict: not passed. All runs complete; every FEBio time point was taken (extra points from cut increments: p105 3, p093 8, p110 0).
p093: until t 3.95 the difference stays below 0.053 mm; at t 3.976 (reaction moment about 2700 N mm, target moment
1500 N mm) gpufe computes a sudden spring-back of the cage (slip 0.034 mm backwards in one increment, contact normal
force 207 -> 172 N) that FEBio does not show. Cause not quantified. Read from the stored rows afterwards: FEBio's last
three states (t 3.980, 3.994, 4.0; increments 0.009, 0.014, 0.006) carry a reaction force of -75, -72 and -94 N against
the -100 N follower load (the production read-out program reports the largest force residual of this window as 34 N; it
is 0.35 to 4.8 N in the other five compared windows; `results/method/fric/pilot_mu03rN__*.e04.json`), so FEBio is in a
dynamic transient there too and crosses it in three increments. p093 is not the only window of that batch with a large
residual: p117 flexion 39.7 N, p086 flexion 29.5 N, p079 extension 20.1 N, p125 flexion 11.2 N (none compared yet);
gpufe did not converge on the first of them and cut it. The material law is not the cause (V3 on this state: 8e-12 at most above the denominator floor).
p110: the difference grows slowly through the window.
Exploratory read-out, chosen after the results were known (`v2/v21_target_moment_explore.json`): at the state where the
reaction moment reaches the target moment (the state the production verdict program evaluates) the slip difference is
0.022 mm of 0.886 mm for p093 and 0.010 mm of 0.158 mm for p110. Not a verdict; a design input for the next registration.
Counts over both attempts (read-out R1 only; the tuning deck is included and is not evidence; no rule is claimed).
By the registered rule a window either is within L or is not: "at the limit" is a description added afterwards. R2 (C3
x position within 5 %) failed in all three V21A windows (14.5 / 9.9 / 14.0 %) and in two of three V21D windows:

| Time points of gpufe in the dynamic steps | Extension windows | Flexion windows |
|---|---|---|
| its own (deck increments): V21A and the tuning deck | 3 windows: 2 within L (p026, tuning p014), 1 above (p038, by 0.0016 mm) | 1 window: above L (p038) |
| FEBio's (needs a finished FEBio run of the same deck): V21D and the tuning deck | 2 windows: 2 within L (p105, tuning p014) | 2 windows: 2 above L (p093; p110 by 0.003 mm) |

Direction and load are confounded: no extension window reaches the target moment of 1500 N mm (p105 peaks at 592 N mm),
the flexion windows peak at 3080 to 4840 N mm. All tuning was done on an extension window. With its own increments the
state at the target moment of p038 flexion differs by 0.065 mm of 0.378 mm. Running on FEBio's time points is a diagnosis
only: it cannot be the condition of use, because it needs the FEBio run it would replace. Six hold-out windows are used up.

## Findings of 2026-12-13 that change how the results must be read

1. Width of the contact rounding. The penalty kink is rounded over `contact.DELTA`. With the old single value 0.005 mm every
   loaded contact node of the production deck sat inside the rounding (working penetration 3e-5 mm): normal stiffness 10
   times below the penalty, and 30-45 Newton iterations per dynamic increment. Now: static steps 0.005 mm, dynamic steps
   1e-5 mm (`NewtonSolver._set_delta`): 4 to about 30 iterations per dynamic increment, median about 10 (registered runs;
   the 0.005 mm case is `v2/v20_window_dev_p014_ext.json`, the narrow widths `v2/v20_window_dev_width_*.json`). The static value is a regularisation of the first touch and is
   NOT FEBio's contact law at low load: gate 1c has a low-load control row that fails by 209 % with 0.005 mm and a row
   with 1e-5 mm that matches the standard-load row. Widths of 1e-4 mm or less in the static seating step do not converge
   at the first touch (the cage, held on three pin nodes, moves as a whole in every iteration). FEBio passes that spot
   with line-search steps near zero and its displacement / energy criteria only (residual tolerance off).
2. FEBio updates the velocity and acceleration of a rigid body in static steps too. The potting body therefore enters the
   first dynamic step with a velocity that has no physical meaning. gpufe reproduces this by default (option
   `rigid_static_kin`); with it switched off the gate 1e case differs from FEBio by a relative error of 2.0 (control row).
3. FEBio's rigid-body log columns thx / thy / thz are the rotation vector (axis times angle), not Euler angles.
4. A static solution of the production deck does not exist past t 3.0 for this solver: the C3 body is released onto a cage
   held by friction only; the inertia term is needed, as in production.
5. The release of C3 at t 3.0 is a step change. The bounce that follows, and the slip of the cage before the window, are
   not converged in time (table above): the peak of the C3 x position grows by a factor 2.4 and the peak of z by 1.3 from an increment of 0.05 to 0.0025 (gpufe). This
   is a property of the deck protocol and the time integration; it concerns the FEBio production runs as well (PI pending
   item 49). An increment dependence of the translation at t 3.5 was measured before in FEBio (plan section 5: p139, p062)
   and attributed there to the re-anchoring of the stick point; the mechanism may differ, because gpufe shows the bounce
   with the stick point kept. No FEBio run at a second increment size was made today.
6. On two different sets of time points the two solvers differ before the window by 0.02 to 0.05 mm (three designs). The
   comparison on FEBio's time points removes most of that on the tuning deck but did not make the flexion windows agree.
7. The FEBio production chain mixes two stick rules: parent runs without stick memory, windows with it.

## Gates (formula level, against FEBio 4 on the same input)

| Gate | What | Result at commit 64e776b and again on the working tree that became b6cc2c6 (the gate reports carry no commit) |
|---|---|---|
| 1 patch | homogeneous deformation, element stress and nodal reactions | PASS: all materials < 5e-12, spring 5e-8 |
| 1b equilibrium | clamped bar, every node displacement and reaction | PASS: 2.8e-8 / 1.5e-7 / 1.5e-6 |
| 1c friction | block pressed then dragged; Coulomb ratio; low-load rows for the contact rounding | PASS: ratio within 0.54 %; low-load narrow row passes, low-load wide control fails as it must |
| 1d stick memory | cyclic drag below the slip limit | PASS: cycle-end drift 0; the re-anchor control fails as it must |
| 1e dynamic | bar with a free rigid cap, static step then dynamic step | PASS: 4e-8 to 2e-7; three negative controls fail as they must |

Formulas were transcribed from the FEBio 4 source in `third_party/FEBio` of the platform repository. Sign convention:
FEBio node reactions = minus the internal force (checked in gate 1).

## Independent audit (2026-12-13)

`human_study/qa/audits/QA_AUDIT_2026-12-13_gpufe.md` (platform repository): no conflict with a PI decision, R04 intact; 0
high, 6 medium, 15 low findings (21) on the records. Corrected here and by errata in the five conclusion audits: the count of
passed items, the wording about FEBio's time convergence (inference), the force-residual range, the extra points of p093
(8), the x / z bounce factors, the material count, the claims about the control rows, the code-state proof of V22 / V21A.
Open for the PI: the release condition of R04 is written in three different ways (plan section 8, the R04 text, the
label text); convergence in gpufe can be declared by the 0.05 N residual floor alone (plan item V6, open); the controls of
V3 / V4 / V5b did not follow plan section 2 rule 4 (error of 2 times the limit).

Controls with twice the threshold (CTL2X, registered `870170f`, one run each, conclusion audit checked, 18:45): for V3, V4
and V5b an error of 2 times the threshold put into the output of the tested code is flagged in 49 of 49 rows, an error of
half the threshold is not flagged in 49 of 49 rows, and the read-outs without injection repeat the registered values
(`v2/GPUFE_CTL2X_CONCLUSION_AUDIT.md`, script `gpufe/verify/v_ctl2x.py`). This closes the deviation from the plan for the
read-out resolution only: one kind of defect per read-out, no new plan item passes by it, and the result is close to
certain in double precision. The main read-out of V5b stays 0 by construction (a regression check).

