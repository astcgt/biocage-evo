<!-- translation of results/gpufe_verify/v2/GPUFE_V6W_CONCLUSION_AUDIT.md; source sha256 8d335b2c84a23ccadb9d9847b0f22a69a15c9fdc4ad20b25ac9d01b52e7b39c8 -->
# GPUFE_V6W conclusion audit

**Audit time**: 2026-12-23 12:52 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V6W_PREREGISTRATION.md
**Verdict**: cannot be judged (無法判定)

## Conclusion sentence

In the two dynamic steps of design p014, the tolerance ladder with "a fixed list of increments and deterministic switched on" **was not measured**: the verdict is "cannot be judged". There are two layers of reasons: (1) the registered gate requires that neither d1 nor g has a cut before t 3.15, and both were cut once at t 3.08125 (still so even with the iteration limit relaxed to 240); (2) because of this I stopped t10 at 12:52 and did not start t100, to leave the time for step 3, so the reason recorded by the read-out program is "t10 did not finish, t100 has no report".
Facts that are only listed and not taken as a verdict: the two deterministic computations (d1, g) have exactly the same slip at the 10 common time points (difference 0), and even the positions of the cuts are the same; two identical computations without deterministic (n1, n2) already differ by up to 7.2 times the bound within the clean range.

## 1. Method

- Physical quantity measured by the instrument: the slip difference of two gpufe computations at the same time (mean displacement of the cage nodes − mean displacement of the C4 endplate nodes, a vector, in millimetres)
- Physical quantity of the truth / comparison object: the V6 bound = 0.1 % × max(|slip|, 0.031 mm) (millimetres)
- Same kind of physical quantity: yes (millimetre against millimetre, the same time, the same starting state file, the same list of increments)
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: each leg is one deterministic computation against a threshold fixed in advance; there is no sampling distribution; the denominator of the ratio has a lower limit of 0.031 mm × 0.1 % and will not degenerate.

