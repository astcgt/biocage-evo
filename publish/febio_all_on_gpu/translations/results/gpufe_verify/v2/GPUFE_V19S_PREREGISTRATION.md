<!-- translation of results/gpufe_verify/v2/GPUFE_V19S_PREREGISTRATION.md; source sha256 a076447f0afc3f2d15a6e85d741e86d41d6bb9891c2e930612bed72c42e997c1 -->
# Pre-registration of GPUFE_V19S

Written: 2026-12-14 02:52 (+0800). **This file was written and committed before any computation that produces a conclusion was run.**

## Question and why we ask it
In the first registration of V19 (`GPUFE_V19_PREREGISTRATION.md`), the item "switching on the plot-file output does not change the computation" used this method: compute the same input twice, once with output on and once with output off, and the two runs must agree to 1e-9. Both cases failed (1.2e-4 mm, 0.003 mm). A later check found that two runs that both have the output off differ by just as much (2.5e-6 to 4.8e-4 mm). So that method cannot separate "the difference caused by the output" from "the difference that the solver itself has in every run". It did not answer the original question. The verdict of that run (fail) stays as recorded and is not rewritten.
This time we measure the property itself:
- Question: after every call of the output program (`xplt_write.Plot.add()`), is the solver state **bit-for-bit identical** to the state before the call?
Analogy: we want to know whether taking a photo knocks the model out of place. Last time we built one model with photo and one without, and compared them, but two models are never exactly the same anyway. This time we measure all dimensions once before and once after the photo on the same model.
To compute the "simple mean of the stress at the integration points", the output program temporarily changes the integration-point weights and volumes of the element groups, and puts them back after the computation. If they are not put back, the later computation would use wrong weights. This is the error we want to catch.

## Data and construction (fixed in advance)
- Code: `gpufe/` at commit `9379668` (`verify/statefp.py`, the run option `plot=2` of `verify/v20_window.py`, the `state` mode of `verify/v19_plot.py`; `xplt_write.py` is not changed). Each command is run once through `gpufe/verify/regrun.sh`, GPU 0, 2 CPU threads. FEBio is not run.
- Two cases, the same as C of the first registration of V19 (development used only the last part of the p014 extension window):
  - T: `human_study/al_v2/physio_fix/p063_gpu3` (tied, full run, six directions).
  - F1: `human_study/al_v2/pilot_mu03rN/p038/w_extension` (friction, full run, extension window).
- Computation: `v20_window.py <case.feb> 9000 v19s_T plot=2` and `... v19s_F1 plot=2` (the solver options are the default values, the same as C of V19, V21A and V22). Then `v19_plot.py state v19s_T v19s_T` and `v19_plot.py state v19s_F1 v19s_F1`.
- What `plot=2` does: at the end of every increment, first take the fingerprint of the whole solver state, call `plot.add()` (it computes the same output content and writes it to the null device, so it uses no disk), then take the fingerprint again, and compare the two. The fingerprint walks every array, number, string and gpufe object reachable from the solver object (position, time, velocity and acceleration, every rigid body, every contact pass, and for every element group G, w, V0, the connectivity table, the load curves, the model dictionary, the quasi-Newton vectors, the random state). For each piece it computes one bit-for-bit checksum.
- These two are new computations (new label `v19s_*`). The registered computations of C of V19, V21A and V22 are not rerun, and speed is not assessed.

## Read-outs (fixed in advance)
- One entry per increment: the fingerprint before and after the call is the same or different. When different, record which pieces.
- `missing`: every state quantity saved by `_snap()` and the G, w, V0 and connectivity table of every element group must be found in the fingerprint (if not found, the fingerprint does not cover it).
- `skipped`: object types that the fingerprint did not walk into. Only two are allowed: Python functions and the factorization object of the linear solver (`nvmath...DirectSolver`). Any other type means fail.
- `first_call_diff`: the pieces that change when the output content is computed for the first time in the whole process. During development there was only one piece: `s._cfun.keys` (the kernel-function table gains the "with stress" version; the solver itself uses only the "without stress" version). This one call is done before the first increment and before the first check, and is listed separately.
- Controls (one set at the first increment and one at the end of the computation): (1) keep the changes that the output program makes temporarily and do not put them back (multi-integration-point groups changed to single-point weights; three-field groups changed to uniform weights and modified V0); (2) in the position, the element-group G, one rigid body, and several arrays of a contact pass, pick one value each and move it by the smallest floating-point step (flip a boolean); (3) draw one random number. For each item the fingerprint must change, and the piece that changes must be the piece that was touched; after restoring, the fingerprint must return to the original.

