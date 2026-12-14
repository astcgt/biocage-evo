# Verification workflow

The rules below come from errors that actually happened while gpufe was verified. Each step removes one kind of error.
The words in the records (pre-registrations, audits) are Traditional Chinese; the verdict words are
通過 (pass), 灰區 (grey zone), 不通過 (fail), 算不出 (not computable).

## 1. Development first, registration second

- Development runs (`dev_*` tags) are free: they find the decks, the tolerances and the run time.
- Facts that need only FEBio (what FEBio does on the test model) are measured before the registration, so the pass rule
  can name them.
- Every threshold is frozen in the registration. No threshold is moved after a run.

## 2. Pre-registration

A file `results/gpufe_verify/v2/GPUFE_<ITEM>_PREREGISTRATION.md` states: the question, the models, the run names, what is
read, the pass rule with numbers, controls that must fire (a check that cannot fail proves nothing), the predicted result,
and what each outcome would mean. It is committed before the run; the commit time is the proof of order.

## 3. The run

`gpufe/verify/regrun.sh <registration.md> <run name> <script.py> [arguments]`

- refuses when the registration is not committed or has local changes;
- refuses when `gpufe/` differs from the commit (a result must belong to a known code version);
- refuses a run name that was used before: one run per registered name, a failed run is not repeated until it passes;
- records date, commit and code state before and after, the command, the GPU, a log and a `.done` marker with the exit code.

A registered run is never rerun. A new question gets a new registration and new names.

## 4. Conclusion audit

`results/gpufe_verify/v2/GPUFE_<ITEM>_CONCLUSION_AUDIT.md`, written after the run and before the result is stated anywhere.
Seven parts: the conclusion sentence, method, data, background (consistent / contradicting / open, with sources), logic,
scale (size of the effect against the threshold, as a ratio), and what cannot be claimed. Most past errors were not in
the code but in the step from numbers to sentences (a quantity of the wrong kind, a ratio with a degenerate denominator,
a failed control read as a known effect); the audit asks each of these questions once.

## 5. One status file, generated sentences

`results/gpufe_verify/status.json` holds the status of every plan item. `gpufe/verify/status.py` prints the count
sentence that every record uses; `--check` fails when a passed item lacks a passing audit, when a passed item has a failed
registered run but no caveat, or when a record's status cell or count sentence differs from the file. Numbers in summaries
are generated from the result files by script, never typed.

## 6. Changes to the solver

- A new solver option keeps the old default and is proven not to change the default path (same results bit for bit on
  the gate checks).
- Changing a default is a solver change: all gates run again and the affected items are confirmed again.

## 7. Push

`harness/scan_gate.sh <remote> <branch>` scans the files and the commit messages and pushes only when nothing is found.

## Cost control

Cheap deterministic checks (scripts) run first and on every change. Reviews by a second reader are kept for milestones.