- Sample size: n = 1 design (p014, used in development), 1 starting state; 8 legs plus the read-out were registered: d1, g, n1, n2, fn finished (exit code 0); t10 was computed up to t 3.18 and stopped by me; t100 was not started; hn was stopped by me 40 seconds after it started (exit code 143); the read-out has exit code 0.
- Coverage: only the deck of the extension window, t 3 to 4; the clean range is very short: pairs that include d1 are read only up to t 3.075 (3 time points), n1 against n2 is read up to t 3.15 (9 time points). No pair has the load window after t 3.5 in its clean range.
- Shape of the distribution of the denominator / null: not applicable (see the non-statistical conclusion above; results/gpufe_verify/v2/v06w_window_read_v6w_reg.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - results/gpufe_verify/v2/v20_window_dev_v6h_w_t100_p014.json: consistent. The ÷100 computation of development was cut at t 3.075; this one relaxes the iteration limit to 240 and has a finer list of increments, and d1 at the original tolerance was still cut at t 3.08125.
  - results/gpufe_verify/v2/GPUFE_V7_CONCLUSION_AUDIT.md: consistent. The V7 registration measured that repeated deterministic computations are identical bit for bit; in this one the slip difference of d1 and g at the 10 common time points is 0.
  - results/gpufe_verify/VERIFICATION.md: consistent. The V6 row states "the ladder of the window cannot tell the cause"; this one does not change that sentence, it only adds the fact that "the fixed list of increments cannot be held in this step".

## 4. Logic

1. Gate rule (registration file): the ratio of g against d1 up to t 3.15 is ≤ 0.01, and neither of the two has a cut before that → the first cut of both d1 and g is at t 3.08125, the clean range reaches only t 3.075, and the gate does not pass (evidence: legs.d1.first_cut_t, legs.g.first_cut_t, pairs.g_vs_d1.fully_read = false in results/gpufe_verify/v2/v06w_window_read_v6w_reg.json)
2. The gate does not pass → by the registration "if it does not pass, it cannot be judged, and the other numbers are only listed and not interpreted"; at this point t10 had just been computed up to t 3.18 (already cut once), and if t100 waited for t10 to finish, it would be past the lane deadline 13:15 and could not be started → at 12:52 I stopped t10, did not start t100, and ran the read-out directly (evidence: results/gpufe_verify/v2/logs/v6w_reg_lane_gpu2.log)
3. The read-out program first checks whether the required legs are complete, so the reason it records is "t10 did not finish, t100 has no report", with the verdict "cannot be judged" (無法判定); even if all four had finished, the gate of step 1 would give the same verdict (evidence: why and verdict in results/gpufe_verify/v2/v06w_window_read_v6w_reg.json; gpufe/verify/v06w_window_read.py)
4. Only listed: the ratio of d1 against g at the three clean time points is 0; I also compared all 10 common time points of the two reports directly (including after the cut), the slip differences are all 0, and the cut positions of the two are the same (evidence: results/gpufe_verify/v2/v20_window_v6w_reg_d1.json, results/gpufe_verify/v2/v20_window_v6w_reg_g.json)
5. Only listed: n1 against n2 (identical settings, without deterministic) is at most 7.2 times the bound in the clean range (up to t 3.15) (t 3.1125, 2.2e-4 mm); n1 was cut at t 3.15625 and n2 was not; after that the increments of the two differ, and it is not within the clean range (evidence: pairs.n1_vs_n2 in results/gpufe_verify/v2/v06w_window_read_v6w_reg.json)
6. Only listed: d1 against t10 is at most 0.64 times the bound at the three clean time points; fn against n1 is 2.75, smaller than its noise floor (7.2 of n1 against n2), so the effect of the 0.05 N floor cannot be told apart (evidence: pairs.d1_vs_t10, pairs.fn_vs_n1 in results/gpufe_verify/v2/v06w_window_read_v6w_reg.json)
7. Only listed: the largest accepted residual at the original tolerance is 0.49 N (d1), 1.03 N (n1), 0.71 N (n2); all increments were accepted by the ratio check (except fn, which has 36 accepted by the 0.05 N floor) (evidence: legs in results/gpufe_verify/v2/v06w_window_read_v6w_reg.json)
8. Deviations (recorded as they are): (a) hn was stopped by me at 12:40: two jobs of the main line were waiting for threads, the main line has priority, and I gave up the 2 threads of the GPU 0 lane; so the effect of the increment size was not measured in this one. (b) The commit in the provenance records of the legs differs (b8b44bd, 1564563, 9b50653, c28ab10): other work lines made commits during the computation; `git diff b8b44bd c28ab10 -- gpufe` is empty, and the solver program did not change. (c) The time rule was changed once before the registration, as written in the registration file. (d) The deterministic legs are on GPU 2, shared with a service of another account, with a margin of about 2.6 GB; the guard program did not trigger (evidence: results/gpufe_verify/v2/logs/v6w_reg_lane_gpu0.log)
9. Predictions made in advance, right or wrong: 1 (the gate passes) is wrong: the difference is 0, but it was blocked by the clause on cuts; 2 (t10, t100 will be cut) is right for t10, t100 was not measured; 3 was not measured; 4 (n1 against n2 > 1) is right; 5 (fn against n1 is of the same order as the noise) is right; 6 was not measured (evidence: results/gpufe_verify/v2/GPUFE_V6W_PREREGISTRATION.md)

## 5. Scale

- This effect: there is no main effect to report (the verdict is cannot be judged). The largest of the listed numbers is n1 against n2 at 7.2 times the bound.
- Known detectable effect in the same batch of data: the difference of the deterministic repeat (d1 against g) is 0; so 7.2 is not noise of the measuring method, but "without deterministic, two computations with the same settings really do arrive at different states".
- Ratio: 7.2 (slip difference of n1 against n2 ÷ V6 bound; the maximum over the 9 time points within the clean range). This number only shows that the difference between repeat runs exceeds the bound in this step; it is not a conclusion about the ladder.
- **Reference verified**: the reference is the V6 bound fixed in advance (0.1 % × max(|slip|, 0.031 mm), which is 3.1e-5 mm at t 3.1125), not a measured effect, so it will not degenerate; the noise of the measuring method itself is confirmed to be zero by the deterministic repeat (d1 against g, difference 0).

## 6. What cannot be claimed

- Do not say the tolerance ladder converges or does not converge: ÷10 against ÷100 was not measured.
- Do not say "a deterministic computation is certainly repeatable up to t 4": only the first 10 time points (up to t 3.15) were compared.
- Do not say "the stopping condition is (or is not) the reason why the answer of the window is unstable": the causes have still not been separated. This one only adds two things that we know: the fixed list of increments cannot be held in this step (it is still cut with an iteration limit of 240), and the difference between repeat runs without deterministic already reaches 7.2 times the bound within the first 9 increments.
- Do not extend the 7.2 of n1 against n2 to the load window (after t 3.5): that segment is not within the clean range. I also saw that the difference over the whole segment reaches at most 192 times the bound (t 3.575), but by then the increments of the two were already different, and the effect of the cuts is mixed in.
- Do not extend to other designs, the flexion window or shipped settings (this one uses `max_newton=240` and a fixed list of increments).
- The effect of the increment size was not measured in this one (hn was stopped); the development numbers from before the registration (the slip at t 3.25 changes from 0.0335 to 0.0572 mm with the increment) are still only development numbers.
- The status of V6 does not change (`OPEN`); restriction R04 and the capability labels do not change.
