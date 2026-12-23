# FEBio_all_on_GPU

**English** | [繁體中文](README.zh-TW.md)

**gpufe: an implicit nonlinear finite-element solver that runs every stage on the GPU (assembly, contact, Newton
iteration, sparse direct solve) and reads FEBio-format models.** Written in Python with PyTorch, CuPy and NVIDIA cuDSS.
The repository also holds the verification harness used to test it: pre-registered checks, a run wrapper that refuses
unregistered or modified-code runs, conclusion audits, and one status file from which every summary sentence is generated.

> **This is not FEBio.** gpufe is an independent solver that reads the FEBio 2.5 input format and copies FEBio's
> formulations where stated, so that its results can be compared with FEBio line by line. It is not affiliated with or
> endorsed by the FEBio project. For production runs of FEBio itself on the GPU, see the companion repository
> [GPU-FEBio-Converger](https://github.com/astcgt/GPU-FEBio-Converger) (FEBio 4.13 with a cuDSS linear-solver plugin).

## Status: research code; verification closed with open items; the solver is not verified

**The verification plan was closed on 2026-12-24 with items that are unfinished or not passed. Closing ends the work on the
plan; it is not a pass.** The closing sentence: {{CLOSED_EN}}.

{{COUNT_EN}}.

{{NOT_PASSED}}. (FAILED_PART: some registered parts failed. OPEN: no registered check has passed: the item was not started, or, marked *, a registered check of it was not passed. DEV: development results only; the registrations made gave no verdict that moves the status. NOT_GPUFE: an item about FEBio, not about gpufe.)

Restriction in our own study: {{RESTRICTION}}. In plain words: gpufe results are for development and
cross-checks only, and closing the plan did not change that. The item table with links to every conclusion audit is in
[results/gpufe_verify/VERIFICATION.md](results/gpufe_verify/VERIFICATION.md); the plan with every pass rule is
[docs/GPUFE_VERIFICATION_PLAN.md](docs/GPUFE_VERIFICATION_PLAN.md). The records were written in Traditional Chinese; each
Markdown record carries a complete English translation first and the Chinese original below it. The status lines above are generated from
[results/gpufe_verify/status.json](results/gpufe_verify/status.json) at export (source commit {{COMMIT}}), not typed.

## What the solver does

| Part | File | What it implements |
|---|---|---|
| Input | `gpufe/feb.py` | Reader for FEBio 2.5 `.feb` files. Only the features it supports are read; any other keyword raises an error, so nothing is silently ignored. |
| Elements and materials | `gpufe/mech.py`, `gpufe/kern.py` | Total-Lagrangian tet4 and hex8 (hex8 three-field form for uncoupled materials). Neo-Hookean, orthotropic, Holmes-Mow, fiber-exp-pow, uncoupled Gent, prestrain, nonlinear springs. Formulas follow the FEBio 4 user manual. |
| Model | `gpufe/model.py` | Element groups, rigid bodies, boundary conditions, pressure loads, contact interfaces, as torch tensors on the GPU. |
| Contact | `gpufe/contact.py` | Node-to-facet penalty contact after FEBio's sliding-elastic and tied-elastic interfaces: Coulomb friction with stick memory, optional return mapping of the stick anchor, smoothed contact onset, two-pass option. |
| Newton solver | `gpufe/newton.py` | Newton iteration with the exact element tangent (forward-mode autodiff), rigid-body degrees of freedom by a prolongation matrix, line search, sparse direct solve with NVIDIA cuDSS through `nvmath-python`, static and dynamic (generalized-alpha) steps, automatic step cutting. |
| Base solver | `gpufe/solver.py` | Load curves, steps and boundary-condition handling shared by both solvers; an explicit adaptive dynamic-relaxation solver (the first version). |
| Output | `gpufe/xplt_write.py`, `common/xplt.py` | Writer and reader of FEBio `.xplt` plot files (format 3.x). V19 checked that the study's own read-out programs give the same numbers from a gpufe plot file as from FEBio data passed through the writer; other post-processing tools were not tested. |

## Requirements

- Linux, an NVIDIA GPU with CUDA 12, Python 3.10 or later.
- `pip install -r requirements.txt` (PyTorch, CuPy, nvmath-python with cuDSS, NumPy).
- FEBio 4 (`febio4`) only for the checks that compare with FEBio. Copy `config.example.json` to `config.json` and set
  `febio_bin` (or set the environment variables `FEBIO_BIN` and `MKL_LIB`).

## Quick start

```bash
cp config.example.json config.json            # then edit febio_bin
cd gpufe
CUDA_VISIBLE_DEVICES=0 python gate1_patch.py        # homogeneous patch tests, gpufe vs FEBio on identical input
CUDA_VISIBLE_DEVICES=0 python gate1b_equilibrium.py # non-homogeneous equilibrium vs FEBio
CUDA_VISIBLE_DEVICES=0 python gate1c_friction.py    # sliding block: Coulomb ratio vs FEBio
CUDA_VISIBLE_DEVICES=0 python gate1d_stick_memory.py # a sticking interface must not creep under cyclic shear
CUDA_VISIBLE_DEVICES=0 python gate1e_dynamic.py     # dynamic step vs FEBio, same time integration
```

{{REPRO}} (one spring case of `gate1_patch.py` needs the study model and was skipped): see
[results/gpufe_verify/fresh_clone_reproduction.json](results/gpufe_verify/fresh_clone_reproduction.json).

To solve your own model:

```python
import sys; sys.path.insert(0, 'gpufe')
import feb, model, newton
s = newton.NewtonSolver(model.build(feb.read('my_model.feb')), dict(verbose=True))
s.run()
```

## Which checks run without private data

The checks were written for a cervical-spine implant study. The study models are not in this repository.

{{CHECKS}}

## The verification harness

How a check becomes a claim, in five steps, and how a plan ends. See [harness/WORKFLOW.md](harness/WORKFLOW.md).

1. **Pre-register** the check: what is measured, the pass rule, and the predicted result, committed before the run.
2. **Run through `gpufe/verify/regrun.sh`**: it refuses a run when the registration is not committed, when the solver
   code differs from the commit, or when the run name was used before; it records the code state before and after.
   With `REGRUN_MIN_FREE_MIB` set, it also refuses while the card lacks free memory, and that refusal does not use up the name.
3. **Audit the conclusion** in a fixed seven-part form (claim, method, data, background, logic, scale, what cannot be
   claimed) before the result is stated anywhere.
4. **One status file** (`results/gpufe_verify/status.json`): `gpufe/verify/status.py --check` verifies that every passed
   item has a passing audit and that every record uses the generated count sentence.
5. **Scan before every push** (`harness/scan_gate.sh`): the push stops on any hit (server paths, e-mail addresses,
   names that must not appear).

Two additions that came from our own mistakes. `gpufe/verify/refine_check.py`, run on a pair of reports, exits non-zero when the
first increment of a refinement comparison is not refined (one of our development comparisons had missed an effect that sat only in the first
increment). A plan can be **closed** with open items only when every open item carries a written acceptance: `status.json` then carries
`closed`, `status.py --check` requires a dated acceptance text on every open item (it cannot tell whether the text is true),
and closing lifts no restriction. In our own closing the acceptances are general answers of the project lead that we read as
the recommended options; none of them names an item by its number.

## Repository layout

```
gpufe/                  solver core and the gate checks
gpufe/verify/           verification programs, run wrapper, provenance, status check
common/xplt.py          FEBio plot-file reader
docs/                   verification plan (English translation first, Chinese original below)
results/gpufe_verify/   status.json, generated VERIFICATION.md, gate reports, registered read-outs,
                        pre-registrations and conclusion audits (v2/; English translation first, Chinese original below)
harness/                workflow description and the push scan
EXPORT_MANIFEST.json    source commit, every file, every change made on export, files withheld
```

## What this first version leaves out

Some FEBio findings of the project are still under review. The programs and records that rest on them (the V20 item)
are withheld. One explanatory comment in `gpufe/solver.py` (the auto-penalty option `'febio'`) is shortened; the code
itself is unchanged, so the formula stays visible in the code.
`EXPORT_MANIFEST.json` lists every withheld file and every change made on export.

## License and citation

MIT (see [LICENSE](LICENSE)). If you use gpufe, please cite this repository ([CITATION.cff](CITATION.cff)) and FEBio:
Maas SA, Ellis BJ, Ateshian GA, Weiss JA. FEBio: Finite Elements for Biomechanics. J Biomech Eng 134(1), 2012.