## Ruler verification (seven checks)
**V1 Dimension**: The read-out is "how many state pieces differ before and after the call", and the question asks the same thing (was the state changed). It is not inferred from displacement differences.
**V2 Null not degenerate**: The controls make the fingerprint change (during development every one of the ten controls was caught, in both sets); this is not a gauge that is "always identical".
**V3 Null shape**: This is not a statistical test. There is no distribution and no denominator.
**V4 Reachability**: Reachable. During development (p014 extension window, t 3.5 to 4, 20 increments, 194 iterations) all 20 entries were identical, `missing` was empty, `skipped` had only the two allowed types, and `first_call_diff` had only the kernel-function table. The threshold (0 pieces different) is set by the question itself, not by the data.
**V5 Comparability**: What is compared is the two fingerprints of the same solver object at the same time, before and after, and between them there is only one `plot.add()`.
**V6 Composite score**: Not applicable.
**V7 Scale contrast**: The smallest detectable change = one smallest floating-point step of one value (this is what the controls inject, the smallest possible change). The threshold is 0 pieces different, so any change of at least one step is judged fail. Item 4 of section 2 of the plan, "the control injects 2 times the threshold", does not apply here (the threshold is 0). Instead we use "the smallest possible change must be caught".

## Gates and criteria (if a control fails, the run is void: end early and do not look at the main result)
- Gate: if `regrun.sh` refuses to run, the run does not count as run. If in any set of controls one item is not caught or not restored, that case is void (write "cannot be judged").
- Each case passes (`pass` of `v19_plot.py state`): the computation finished (`finished`); every increment has one check entry; every entry is identical; `missing` is empty; `skipped` has only the two allowed types; `first_call_diff` is only `s._cfun.keys` or empty; both sets of controls (first increment, end) have every item caught and restored, and each set contains "not put back", position, group G, rigid body, at least one contact-pass array, and the random number.
- Overall verdict: write "pass" only when both T and F1 pass.
- Rule for the state of V19 (fixed in advance): if this run passes, the state of V19 changes to pass, and the same row states that the "on / off comparison" of the first registration failed and why; if this run fails, V19 stays fail. This rule is put into the pending items, and the PI can change it back to "partial pass".
- The thresholds (0 pieces different, two allowed types) are frozen before the run.

## Consistency with background (whom this prediction must agree with)
- `results/gpufe_verify/v2/GPUFE_V19_CONCLUSION_AUDIT.md`: consistent. The "on / off" fail of C in that file stays as recorded. Its audit already states that the method cannot separate the output from the spread of the solver, and it suggests measuring the state itself. This run does not rewrite that verdict.
- `results/gpufe_verify/v2/v19_state_dev_p014.json`: consistent. Development result: all 20 entries identical; both sets of 10 controls were caught and restored.
- `results/gpufe_verify/v2/v19_onoff_v19c_T.json`: open. The two computations with output on and off differ by 1.2e-4 mm. If this run passes, this difference can only be attributed to the spread of the solver in each computation (the question of V7); if this run fails, the output is also one source.
- `docs/GPUFE_VERIFICATION_PLAN.md`: consistent. The criterion of V19 (feeding FEBio data gives the same output) already passed 3 cases in the first registration; this run is an extra check and does not relax it.
- `human_study/DECISIONS.md`: consistent. Restriction R04 stays; a pass of this run does not lift R04.

## Predictions made in advance (right or wrong, both are recorded)
- T passes: 85 %. The most likely error: the tied case has a tied pass and six dynamic steps, and an object type not seen during development may appear (`skipped` gets one more type), or the first call may change one more cache piece.
- F1 passes: 88 %. It is of the same kind as the development case (friction window), but the full run includes insertion and release.
- Both pass: 78 %.
- If it fails, the most likely reason is "the coverage rule of the fingerprint must be extended" and not "the output really changed the state". In that case it is still written as fail by the rule, and after the extension a new registration is needed.

## What must not be said
- Do not say "the results of the two computations with output on and output off are the same": the two computations differ anyway (V7). This run measures whether the state was changed by the output program.
- Do not say the solver is reproducible: that is V7, not yet passed.
- Do not claim anything about places the fingerprint does not cover: the internal state of GPU libraries (memory allocation, the inside of the linear-solver factorization object, compile caches) is not in the fingerprint.
- Do not say that the gpufe verdict numbers agree with FEBio (V20, V21), and do not say gpufe is verified or can be used for ranking and verdicts: R04 stays.
- Only the default way of calling `plot.add()` (current state, current time) was verified; calls that pass in another position field were not verified.

## Output
`results/gpufe_verify/v2/v20_window_v19s_{T,F1}.json`, `v19_state_v19s_{T,F1}.json`, `logs/regrun_*`; audit `results/gpufe_verify/v2/GPUFE_V19S_CONCLUSION_AUDIT.md`.
