<!-- translation of results/gpufe_verify/v2/GPUFE_V5F_CONCLUSION_AUDIT.md; source sha256 8cce267018aa6334359ba1dbdbec21c0d7fc11047b4d1f1ef50be274c70e88fc -->
# GPUFE_V5F conclusion audit

**Audit time**: 2026-12-23 00:46 (+0800)
**Matching pre-registration**: results/gpufe_verify/v2/GPUFE_V5F_PREREGISTRATION.md
**Verdict**: cannot be computed (算不出)

## Conclusion sentence

The verdict of GPUFE_V5F (tangent check that only adds the missing tied model) is "cannot be computed (算不出)": none of the three tied designs on the list, p009, p018, p021, reached the probe time t 3.8; gpufe with the as-shipped settings (`matrix="general"`) stopped at t = 3.531, 3.501, 3.551 respectively, with residuals of 9.8e4 to 1.6e7 N (divergence). The gate of the method of measurement passed, but there is not a single main result to read. V5 stays DEV.
Together with p011 of GPUFE_V5E, 4 of the 4 newly tried tied designs do not reach it; p007, which reached it this morning, still reaches it when rerun with the present program (development run, `all, frozen` 5.6e-16), so this is not caused by today's program changes.

## 1. Method

- Physical quantity measured by the instrument: d = |K v + J v| ÷ |K v|, dimensionless (force ÷ force). No state was measured in this one.
- Physical quantity of the truth / comparison object: if the tangent is the derivative of the residual, the theoretical value of d is 0 (dimensionless); threshold 1e-8.
- Same kind of physical quantity: yes
- If not, the legitimate statistic is: not applicable

## 2. Data

**Non-statistical conclusion**: deterministic computations against rules fixed in advance; there is no sampling distribution; this one has no read-out, so there is also no denominator.

- Sample size: n = 0 states that reached the probe point (none of the 3 designs on the list reached it); 2 small example states of the gate × 3 seeds (41, 42, 43). 5 registered names were run: `v05f_reg_gate` (exit code 0), `v05f_reg_t1`, `t2`, `t3` (exit code 1, allowed by the rules), `v05f_reg_read` (exit code 0); `v05f_reg_sym` and `v05f_reg_readsym` were not run, following the rules.
- Coverage: tied model 0 states.
- Shape of the distribution of the denominator / null: not applicable (no read-out; results/gpufe_verify/v2/v05f_reg_readout.json).

## 3. Background

- This conclusion must be consistent with these earlier results / literature:
  - results/gpufe_verify/v2/GPUFE_V5E_CONCLUSION_AUDIT.md: consistent. p011 of that one diverged at t 3.351; the three designs of this one diverged at t 3.50 to 3.55. The same kind of phenomenon.
  - results/gpufe_verify/v2/GPUFE_V5D_CONCLUSION_AUDIT.md: consistent. The tied design p007 of that one (void) reaches t 3.8 with the as-shipped settings; p007 rerun today with the present program also reaches it (results/gpufe_verify/v2/v05d_dev_regress_p007.json). So it is "some tied designs reach it and some do not", not the program being broken today.
  - docs/GPUFE_VERIFICATION_PLAN.md: pending. There is no new verdict on V5.

## 4. Logic

1. Registration commit 541024c (template time 00:24, commit 00:24:57), and the runs came only after it (00:25 to 00:43); `dirty_gpufe` is true, because of `gpufe/verify/v17g_hold_restart.py` of another work line (evidence: results/gpufe_verify/v2/GPUFE_V5F_PREREGISTRATION.md)
2. The gate of the method of measurement passed (all three checks are true), so the program allowed the main result to be produced (evidence: results/gpufe_verify/v2/v05e_regf_gate.json)
3. The list was run to the end in order: p009 stopped at t 3.53135, p018 at t 3.50078, p021 at t 3.55078, all with 60 iterations and no convergence after 6 cuts, residuals 1.2e7, 9.8e4, 1.6e7 N; not one reached the probe point (evidence: results/gpufe_verify/v2/logs/v05f_reg_t1.log)
4. Following the registered rule "none of the three designs reaches it → cannot be computed", the verdict is "cannot be computed"; the read-out file of the program is also not computable (evidence: results/gpufe_verify/v2/v05f_reg_readout.json)
5. Ruling out "broken by a change today": p007 (reached it today at 05:46 at commit db7f761) was rerun with HEAD, reaches t 3.8, `all, frozen` 5.6e-16, `contact, frozen` 3.8e-12, control 1.000e-6. This is a development run, not a registered result (evidence: results/gpufe_verify/v2/v05d_dev_regress_p007.json)
6. Predictions right or wrong: 1 is right (the gate passes). 2 is wrong: I estimated that at least one design would reach it, and in the end none of the three did. 3 and 4 have no data (evidence: results/gpufe_verify/v2/v05f_reg_readout.json)

## 5. Scale

**Scale exception**: this one measured no effect at all (0 states reached the probe point), and there is no read-out that can be compared. The only thing that can be compared is "the fraction that reaches it": of 4 newly tried tied designs, 0 reached it (p011 of V5E plus the 3 of this one); the tied designs p005, p007, p063 computed earlier with the as-shipped settings all reached it.

## 6. What cannot be claimed

- Do not say "V5 passes"; V5 stays DEV. The four registrations are, in sequence, "cannot be judged", "void", "cannot be computed", "cannot be computed".
- Do not say the tangent of the tied contact has a problem: it was not measured. Do not say it has no problem either: the registered evidence is 0 states; the 5.6e-16 of p007 is a development observation.
- Do not state the cause of the divergence: it was not investigated. The fact that can be stated is: gpufe with the as-shipped settings diverges on the extension input files of these 4 tied designs, between the later part of the rotation step and the start of the window (t 3.35 to 3.55).
- Do not extend "0 of 4" to all tied designs: the list is "the first few by number of the designs that had not been computed", not a random sample; the designs that could be computed earlier are ones used during development.
- Do not add a fifth registration with the same approach to make this up: whether it is reached is no longer a matter of luck, the divergence must be dealt with first, or the project lead decides how V5 is to be closed.
- Do not lift restriction R04 or change the capability labels; neither the defaults nor the thresholds were changed.
