# Notes from the literature for plan items V6 (stop rule) and the stick / slip convergence problem

Retrieved 2026-12-14. Marks: [Q] short quotation from the page, [S] summary, [NV] not verified. Formulas are summaries (the
vendor pages show them as images). Development notes, not a result: read the sources again before a registration cites them.

## 1. Stop rule of the Newton iteration
- Abaqus/Standard. Largest residual r_max <= R_n x q~ and largest correction c_max <= C_n x largest increment. R_n [Q] "by
  default, it is 0.005"; C_n [Q] "the default value is 10-2". q~ = time average (over increments with a flux) of the spatial
  average of [Q] "the fluxes that the elements apply to their nodes and any externally defined fluxes"; it is not zero for a
  self-equilibrated press fit [S]. Zero-flux rule: where the average flux is <= 1e-5 x q~ the increment is accepted if
  r_max <= 1e-5 x q~, else if c_max <= 1e-3 x largest increment. After 9 iterations without quadratic convergence the residual
  tolerance becomes 0.02.
  https://docs.software.vt.edu/abaqusv2025/English/SIMACAEANLRefMap/simaanl-c-convergcriteria.htm
- ANSYS Mechanical APDL (CNVTOL, v18.2 pages). |R| <= TOLER x VALUE, L2 norm; TOLER [Q] "defaults to 0.005 (0.5%) for force and
  moment"; [Q] "VALUE defaults to the maximum of a program calculated reference or MINREF"; MINREF [Q] "Defaults to 0.01 for
  force, moment". Reference = norm of the applied forces and of the reactions [S]; force check only by default.
  https://www.mm.bme.hu/~gyebro/files/ans_help_v182/ans_cmd/Hlp_C_CNVTOL.html
  https://www.mm.bme.hu/~gyebro/files/ans_help_v182/ans_thry/thy_tool10.html
- FEBio. dtol 0.001, etol 0.01, rtol 0, min_residual 1e-20; [Q] "If the residual norm drops below this value, the solution is
  considered converged". The source (FEBioMech/FESolidSolver2.cpp, also in third_party/FEBio of the platform repository)
  uses SQUARED norms: normR1 = R.R; tests normR1 > Rtol normRi, normu > Dtol^2 normU, |u.R| > Etol |u0.R0|; normR1 < min_residual
  accepts ("No force acting on the system"). So min_residual 1e-4 is a residual norm of 0.01; the residual test is off by default.
  https://febiosoftware.github.io/febio-feature-manual/features/solid_solver_solid

## 2. Slow or oscillating convergence when nodes switch between stick and slip
- Abaqus converts contact status changes into residuals ("severe discontinuity iterations"); it iterates until [Q] "the severe
  discontinuities are sufficiently small" and the flux tolerances hold. The older rule (no status change allowed in the last
  iteration) [Q] "can cause convergence difficulties".
  https://docs.software.vt.edu/abaqusv2025/English/SIMACAEKEYRefMap/simakey-r-controls.htm
- Elastic slip (regularised Coulomb law). Abaqus: allowed elastic slip = 0.005 x characteristic contact surface length; [Q] "makes
  convergence of the solution more rapid at the expense of solution accuracy". ANSYS: SLTO = 1 % of the average contact length,
  tangential stiffness = FKT x mu x pressure / SLTO. For comparison: the stick range of gpufe and of the FEBio production deck is
  a few nanometres (results of V5).
  https://docs.software.vt.edu/abaqusv2025/English/SIMACAEITNRefMap/simaitn-c-friction.htm
  https://ansyshelp.ansys.com/public/views/secured/corp/v251/en/ans_ctec/Hlp_ctec_realkey.html
- Non-symmetric tangent for friction: Abaqus automatic for mu > 0.2; ANSYS NROPT,UNSYM; FEBio [Q] "the symmetric version does
  not converge as well". gpufe already uses the non-symmetric consistent tangent.
  https://febiosoftware.github.io/febio-feature-manual/features/solid_surfaceinteraction_sliding-elastic
- Augmented Lagrangian (Simo and Laursen 1992): https://doi.org/10.1016/0045-7949(92)90540-G
- Semi-smooth Newton / primal-dual active set (papers not read, DOIs only): https://doi.org/10.1137/S1052623401383558 ,
  https://doi.org/10.1137/060671061 , https://doi.org/10.1016/0045-7825(91)90022-X
- Line search: Abaqus off for the Newton method by default; FEBio lstol 0.9, 5 iterations. Benefit against stick / slip
  oscillation [NV]. Freezing the contact status for some iterations: no source found [NV]. Unloading of a press fit: nothing
  specific found [NV].

## 3. Increment size
- Abaqus: x0.25 on divergence; x0.5 when the predicted iterations exceed 16; next increment x0.75 above 10 iterations; x1.5 after
  two increments with [Q] "fewer than five iterations"; 5 cutbacks at most.
  https://docs.software.vt.edu/abaqusv2025/English/SIMACAEGSARefMap/simagsa-c-nlnautomatic.htm
- FEBio: default opt_iter 11 and max_retries 5 (the production deck sets 15 and 10); fewer iterations than opt_iter grow the step
  up to dtmax, more shrink it; a failed step is retried with dt - dt0 / (max_retries + 1). Source read in
  third_party/FEBio/FECore/FETimeStepController.cpp: scale = sqrt(opt_iter / iterations).
  https://febiosoftware.github.io/febio-feature-manual/features/core_timecontroller_default

## What this means for gpufe (development reading, 2026-12-14)
- An absolute 0.05 N floor has no counterpart in these codes; they scale the residual test with a reference force (0.5 %).
- The long search in the release step (about 20 iterations per increment) goes with a stick range of nanometres; the commercial
  codes regularise with an elastic slip of the order of micrometres (0.5 to 1 % of a contact element length).
- Candidates to test, none chosen: (a) a residual test relative to an average nodal force, with a zero-force rule; (b) growth of
  the increment by the iteration count, as in section 3.
