# Round 2 runbook: from a design idea to a read-out, on two solvers

Written 2026-12-23. Design of the round: `docs/ROUND2_ARCHITECTURE.md`. Frozen rules: `results/round2/prereg.json` and its amendments.
This file says which command does which step, what each step writes, and what is not built yet.
Updated 2026-12-28: section 7 (closing a round). Batch r1 ran from 2026-12-23 and was scored on 2026-12-26; sentences below that say round 1 has not started give the state of 2026-12-23.

Picture: a round is a production line with stations. A design enters as a description. Station by station it becomes
a mesh, an input deck, a solver run and a read-out record. Every station is a program. No station is a language model, except the
four roles that write ideas, cards and specifications. Program judges score what the roles write.

## 1. The line at a glance

| Station | Program | Input | Output |
|---|---|---|---|
| Configure the round | `ops/r2_round.py init <batch> --round N` | - | `work/round2/<batch>/config.json` (sets, heights, seeds, cues, models, material genes of grammar designs) |
| Arm A (estimator search) | `ops/r2_round.py arm-a <batch>` -> `ops/propose_round.py` | archive tables | `A/proposals.json` (4 designs x 2 heights + 2 replicates) |
| Arm R (random control) | `ops/r2_round.py arm-r <batch>` -> `ops/grammar_random.py`, `ops/geom_compile.py` | seed | `R/proposals.json`, 7 specifications that compile at both heights |
| Arm B (ideation chain) + audit lane | `ops/r2_round.py arm-b <batch>` -> `ops/r2_ideation.py` | role prompts | `B/ideas`, `B/tags`, `B/cap.json`, `B/cards` (hashed), `B/mentor`, `B/lot.json`, `B/audit.json`, `B/isolation.json`, `B/proposals.json` |
| One proposal file | `ops/r2_round.py merge <batch>` | the three files | `proposals_all.json` with the SHA-256 of every source |
| Case ids | `ops/r2_round.py ids <batch>` -> `ops/alloc_case_ids.py` | proposals | rows in `results/round2/case_ids.json` (p150 and up) |
| Design files | `ops/r2_round.py designs <batch>` -> `ops/r2_eval.py designs` | proposals + ids | `designs/<label>.design.json`, `designs.json` |
| Decks | `ops/r2_round.py build <batch>` -> platform `h63_new_design_runner.py build` / `build-tied` | design files | case folders with `case.feb`, checks R17 and h24 passed |
| Lanes (FEBio + cuDSS) | `ops/r2_round.py pump <batch> --go` -> platform `h63 launch` (prints) -> `ops/r2_start.sh` -> `ops/r2_lane.sh` | built cases | run folders; tied screening first, friction after it |
| The same decks on gpufe | `ops/r2_round.py gpufe <batch> --go` -> `ops/r2_gpufe_lane.sh` | window decks | gpufe run folders + case folders in `work/round2/<batch>/gpufe_cases/` |
| Read-out | `ops/r2_round.py read <batch>` -> `ops/r2_eval.py read` | finished windows | `results/round2/eval/<batch>/<case>_<window>_<backend>.json` |
| Program judges | `ops/r2_round.py score <batch>` -> `ops/r2_score.py` | designs, chain tables | `novelty.json`, `cards_scored.json`, `arms.json` |
| Process checks | `ops/r2_round.py check <batch>` | everything above | `checks.json` (proposal provenance, cards before start, isolation) |

`ops/r2_round.py status <batch>` prints where the round is. Every step has a marker file. A finished step is not run again.
After a stop (usage limit, restart) give the same command again.

## 2. The two solvers and the one contract

`python ops/r2_eval.py contract` prints the contract. Short form:

- The unit of exchange is a **window case folder**: `w_<window>/case.feb` (the whole deck) and the solver's output files
  `case.xplt`, `C3pot.txt`, `cage_nodes.txt`, `C4_endplate_nodes.txt`, `drive.txt`.
- **FEBio + cuDSS** (`ops/r2_lane.sh`): insertion run, checkpoint at t 3.5, window case built from the checkpoint, window run.
  It is the solver of record. Only its results go to the verdict chain.
- **gpufe** (`ops/r2_gpufe_lane.sh`): reads the same `case.feb`, solves from t 0 to the end, writes the same output files.
  `ops/r2_eval.py gpufe-case` lays its output out as a case folder. Restriction R04 holds: a gpufe result ranks nothing and gives no verdict.
- **One read-out program for both**: `ops/r2_eval.py read --backend febio_cudss | gpufe`. The two records have the same fields.
  A record says which solver made it and what it may be used for.

## 3. Rules the programs enforce

- A lane starts FEBio only after `wait_quota.sh` (32-core account quota). `ops/r2_start.sh` registers a placeholder in the shared scheduler.
- A lane takes a card that has no process and no owner, in the order 3, 5, 4, 1, 6. Cards 0 and 2 are never taken.
- One start per step. A step that was started and has no end record is marked interrupted and is not run again.
- The platform runner's `launch` only prints (PI 2026-12-11, item 43 U3). The round driver starts the printed lane command.
- A compiled mesh passes the launch gate by rebuild: family mesh by the current h12, then the stored specification by the current compiler, then array comparison.
- The naive and tagger processes run in empty folders outside both repositories. The isolation check reads their session logs. A process that used the web, a connector, a skill or a path outside its folder is dropped before the tag cap.
- A card is hashed and time-stamped when the senior writes it. `check` compares the stamp with the first start of the design and its twin.
- `score arms` reads the verdict chain's tables only. Nothing is claimed before 14 designs per arm.

## 4. Start of round 1 (not done yet)

```
python ops/r2_round.py init r1 --round 1
python ops/r2_round.py arm-a r1 && python ops/r2_round.py arm-r r1 && python ops/r2_round.py arm-b r1
python ops/r2_round.py merge r1 && python ops/r2_round.py ids r1 && python ops/r2_round.py designs r1
python ops/r2_round.py build r1
python ops/r2_round.py pump r1 --go          # repeat until every lane has ended
python ops/r2_round.py read r1 && python ops/r2_round.py score r1 && python ops/r2_round.py check r1
```

Before the first `pump --go`: commit the batch folder (cards and proposals must be on record before any run), and add the round's
sets to the verdict chain's set lists (`results/round2/chain_set_lines_prepared.txt`, 11 lines, prepared and not applied).

## 5. What is tested and how

| Part | Test | Result 2026-12-23 |
|---|---|---|
| Scorer | `python ops/r2_score.py selftest` | archive 149 designs / 101 meshes, frozen scale and novelty floor 0.9074 reproduced, card rule, Fisher numbers of amendment c |
| Ideation chain (program steps) | `python ops/r2_ideation.py selftest` (stand-in role program) | cap, replacements, card stamps, compile at two heights, lot, audit lane, isolation check with negative cases |
| Round driver | `python ops/r2_round.py selftest` (stand-in roles, private id table) | merge, ids, design files, lane order, novelty order, checks with negative cases |
| Lanes: insertion limit, cases that never started | `bash ops/r2_lane_selftest.sh` (stand-in programs and a stand-in solver in a throw-away tree) | insertion without a normal end at the limit -> not computable; insertion ended and in-folder windows still running at the limit -> stays computable; error end with an old checkpoint -> no window; a start refused by the case starter (preflight, no idle cores; friction and tied lane) -> NOT STARTED, not an outcome, run at the next lane start; nothing left running; a second lane start runs no ended step again. 14 checks (the 14th: the insertion step gets the class environment without the skip marker). The lane before amendment 2026-12-23b fails 4 of the first 9; the lane before 2026-12-23c fails 4 of the 13. Not covered: a real solver at the limit, a real refusal of the platform case starter |
| Real role command line | batch `sample_1223`: one naive process, one tagger process | both ran, session logs parsed, isolation clean |
| Three ideator kinds, real role programs (2026-12-25) | test batches `rehearsal_1225k`, `rehearsal_1225k2`: one ideator of each kind, three taggers, steps naive, tag, cap, isolation, kinds table | first batch: both medium-tier ideators asked an adviser model (a second, larger model): isolation 4 of 6 under the corrected rule, ideas not of their kind. Second batch, adviser switched off in the role command line: each process on the model of its tier, no service-side call, isolation 6 of 6, one idea a kind in the kinds table. Senior, mentor, compile and lot were not run with ideas of the new kinds |
| Launch gate for compiled meshes | platform `tests/property/test_x10_compiled_mesh_gate.py` | 6 tests with deliberately broken twins |
| Both solvers, one design | pre-registered I/O check `results/round2/R2IO_PREREGISTRATION.md` | first attempt: not joined (the read step was given the case folder, not the window folder; corrected, check added to the driver self-test). After the correction: partly joined. A family design (p901) and a compiled design (p913) reached the read-out records of both solvers with equal fields; each I/O step took 3.7 to 32.2 s (`results/round2/R2IO_timing.json`). A random grammar sample (p911) did not finish its insertion in FEBio. Audit: `results/round2/R2IO_CONCLUSION_AUDIT.md` |

## 6. Not built, or open

- Round 1 has not started. No round-2 case id is handed out.
- Tied screening of a compiled design: deck built and gated, never run. Retarget passes (split_b, split_c) are built by hand after the read-out.
- gpufe: tied decks of new designs diverge (verification items V5 / V6), so the gpufe lane takes friction windows only. It has no checkpoint reader, so each run starts at t 0.
- No small-step replacement class for the round-2 window set (open point U6). No 8-cycle stage for new designs.
- Replicate decks of arm A get their own case id. How a replicate is named in the read-out is open (U8).
- When the mentor's specification changes the mechanism tag, the idea leaves the draw. The return loop to the mentor is not automatic.
- The shared scheduler has no command to withdraw a queued placeholder. A lane that is stopped and started again leaves a second placeholder until it ends.
- An "empty" role process still loads the account's global instruction file, connectors and skills. The isolation check sees every tool call, not what the model was shown at start.
- A role process is of ONE tier. The role command line in `roles/role_runner.local.json` must hold the two items `--settings` and `{"advisorModel": ""}` as its LAST settings item (when the item is given twice the role command takes the last one); `ops/r2_ideation.py` refuses to start a role process otherwise. Reason (found in the rehearsal of 2026-12-25): an account setting gives every session an adviser model, which is a second and larger model, and a nested role process inherits the setting. In that rehearsal both medium-tier ideators asked the adviser twice, so their ideas were not the work of one tier, and each cost 7 to 9 times as much (1.20 and 1.35 USD against 0.16 and 0.15 USD for the same two kinds in the second rehearsal). The isolation step now fails a session whose log holds a service-side tool call or a second paid model (the small helper model of the role program is exempt). The same two tests are run on the logs of the senior and the mentor (rows `one_tier_rows` of `B/isolation.json`); those two roles are not isolated, so their own web searches and repository reads are not violations. The switch was tested at the medium and the large tier: with the empty string the adviser is not among the tools of the process; a null value does not remove it. The 44 session logs of batch r1 and the 14 of `rehearsal_1223` hold no such call. The account setting itself is not changed. Registered before any round-2 batch: `results/round2/prereg_amendment_2026-12-25d.json`.
- The material genes of grammar designs (arms B, R, audit lane) are the archive medians (signed by the PI 2026-12-23).
- A batch configuration and every record of a role process carry the tier label of the role's model (small, medium, large), not a model name. The model name of a tier is in the local file `roles/role_runner.local.json`, which is not tracked.
- An insertion has a time limit of 120 minutes (`R2_INS_CAP_S`, `ops/r2_cap_run.sh`; PI 2026-12-23; amendments `results/round2/prereg_amendment_2026-12-23a.json` and, corrected, `…2026-12-23b.json`). The limit times the insertion only. The lane step that runs the insertion also runs two windows inside the insertion folder afterwards (platform `h31_split_run.py`; no round-2 program reads them). At the limit the step is stopped and the insertion's own log decides: no normal end -> the case is "not computable (insertion, time limit)", no window is built, the design stays in the denominator of its arm; normal end -> only those two windows were stopped, the case stays computable and its two friction windows are built from the checkpoint. Reason for a limit: the random grammar sample io_R01 (a ring one line wide with a soft bottom layer) reached t 2.406 of 3.5 in 26 minutes. Measured insertions: 580 s and 660 s in the two tests of the I/O check; 2999 to 4054 s for four archive designs under a full account (study F13FRIC), so 120 minutes is 1.8 times the slowest of those. The first amendment gave whole-step times (37 and 53 min) as insertion times; an audit found it (D-20261223-41). Tied screening runs have no time limit.
- A window is built only after a NORMAL end of the insertion (end line of the insertion log). A checkpoint file alone is no proof: the solver writes it at the end of every step, so a stalled or failed insertion leaves one too.
- A case that never started is not an outcome of the design (amendment `results/round2/prereg_amendment_2026-12-23c.json`; audit finding D-20261223-66). The platform case starter makes the run folder before it can refuse a start (failed preflight, no idle cores), so "started" means: the run folder holds `started_at`. After a refused start the lane prints NOT STARTED, lists the case in `<first set>_r2_not_started.txt`, removes the folder of the refused start (only when it holds copies of the inputs and nothing else), and its next start tries the case again. `r2_round.py score` refuses while a case of the batch has a deck and no run to an end (`work/round2/<batch>/run_gaps.json`; `status` prints the count). A case that was started and has no end record (interrupted) is not started again; how it is scored needs a recorded decision of the PI when it happens.
- The two windows inside the insertion folder are to be skipped (PI 2026-12-23, pending item 89 (b); amendment `results/round2/prereg_amendment_2026-12-23e.json`). Two changes are needed. The lane's half is in: `ops/r2_lane.sh` does not hand the marker name `BIOCAGE_WINDOWS_BY_RESTART` to the insertion step. The other half is NOT made yet: the platform main line adds that marker to `restart_env` of the class `pilot_mu03_r2G` after its running lanes have ended. Until then the step runs as before. After it the round-2 insertion class is `pilot_mu03G` plus one marker, no longer an exact copy, and the first round-2 insertion is this lane's first run on the path without in-folder windows.
- `r2_round.py status` and `pump` know a fourth lane state, `partly`: one case of a design never started and another has run. The platform runner then refuses the design (one start per case), so the driver cannot start that lane again; `pump` prints the lane command for a start by hand. The score stays refused until the case has run. `r2_score.py cards` and `arms` refuse on such a gap too. A tied first stage that ended normally without a second-stage deck is a gap as well.
- Who closes a case with no run to an end (amendment `results/round2/prereg_amendment_2026-12-23f.json`; audit finding D-20261223-88). Every state `run_gaps` can give has one who closes it (table `GAP_STATES` in the program). (1) Lane: never started, tied split deck not built, window case not built, window never started = the next start of the lane of that design. `pump` starts that lane itself only for a design with no started case; in every other case it prints the lane command for a start by hand (put the card number in place of `<GPU>`) and starts nothing. (2) Build: the first-stage deck is missing (new state `first-stage deck missing`) = the build step of that design again (remove `markers/build_<design>.json` by hand first). (3) Decision: started and no end record = running or interrupted; an interrupted case is not rerun and needs a recorded decision before the score. The four lane states (todo / running / ended / partly) read the first stage only and keep their meaning; what a lane has left in its second stage comes from `run_gaps` (function `lane_rest`), so `pump`, `status` and the score guard read one list. `status` prints one more line, "lanes for a start by hand". Not tested: the printed command on a real design.
- The autopilot (PI 2026-12-24 「做到直接結束（放入harness）」; `ops/r2_autopilot.py`). From "design files written" to "every lane has ended, gaps listed" one program goes on without a session: `bash ops/r2_start.sh r2ap_<batch> 2 febio python ops/r2_autopilot.py <batch>` (tmux session plus a 2-thread placeholder). It starts nothing by a rule of its own; it calls `r2_round.py build`, `refresh` and `pump` and carries the checks that were made by hand. Stages, each with a done-marker `markers/ap_<stage>.done` (a stopped autopilot can be started again and repeats no finished stage): (1) wait for the marker `BIOCAGE_WINDOWS_BY_RESTART` in both round-2 friction classes; (2) build, with a check of the first friction design as soon as it is built (current h24 preflight, the marker inside `case.json`) and of every friction case at the end; (3) wait for `markers/audit_ok.json`, the audit result, which only the session writes; (4) one tick every 150 s, at most one lane per tick, only when the placeholder of the lane before shows as alive in `gpusched status`, when 32 minus the reserved threads covers the lane, and when the first lane of that kind has shown a real start. It writes one line per event to `work/round2/<batch>/autopilot/events.log`. ALERT and go on: a lane left for a start by hand (the autopilot never starts one), an interrupted case, a design that stays NOT READY. ALERT and STOP: the first design fails its check, a started lane shows no placeholder, a lane start fails, the first lane of a kind ends with no started case, an insertion ended normally without `windows_skipped.json` (the skip of the windows inside the insertion folder did not work), the scheduler status cannot be read. It ends with the line DONE and `autopilot/final_gaps.json`. To stop it: `touch work/round2/<batch>/autopilot/STOP` (lanes that run go on). Look before a start: `python ops/r2_autopilot.py <batch> --plan`. After the build stage `--plan` asks the driver for its plan, and that call rewrites the untracked record `work/round2/<batch>/pump_last.json`; it writes no other file and starts nothing. Reading the lane log: a tied first-stage run (set `r2_tied_prerun`) that ends with a FEBio error after the flexion peak (t 4.0) is the usual end of this moment-driven run (first round: 10 of 106 ended normally; platform smoke run 2026-12-12: both ended at t 4.70). The lane then builds the second stage from it: a window that the first stage reached takes its amplitude from that run, the other windows take the first-round fallback amplitude (the build report lists them under `windows_on_fallback`). After the autopilot's DONE line: `python ops/r2_tied_table.py <batch>` (read-only; one row per tied case; exit 1 when a first-stage run that ended and left `C3pot.txt` has no second-stage deck or no second-stage end record, a case the gap list of the driver does not list yet). Then the retarget passes of the tied screening (pending item 43 U4; amendment `results/round2/prereg_amendment_2026-12-25a.json`): `bash ops/r2_start.sh r2rt_<batch> 2 febio "cd <this repository> && python ops/r2_retarget.py <batch> >> work/round2/<batch>/retarget_stdout.log 2>&1"`. One program without a session: it lists the cases with a window short of the target moment, builds them in `r2_tied_split_b` (then `_c`) with the first-round retarget rule, and runs one lane per design under the same rules as the autopilot (placeholder, 32 threads, a card with no process and no owner, one start per case). Events in `work/round2/<batch>/retarget/events.log`, last line DONE; `touch work/round2/<batch>/retarget/STOP` stops new starts. Look first: `python ops/r2_retarget.py <batch> --plan`. Stand-in test: `python ops/r2_retarget.py selftest` (6 checks). The read stage (set-list lines, chain, read, score, check) comes after its DONE line. The verdict chain of a batch is run in a mirror, not in the live tree (amendment `results/round2/prereg_amendment_2026-12-25b.json`): `python ops/r2_chain_mirror.py <batch> build` (copy of the chain programs and tables beside the repository, the round-2 sets added to the copy by a recorded patch), `run [workers]` (queue it as a CPU job of the shared scheduler; it can be run again after more runs have ended), `diff` (every difference for designs outside the batch, with its cause; an unexplained one stops the score), `score` (runs `r2_round.py score` on the mirror tables and copies its output files into the batch folder). The live result tables and the live chain programs are not changed; merging round 2 into them is a decision of the PI and the main line. Order after the retarget DONE line: `run`, `diff`, `python ops/r2_round.py read <batch>`, `score`, `python ops/r2_round.py check <batch>`. That order is carried out by one more program without a session (amendment `results/round2/prereg_amendment_2026-12-25c.json`): `tmux new-session -d -s r2fin_<batch> "cd <this repository> && python ops/r2_finish.py <batch> >> work/round2/<batch>/finish_stdout.log 2>&1"`. It queues the read of the friction windows once (a CPU job; nothing waits for it), waits for the retarget program's `final.json`, queues the mirror run with `diff` and `marks` as one CPU job of the shared scheduler, and takes the score and the process checks. Two things hold it back on purpose. (1) The gate file `work/round2/<batch>/finish/AUDIT_OK`: no score before it exists; write it (one line: audit file, date) after the narrow audit of the read programs has been read and every item not met is corrected. (2) The wait rule: the retarget passes wait for a card with no process and no owner and can wait for a long time; when the time `t1` of the amendment passes with no end of the passes, one PROVISIONAL score is taken and stored apart (`work/round2/<batch>/score_provisional/`, tables under `results/round2/chain_<batch>/provisional/`), with marks per case and window (`results/round2/chain_<batch>/tied_marks.json`: pass the value comes from, target reached or not, card "not settled"); the final score follows when the passes end before `t2`. Events in `work/round2/<batch>/finish/events.log`, last line DONE; an ALERT with STOP means a step failed or `diff` did not pass (no score is taken). Look first: `python ops/r2_finish.py <batch> --plan`. Test of its decisions: `python ops/r2_finish.py selftest` (21 checks). It writes no report: the conclusion audit and the report need a session. Mirror notes: one user of the mirror at a time (run, diff, marks and score wait for a lock; a rehearsal job steps aside once a real chain job is queued); `diff` passes a design outside the batch only when every differing field is a rank over all designs (`shear_rank`) or an `hp_` column that the batch added, and it lists the header record of each table when that differs. A table that is missing in the mirror stops the check. The top-level content of a table beside its per-design records is compared too: a key may differ by rows of the batch, by the designs that share a design signature with the batch, or, for the keys named in the program (`ALL_DESIGNS_KEYS`: counts, statistics over all designs and one list cut by such a statistic), in any way; these are listed with the outside designs that enter or leave. Any other difference stops the score. The difference list carries the version of the check, and `score` refuses a list of another version (amendment `results/round2/prereg_amendment_2026-12-25e.json`; `python ops/r2_chain_mirror.py selftest`, 15 checks, seven of them the whole check on stand-in tables); an end of the retarget passes after `t2` gives no final score; `diff` is refused unless a `run` has ended and the mirror tables are the ones it left; a run that stopped leaves no done file; to add a patch line, remove the mirror folder by hand and `build` again (the patch has ten lines: nine set lines and one line that skips a friction window whose shear read method wrote no file, which happens for a cage of one material). Test on stand-ins: `python ops/r2_autopilot.py selftest` (9 checks, `results/round2/autopilot_selftest.json`). Not in the autopilot: the set-list lines, the verdict chain, `read`, `score`, `check`, the conclusion audit, the gpufe lane (the registration asks no gpufe pass per round). Not tested: the autopilot on real lanes before round 1 itself.
- Ideator kinds (PI 2026-12-23, pending item 87; amendment `results/round2/prereg_amendment_2026-12-23d.json`). Round 1 had one kind of ideator and 13 of its 18 ideas got one mechanism tag. From round 2 on a batch asks 15 ideas, 5 of each of three kinds that take turns: `lay_medium` (the ideator of round 1), `lay_large` (same task text, large model), `lay_medium_no_slope` (`roles/prompts/naive_no_slope.md`: the task text without the sentence on the wedge shape of the disc space and with a ban on fixation by the slope of the endplate hollow). The cap, the lot and the comparison of arm B against arm R are unchanged. `B/ideator_kinds.json` gives a table per kind; it is descriptive, no comparison between kinds is registered. The same amendment records that the PI decided the 120-minute limit on the corrected numbers. `r2_round.py init` writes the kinds and `n_naive` 15 into the configuration of a batch of round 2 or later.
- The four sets of a round (`pilot_mu03_r2G`, `pilot_mu03_r2GrN`, `r2_tied_prerun`, `r2_tied_split`) have their settings classes in the platform's `human_study/current_settings.json` (registered 2026-12-11; the two friction classes are exact copies of `pilot_mu03G` and `pilot_mu03GrN`, checked 2026-12-23). The set-list lines of the read-out programs are prepared and not applied (`results/round2/chain_set_lines_prepared.txt`): they are needed before `read` and `score`, not before a run.
- The read step of the driver was run on three real windows after its correction (p913 extension; p901 extension and flexion as development reads). `pump --go`, `gpufe --go` and `score` have run on stand-in data only.

## 7. Closing a round: what the next round learns (added 2026-12-28)

Picture: a class keeps one notebook. After every exam a clerk writes down which answers were tried, which were marked
wrong, and which chapters nobody opened. The clerk is a program. It copies facts from files and has no opinion. The next
teacher (the mentor) reads the whole notebook. One student in four gets ONE line of it. The other three get nothing, so the
round still shows what an unprompted student thinks of.

| Step | Command | Writes |
|---|---|---|
| Design rules again (CPU job) | `python ops/principles.py <date>` | `results/principles/features_<date>.json`, `docs/DESIGN_PRINCIPLES.md` |
| Lessons table of scored batches | `python ops/r2_learn.py lessons <name> --batches <b1> [<b2> ...]` | `results/round2/learn/<name>/lessons.json`, `lessons.md` (the mentor's page), `lines.json` (one line per fact) |
| The same after a score, with no session | `python ops/r2_learn.py after-score <batch>` | tables `<batch>_provisional` and `<batch>_final` |
| The next batch takes one table | `python ops/r2_learn.py take <batch> <name>` (before its first ideator) | `work/round2/<batch>/learn/lessons_taken.json` (paths, SHA-256, order of the lines) |
| Idea chain with no session | `tmux new -d -s r2chain_<batch> "bash ops/r2_idea_chain.sh <batch> <name>"` | `learn/chain_events.log`, files of arm B, `learn/chain_yield.json` |
| Count per step | `python ops/r2_learn.py yield <batch>` | `learn/chain_yield.json` (ideas, tags, cards, specifications, lot, per ideator kind) |

Order for a new round: design rules, lessons table, `ops/r2_round.py init <batch> --round N`, the idea chain script (it
takes the table first), arms A and R, then `merge` and the stations of section 1.

Rules the programs enforce (amendments `results/round2/prereg_amendment_2026-12-28a.json` to `-28h`; `-28f`, `-28g` and `-28h` are corrections after the layer-B audit 2026-12-28b):

- Code sets the sentence patterns, the choice of the lessons and their order. Two parts of a lesson come from language models: a line on a refuted or confirmed card quotes one mechanism sentence that the ideator of that idea wrote, and the lines on untried and crowded mechanisms rest on the tags the tagger gave.
- A batch without a score marker gives process facts only (tags, cap, rejections, compiler refusals). Its result files are not opened.
- A card gives a lesson line only when its difference is decided. A value marked as a lower bound in the required-friction table can leave the sign open. Such a card is listed as not decided and gives no line.
- A table is written once. A batch takes one table, once, before its first ideator. The ideation program checks the SHA-256 at every start.
- A test table cannot be taken by a real batch. A batch cannot take a table made from itself.
- Who sees a lesson: the mentor (the page) and the ideator kind `lay_medium_one_lesson` (one line per idea, order fixed by the seed). The three other ideator kinds and the tagger are given none. The senior must see none; this is guarded by checks and not guaranteed (see the point on the senior below).
- An idea of the informed kind that repeats its clue (word list `CLUE_WORDS`) leaves the round before the cap. The isolation step fails a senior whose tool input names a lessons or score file. The mentor step lists rejections that cite an earlier result (mentor rule 2 forbids that reason).
- From the batch after r1 the score program counts a design near a design of an earlier round as not new, and scores a card that rests on a lower bound as inconclusive.
- The senior and earlier results (amendments 2026-12-28e, 2026-12-28f, 2026-12-28g and 2026-12-28h). The first rehearsal found that its senior had been shown results of batch r1: the count of card outcomes stood in a commit subject, and a role process that starts inside a repository is given the five newest commit subjects at its start (outside its session log); it also printed the text of amendments that hold facts of round-1 runs (by the check of today: six closed amendments). Three guards follow. (1) The last settings item of the role command line must be `{"advisorModel": "", "includeGitInstructions": false}`; the program refuses another one. (2) The senior's start text names the pages closed to it: every amendment dated after the first round-2 case id was given out (2026-12-23 20:34; the start text lists the open ones by name), the ideator records (`.meta.json`), the audit page of a round, `results/round2/learn/`, rehearsal summaries, the score files of a batch, and the round-2 rows of the friction-demand table (it uses the copy from before the pre-registration, commit `104597a`). (3) When the senior ends, its session log is read: a tool input that names a closed page, and a tool result that holds text of a closed page, a table row of a round-2 case of another batch, or both numbers of an earlier card. A finding does not stop the batch; the isolation step is not passed, `B/senior.process.json` lists the findings, and every lessons page made from that batch says so. Limits: a result told in other words is not caught, nor values printed without names, nor a card name and its outcome on two lines, nor the lesson fields printed in another form than a file holds them, nor a text changed letter by letter, nor a case id beside a class of fewer than six letters outside a table row (the class PASS; no round-2 case has it on 2026-12-30), nor a card name and its outcome more than 40 characters apart, nor a case id and its class on two lines, nor a closed page printed in short lines with a line number in front of each or with pieces left out (for example only the second half of every 48 characters), nor a result that stands in a page the senior may read; the senior still works inside the repository. The checks are a net that marks a batch, not a proof of blindness. State on 2026-12-28: both rehearsals' seniors met facts of round-1 runs (the second through the amendments of 2026-12-25, which amendment 2026-12-28e had left open; found by the layer-B audit 2026-12-28b; they are on the closed list since amendment 2026-12-28f); the first senior saw the count of card outcomes and that no design had passed, the second saw neither; in neither rehearsal was an outcome linked to an idea or a mechanism. A folder of its own for the senior, holding only what it may read, is not built (platform pending item 110).
- The cue list has 28 entries. The ideation step refuses before the first ideator when the ideas and replacements of a configuration need more cues than it holds (20 ideas and 4 replacements need 24).
- The lessons page lists, for every card, the screening set of the design and of its twin, and counts the cards per tag a second time with lower bounds respected. A batch takes a table made under the rule in force when it is configured (`take` refuses another one); today that is `results/round2/learn/r1_f`. A card that predicted another direction than "lower" gives no lesson line. A batch with its final score is never scored again (the score step and the three score functions refuse). A table of the arms over several batches has no place to be written yet (the score program refuses it when its first-named batch has its final score). Not enforced by a program, a rule of amendment 2026-12-28h for this line: no comparison of arms over batches is computed or reported before that place is built and registered.

Limits:

- The quick estimator does not learn from grammar designs. They have no gene vector, so the estimator leaves them out (r1: all 26 cases of arms R and B). Results of the idea chain reach the next round through the lessons table only.
- The design rules are correlations inside a family at the same height. They are hypotheses.
- A card outcome rests on one pair from tied screening at the loosened height.
- The word lists catch a clue that is repeated with a listed word. A result told in other words is not caught.
- No role that proposes new design parameters from results exists yet (architecture part C6). The rules come from `ops/principles.py` only.
- One round gives 5 ideas per kind. No effect of a lesson can be claimed from it.

## 8. Ideas-only test: the ideator with one lesson line against the ideator without (added 2026-12-30)

Picture: two pupils get the same exam sheet and the same hint word. One of them also gets one line from last year's marked
papers. A clerk who is not told who is who files every answer under a method name. The program counts how often each pupil
lands under the method that was already overused.

Why: PI 2026-12-30, a comparison of an ideator that knows earlier model results with one that does not. Registered in
`results/round2/prereg_amendment_2026-12-30a.json` before the batch is configured.

| Step | Command | Writes |
|---|---|---|
| Configure the test batch | `python ops/r2_kind_pair.py init <batch>` (refuses when the amendment is not committed as it stands) | `work/round2/<batch>/config.json` (test batch, 22 pairs, one cue a pair) |
| Run with no session | `tmux new -d -s r2pair_<batch> "python ops/r2_kind_pair.py run <batch> r1_f"` | ideas, tags, `B/isolation.json`, `kind_pair/read.json` |
| The read alone | `python ops/r2_kind_pair.py read <batch>` | `kind_pair/read.json`, written once |

- The two kinds are `lay_medium` and `lay_medium_one_lesson`. They differ in the lesson lines of the task text only. The two ideas of a pair get the same cue. Pair k gets line k of the table; every line is used once.
- Only ideators and taggers run. No senior, no mentor, no design, no solver run. Reason: the mentor reads the whole lessons page for every idea, so after the mentor a design from an ignorant idea is not ignorant.
- One measure is tested: an idea counts when its mechanism tag is not a crowded tag of the table. Test: exact sign test on the pairs that differ, one-sided, 5 %. With fewer than 5 differing pairs the test cannot reach 5 %.
- The other counts in the read (distinct tags, untried tags, per line type) are descriptive. No test, no claim.
- The read says what is proposed. It never says that a design is better: nothing is built.
- The informed kind sees ONE line. Of the 22 lines of table `r1_f`, 15 rest on earlier model runs (1 card of batch r1, 14 archive rules) and 7 on counts of what earlier ideators proposed. A kind that sees the whole table is not built.
- The batch is a test batch. Its ideas enter no real batch. Arm B of a real batch is not changed.

## 9. Rehearsal of three ideation paths: told nothing, "since this, why not that", world model (added 2026-12-30)

Registration: `results/round2/prereg_amendment_2026-12-30b.json`. Program: `ops/r2_kind_paths.py`.

Picture: three pupils, one exam sheet, one hint word. The first works from the sheet alone. The second also gets one line from last year's marked papers and must write "since this, why not that". The third gets the whole file of marked papers and his own notebook of last week. He rewrites the notebook, answers from one page of it, and names the test that would show that page wrong. Nobody sees a neighbour's desk.

| Kind | Task text | What it gets | What it must write |
|---|---|---|---|
| `lay_medium` | `roles/prompts/naive.md` | the task and the cue | an idea |
| `bold_why_not` | `roles/prompts/naive_bold.md` | one lesson line, chosen by code | an idea, and the sentence 「既然…，為何不大膽試試…？」 in its own field |
| `world_model` | `roles/prompts/naive_world.md` | two files in its folder: every lesson line (`results.txt`) and the concept file of its own kind from the idea before (`world_model.json`) | the revised concept file (each concept cites line numbers), an idea from one concept, an experiment that could prove that concept wrong |

| Step | Command |
|---|---|
| Configure (refused when the registration is not committed as it stands) | `python ops/r2_kind_paths.py init <batch> [<rows> [<first cue>]]` |
| Run without a session | `tmux new -d -s r2path_<batch> "python ops/r2_kind_paths.py run <batch> r1_f"` |
| Read (written once) | `python ops/r2_kind_paths.py read <batch>` |
| Self-test on stand-ins | `python ops/r2_kind_paths.py selftest` |

- The three kinds share the task, the rules S1-S10, the answer fields of round 1, the model tier and, inside a row, the cue. They differ in the path only.
- The world-model kind runs one process after the other: its concept file goes on. The other kinds run beside it. At most 3 role processes are alive.
- Code keeps the sentence, the concept file and the experiment out of the idea file that the tagger reads.
- The read checks three things: every process isolated (the isolation rule of `ops/r2_ideation.py`); the paths differ by construction (what each task text held, what was in each folder at the start, what was passed on); every idea of a new kind follows its form. All three: "confirmed". Otherwise "not confirmed", with the part that failed.
- No test. The tags per kind and per row are a description. The read never says that a path gives better or more varied ideas.
- "Verify" and "again and again" are not shown: an experiment is written and not run, and the concept file meets no new result between two ideas. Both need the closing step of a real round.
- The two new task texts also ask that helper files stay in the own folder (amendment 2026-12-30c). In the first batch two world-model processes had put a helper script into the shared temporary folder and removed it. The sentence asks; it is not a wall. Isolation is read from the session logs after the fact.
- The two new kinds are not in `IDEATOR_KINDS`. A real batch does not get them. That needs an amendment and the PI.

---

# 第二輪操作手冊：一個設計點子怎麼走到讀數，兩種求解器都走得通

寫於 2026-12-23。這一輪的設計在 `docs/ROUND2_ARCHITECTURE.md`。凍結的規則在 `results/round2/prereg.json` 與它的修訂。
本檔說明每一步由哪個指令做、每一步寫出什麼、哪些還沒做。
2026-12-28 更新：新增第 7 節（一輪結束之後）。批次 r1 從 2026-12-23 開始跑，2026-12-26 計分；下文寫「第一輪還沒開始」的句子是 2026-12-23 的狀態。

比喻：一輪就像一條有工作站的生產線。設計以一段描述進來，一站一站變成網格、輸入檔、求解器運算、讀數紀錄。
每一站都是程式。只有寫點子、實驗卡、規格的四個角色是語言模型。角色寫的東西由程式裁判計分。

## 1. 整條線一覽

| 工作站 | 程式 | 輸入 | 輸出 |
|---|---|---|---|
| 設定這一輪 | `ops/r2_round.py init <批次> --round N` | - | `work/round2/<批次>/config.json`（集合、高度、亂數種子、聯想提示、模型、文法設計的材料基因） |
| A 臂（估計器搜尋） | `ops/r2_round.py arm-a <批次>` -> `ops/propose_round.py` | 檔案庫的表 | `A/proposals.json`（4 個設計 x 2 個高度 + 2 個重複） |
| R 臂（隨機對照） | `ops/r2_round.py arm-r <批次>` -> `ops/grammar_random.py`、`ops/geom_compile.py` | 種子 | `R/proposals.json`，7 份在兩個高度都編譯得過的規格 |
| B 臂（點子鏈）與稽核道 | `ops/r2_round.py arm-b <批次>` -> `ops/r2_ideation.py` | 角色提示 | `B/ideas`、`B/tags`、`B/cap.json`、`B/cards`（有雜湊）、`B/mentor`、`B/lot.json`、`B/audit.json`、`B/isolation.json`、`B/proposals.json` |
| 合成一份提案檔 | `ops/r2_round.py merge <批次>` | 三份提案檔 | `proposals_all.json`，記下每個來源檔的 SHA-256 |
| 案例編號 | `ops/r2_round.py ids <批次>` -> `ops/alloc_case_ids.py` | 提案 | `results/round2/case_ids.json` 的列（p150 起） |
| 設計檔 | `ops/r2_round.py designs <批次>` -> `ops/r2_eval.py designs` | 提案 + 編號 | `designs/<標籤>.design.json`、`designs.json` |
| 輸入檔 | `ops/r2_round.py build <批次>` -> 平台 `h63_new_design_runner.py build`／`build-tied` | 設計檔 | 案例資料夾與 `case.feb`，R17 與 h24 兩個檢查通過 |
| 跑道（FEBio + cuDSS） | `ops/r2_round.py pump <批次> --go` -> 平台 `h63 launch`（只印）-> `ops/r2_start.sh` -> `ops/r2_lane.sh` | 建好的案例 | 運算資料夾；先黏死篩選，再摩擦 |
| 同一批輸入檔交給 gpufe | `ops/r2_round.py gpufe <批次> --go` -> `ops/r2_gpufe_lane.sh` | 窗口輸入檔 | gpufe 運算資料夾，以及 `work/round2/<批次>/gpufe_cases/` 的案例資料夾 |
| 讀數 | `ops/r2_round.py read <批次>` -> `ops/r2_eval.py read` | 跑完的窗口 | `results/round2/eval/<批次>/<案例>_<窗口>_<求解器>.json` |
| 程式裁判 | `ops/r2_round.py score <批次>` -> `ops/r2_score.py` | 設計、判定鏈的表 | `novelty.json`、`cards_scored.json`、`arms.json` |
| 流程檢查 | `ops/r2_round.py check <批次>` | 以上全部 | `checks.json`（提案來源、實驗卡先於起跑、隔離） |

`ops/r2_round.py status <批次>` 印出這一輪走到哪裡。每一步都有標記檔。做完的步驟不會再做一次。
中斷之後（用量上限、重開機）再下同一個指令即可。

## 2. 兩種求解器，一份合約

`python ops/r2_eval.py contract` 會印出合約。簡短版：

- 交換的單位是一個**窗口案例資料夾**：`w_<窗口>/case.feb`（完整輸入檔）加上求解器的輸出檔
  `case.xplt`、`C3pot.txt`、`cage_nodes.txt`、`C4_endplate_nodes.txt`、`drive.txt`。
- **FEBio + cuDSS**（`ops/r2_lane.sh`）：置入運算，在 t 3.5 存檔，由存檔建窗口案例，再跑窗口。
  它是正式的求解器。只有它的結果進判定鏈。
- **gpufe**（`ops/r2_gpufe_lane.sh`）：讀同一份 `case.feb`，從 t 0 算到結束，寫出同樣的輸出檔。
  `ops/r2_eval.py gpufe-case` 把它的輸出排成案例資料夾。限制 R04 維持：gpufe 的結果不排名、不判定。
- **兩邊用同一支讀數程式**：`ops/r2_eval.py read --backend febio_cudss | gpufe`。兩份紀錄的欄位相同。
  紀錄裡寫明是哪個求解器算的、可以拿來做什麼。

## 3. 程式會執行的規則

- 跑道要先過 `wait_quota.sh`（帳號 32 核上限）才啟動 FEBio。`ops/r2_start.sh` 會在共用排程器登記一筆佔位。
- 跑道只拿沒有程式、也沒有主人的卡，順序 3、5、4、1、6。卡 0 與卡 2 不用。
- 每一步只啟動一次。啟動過而沒有結束紀錄的步驟會標成中斷，不再重跑。
- 平台執行器的 `launch` 只印指令（PI 2026-12-11，第 43 題 U3）。由這一輪的驅動程式去啟動印出來的那一行跑道指令。
- 編譯網格用重建來過發射關卡：先用現在的 h12 建家族網格，再用現在的編譯器重編存下來的規格，最後比對陣列。
- naive 與 tagger 的程序在兩個 repo 之外的空資料夾裡跑。隔離檢查讀它們的對話紀錄。用了網路、連接器、技能，或碰了自己資料夾以外路徑的程序，在標籤上限之前就被剔除。
- 實驗卡在 senior 寫完時就算雜湊、蓋時間。`check` 會拿這個時間和設計與對照組的第一次啟動時間相比。
- `score arms` 只讀判定鏈的表。每臂累積到 14 個設計之前不做任何宣稱。

## 4. 啟動第一輪（還沒做）

```
python ops/r2_round.py init r1 --round 1
python ops/r2_round.py arm-a r1 && python ops/r2_round.py arm-r r1 && python ops/r2_round.py arm-b r1
python ops/r2_round.py merge r1 && python ops/r2_round.py ids r1 && python ops/r2_round.py designs r1
python ops/r2_round.py build r1
python ops/r2_round.py pump r1 --go          # 重複下，直到每條跑道都結束
python ops/r2_round.py read r1 && python ops/r2_round.py score r1 && python ops/r2_round.py check r1
```

第一次 `pump --go` 之前：先把批次資料夾 commit（實驗卡與提案必須在任何運算之前留下紀錄），並把這一輪的集合加進判定鏈的
集合清單（`results/round2/chain_set_lines_prepared.txt`，11 行，已備妥、尚未套用）。

## 5. 測了什麼、怎麼測

| 部分 | 測試 | 2026-12-23 的結果 |
|---|---|---|
| 計分程式 | `python ops/r2_score.py selftest` | 檔案庫 149 個設計／101 個網格，凍結的尺度與新穎門檻 0.9074 重現，實驗卡規則，修訂 c 的 Fisher 數字 |
| 點子鏈（程式步驟） | `python ops/r2_ideation.py selftest`（替身角色程式） | 上限、補件、實驗卡蓋章、兩個高度編譯、抽籤、稽核道、隔離檢查與反例 |
| 驅動程式 | `python ops/r2_round.py selftest`（替身角色、私用編號表） | 合併、編號、設計檔、跑道順序、新穎順序、流程檢查與反例 |
| 跑道：置入時間上限、沒有起跑的案例 | `bash ops/r2_lane_selftest.sh`（替身程式與替身求解器，用完即丟的資料夾） | 到上限時置入沒有正常結束 → 算不出；置入已結束、資料夾內的窗口還在跑 → 仍算得出；錯誤結束但留有舊存檔 → 不建窗口；案例啟動程式拒絕啟動（預檢不過、沒有閒置核心；摩擦跑道與黏死跑道）→ NOT STARTED，不算設計的結果，下一次啟動跑道時再跑；停掉之後沒有殘留的行程；跑道第二次啟動不重跑已結束的步驟。共 14 項（第 14 項：置入步驟拿到類別的環境變數，但不含省略窗口的記號）。修訂 2026-12-23b 之前的跑道在前 9 項裡有 4 項不過；修訂 2026-12-23c 之前的跑道在 13 項裡有 4 項不過。沒有涵蓋：真的求解器跑到上限、平台案例啟動程式真的拒絕 |
| 真實的角色指令列 | 批次 `sample_1223`：一個 naive 程序、一個 tagger 程序 | 都跑完，對話紀錄讀得懂，隔離乾淨 |
| 三種發想者，真實角色程式（2026-12-25） | 測試批次 `rehearsal_1225k`、`rehearsal_1225k2`：每種發想者一個、三個 tagger，步驟為 naive、tag、cap、isolation、種類表 | 第一批：兩個中等級發想者都問了顧問模型（第二個、更大的模型）：照更正後的規則隔離 6 個過 4 個，點子不算該種類的產出。第二批（角色指令列關掉顧問）：每個程序都在自己等級的模型上，沒有服務端呼叫，隔離 6 個全過，種類表每種一個點子。senior、mentor、編譯與抽籤沒有用新種類的點子跑過 |
| 編譯網格的發射關卡 | 平台 `tests/property/test_x10_compiled_mesh_gate.py` | 6 個測試，含故意改壞的對照 |
| 兩種求解器、同一個設計 | 預先註冊的輸入輸出測試 `results/round2/R2IO_PREREGISTRATION.md` | 第一次嘗試：未接通（讀數步驟拿到案例資料夾，不是窗口資料夾；已修正，驅動程式的自我測試加了這項檢查）。修正後：部分接通。一個家族設計（p901）與一個編譯設計（p913）都走到兩種求解器的讀數紀錄，欄位相同；輸入輸出每一步 3.7 到 32.2 秒（`results/round2/R2IO_timing.json`）。一個隨機抽樣的文法設計（p911）在 FEBio 的置入沒有算完。稽核：`results/round2/R2IO_CONCLUSION_AUDIT.md` |

## 6. 還沒做，或還沒定

- 第一輪還沒開始。還沒發出任何第二輪的案例編號。
- 編譯設計的黏死篩選：輸入檔建好、過了關卡，沒有跑過。重定目標的補跑（split_b、split_c）在讀數之後手動建。
- gpufe：新設計的黏死輸入檔會發散（驗證項目 V5／V6），所以 gpufe 跑道只接摩擦窗口。它不會讀存檔，所以每次都從 t 0 算起。
- 第二輪的窗口集合沒有小步長替換類別（未決事項 U6）。新設計沒有 8 次循環這一段。
- A 臂的重複輸入檔有自己的案例編號。重複在讀數裡怎麼命名還沒定（U8）。
- mentor 的規格如果改掉了機制標籤，這個點子就不進抽籤。退回 mentor 重寫的迴路還不是自動的。
- 共用排程器沒有撤回排隊中佔位的指令。跑道停掉再啟動，會多留一筆佔位，直到跑道結束。
- 「空」的角色程序仍會載入帳號的全域指示檔、連接器與技能。隔離檢查看得到每一次工具呼叫，看不到模型啟動時被給了什麼。
- 一個角色程序只屬於**一個**等級。`roles/role_runner.local.json` 裡的角色指令列，最後一個設定項必須是 `--settings` 與 `{"advisorModel": ""}` 這兩項（同一個設定項給兩次時，角色指令採用最後一個）；不是這樣，`ops/r2_ideation.py` 拒絕啟動角色程序。原因（2026-12-25 的預演查到）：帳號有一項設定會給每一個對話一個顧問模型，那是第二個、而且更大的模型，巢狀的角色程序會繼承這項設定。那次預演裡，兩個中等級的發想者各問了顧問兩次，所以它們的點子不是單一等級的產出，而且每個的花費是原本的 7 到 9 倍（1.20 與 1.35 美元，對上第二次預演同兩種發想者的 0.16 與 0.15 美元）。隔離步驟現在會判定不通過：對話紀錄裡有服務端工具呼叫，或有第二個付費模型（角色程式自己的小型輔助模型不算）。同樣這兩項測試也會對 senior 與 mentor 的紀錄做（`B/isolation.json` 的 `one_tier_rows`）；這兩個角色本來就不隔離，所以它們自己的網路搜尋與讀儲存庫不算違規。這個開關在中等級與大等級都測過：設成空字串，程序的工具裡就沒有顧問；設成 null 並不會拿掉它。r1 批次的 44 份對話紀錄與 `rehearsal_1223` 的 14 份都沒有這種呼叫。帳號的那項設定本身沒有改。已在第二輪任何批次之前登記：`results/round2/prereg_amendment_2026-12-25d.json`。
- 文法設計（B 臂、R 臂、稽核道）的材料基因用檔案庫的中位數（PI 2026-12-23 簽核）。
- 批次設定檔與每一筆角色程序的紀錄只寫角色模型的等級代稱（small、medium、large），不寫模型名稱。等級對應的模型名稱在本機檔 `roles/role_runner.local.json`，不進版控。
- 置入有 120 分鐘的時間上限（`R2_INS_CAP_S`、`ops/r2_cap_run.sh`；PI 2026-12-23；修訂 `results/round2/prereg_amendment_2026-12-23a.json`，以及更正它的 `…2026-12-23b.json`）。上限只計置入。跑道裡跑置入的那一步，置入結束後還會在置入資料夾裡多跑兩個窗口（平台 `h31_split_run.py`；第二輪沒有任何程式讀它們）。到上限時整步停掉，由置入自己的紀錄檔決定：沒有正常結束 → 案例記「算不出（置入，時間上限）」，不建窗口，這個設計仍留在所屬那一臂的分母；有正常結束 → 被停掉的只是那兩個窗口，案例仍算得出，兩個摩擦窗口照常從存檔建出來。要有上限的原因：隨機抽樣的文法設計 io_R01（一條線寬的環，底層是軟料）26 分鐘只算到 t 2.406（目標 3.5）。量到的置入時間：輸入輸出測試的兩個案例 580 秒與 660 秒；帳號滿載時四個檔案庫設計 2999 到 4054 秒（F13FRIC 研究），所以 120 分鐘是其中最慢者的 1.8 倍。第一份修訂把整步的時間（37 與 53 分鐘）寫成置入時間；這是稽核查出來的（D-20261223-41）。黏死篩選沒有時間上限。
- 置入**正常結束**（置入紀錄檔的結束行）之後才建窗口。只有存檔不算數：求解器在每一步結束都寫存檔，所以卡住或失敗的置入也會留下一個。
- 沒有起跑的案例不是設計的結果（修訂 `results/round2/prereg_amendment_2026-12-23c.json`；稽核發現 D-20261223-66）。平台的案例啟動程式在拒絕啟動（預檢不過、沒有閒置核心）之前就先建立運算資料夾，所以「起跑了」的定義是：運算資料夾裡有 `started_at`。啟動被拒之後，跑道印 NOT STARTED，把案例記進 `<第一個集合>_r2_not_started.txt`，移除那個被拒啟動留下的資料夾（只在裡面只有輸入檔副本時才移除），下一次啟動跑道時再試。只要批次裡還有「有輸入檔、卻沒有跑到結束」的案例，`r2_round.py score` 就拒絕計分（清單在 `work/round2/<批次>/run_gaps.json`；`status` 會印個數）。起跑了卻沒有結束紀錄（中斷）的案例不重跑；它怎麼計分，發生時要有負責人的決定並留紀錄。
- 置入資料夾裡那兩個窗口要省掉（PI 2026-12-23，待決第 89 題 (b)；修訂 `results/round2/prereg_amendment_2026-12-23e.json`）。要改兩處。跑道這一半已改好：`ops/r2_lane.sh` 不把記號 `BIOCAGE_WINDOWS_BY_RESTART` 交給置入步驟。另一半**還沒改**：平台主線要等手上的跑道跑完，才在 `pilot_mu03_r2G` 類別的 `restart_env` 加這個記號。在那之前，這一步照舊跑。加了之後，第二輪的置入類別是 `pilot_mu03G` 多一個記號，不再完全相同；第一個第二輪置入，就是這條跑道第一次走「不跑資料夾內窗口」這條路。
- `r2_round.py status` 與 `pump` 多認得一種跑道狀態 `partly`：同一個設計有一個案例沒起跑、另一個已經跑過。這時平台的執行器會拒絕這個設計（每個案例只啟動一次），驅動程式沒辦法再啟動這條跑道；`pump` 會印出跑道指令，要手動啟動。在那個案例跑完之前，計分一直被拒絕。`r2_score.py` 的 `cards` 與 `arms` 遇到這種缺口也會拒絕。黏死篩選第一段正常結束、卻沒有第二段輸入檔，同樣算缺口。
- 誰來補「沒跑到結束」的案例（修訂 `results/round2/prereg_amendment_2026-12-23f.json`；稽核發現 D-20261223-88）。`run_gaps` 會給的每一種狀態都對到一個負責補的人（程式裡的表 `GAP_STATES`）。（一）跑道：沒有起跑、黏死第二段的輸入檔沒有建、窗口案例沒有建、窗口沒有起跑，都由該設計的跑道下一次啟動時補做。`pump` 只會自己啟動「沒有任何案例起跑過」的設計；其他情形它只印出跑道指令，要人手動啟動（把 `<GPU>` 換成卡號），它自己不啟動。（二）build：第一階段的輸入檔不存在（新狀態 `first-stage deck missing`），要對那個設計重做 build 步驟（先手動移除 `markers/build_<design>.json`）。（三）決定：起跑了卻沒有結束紀錄，是還在跑或被中斷；中斷的案例不重跑，計分前要有一筆記錄下來的決定。四種跑道狀態（todo／running／ended／partly）只看第一階段，意思不變；第二階段還剩什麼由 `run_gaps` 算（函式 `lane_rest`），所以 `pump`、`status` 與計分關卡讀的是同一張清單。`status` 多印一行「lanes for a start by hand」。沒有測過：對真的設計印出的手動指令。
- 自動駕駛（負責人 2026-12-24「做到直接結束（放入harness）」；`ops/r2_autopilot.py`）。從「設計檔寫好」到「每條跑道都結束、缺口列出」由一支程式接手，不需要有工作階段在場：`bash ops/r2_start.sh r2ap_<batch> 2 febio python ops/r2_autopilot.py <batch>`（tmux 工作階段，加一筆 2 個執行緒的佔位）。它自己不訂任何啟動規則；它呼叫 `r2_round.py build`、`refresh`、`pump`，並帶著原本用手做的檢查。分四個階段，每階段寫完成標記 `markers/ap_<stage>.done`（自動駕駛被停掉後可以再啟動，做完的階段不重做）：（一）等兩個第二輪摩擦類別都有記號 `BIOCAGE_WINDOWS_BY_RESTART`；（二）build，第一個有摩擦跑道的設計一建好就檢查（啟動前檢查 h24 是現行的、`case.json` 裡有記號），最後再把每個摩擦案例檢查一遍；（三）等 `markers/audit_ok.json`，這是稽核結果，只有工作階段會寫；（四）每 150 秒一拍，每拍最多啟動一條跑道，而且要同時滿足：上一條跑道的佔位在 `gpusched status` 顯示存活、32 減掉已保留的執行緒夠這條跑道用、同一種跑道的第一條已經真的起跑過一個案例。每個事件寫一行到 `work/round2/<batch>/autopilot/events.log`。只警示、繼續跑：留給手動啟動的跑道（自動駕駛不會自己啟動）、中斷的案例、一直 NOT READY 的設計。警示並停下：第一個設計檢查不過、啟動的跑道沒有佔位、跑道啟動失敗、某一種的第一條跑道結束時沒有任何案例起跑、置入正常結束卻沒有 `windows_skipped.json`（置入資料夾裡的窗口沒有被跳過）、讀不到排程器狀態。結束時寫一行 DONE 與 `autopilot/final_gaps.json`。要停下它：`touch work/round2/<batch>/autopilot/STOP`（在跑的跑道會繼續）。啟動前先看：`python ops/r2_autopilot.py <batch> --plan`。組裝階段完成之後，`--plan` 會向調度程式要一次計畫，這個呼叫會重寫不進版本控制的紀錄 `work/round2/<batch>/pump_last.json`；除此之外不寫任何檔案，也不啟動任何東西。讀跑道紀錄時要知道：綁定接觸第一階段（集合 `r2_tied_prerun`）在前屈峰值（t 4.0）之後以 FEBio 錯誤結束，是這種以力矩驅動的計算的常態（第一輪 106 個裡 10 個正常結束；平台 2026-12-12 的冒煙測試兩個都停在 t 4.70）。跑道接著用它組裝第二階段：第一階段有走到的窗口，振幅取自這次計算；其他窗口用第一輪的備用振幅（組裝報告的 `windows_on_fallback` 會列出是哪幾個）。自動駕駛寫出 DONE 之後：`python ops/r2_tied_table.py <batch>`（唯讀；每個綁定接觸案例一列；第一階段已結束、留有 `C3pot.txt`，卻沒有第二階段輸入檔或沒有第二階段結束紀錄時，退出碼為 1。調度程式的缺口清單目前還不會列出這種情形）。接著是綁定接觸篩選的補跑（待決第 43 題 U4；修訂 `results/round2/prereg_amendment_2026-12-25a.json`）：`bash ops/r2_start.sh r2rt_<batch> 2 febio "cd <本儲存庫> && python ops/r2_retarget.py <batch> >> work/round2/<batch>/retarget_stdout.log 2>&1"`。一支程式、不需要工作階段在場：列出有窗口沒到目標力矩的案例，用第一輪的補跑規則在 `r2_tied_split_b`（之後 `_c`）組裝，每個設計一條跑道，規則與自動駕駛相同（占位、32 執行緒、沒有程序也沒有主人的卡、每個案例只啟動一次）。事件寫在 `work/round2/<batch>/retarget/events.log`，最後一行是 DONE；`touch work/round2/<batch>/retarget/STOP` 會停止新的啟動。啟動前先看：`python ops/r2_retarget.py <batch> --plan`。替身測試：`python ops/r2_retarget.py selftest`（6 項）。讀數階段（讀數集合清單、判定鏈、read、score、check）在它寫出 DONE 之後。一個批次的判定鏈在鏡像裡跑，不在正式的目錄裡跑（修訂 `results/round2/prereg_amendment_2026-12-25b.json`）：`python ops/r2_chain_mirror.py <batch> build`（把判定鏈的程式與表格複製到儲存庫旁邊，第二輪的集合用一份有紀錄的修補加進複本）、`run [workers]`（排進共用排程器當 CPU 工作；之後有新的運算結束可以再跑一次）、`diff`（批次以外的設計每一處差異都列出並寫明原因；有說不出原因的差異就不能計分）、`score`（在鏡像的表格上跑 `r2_round.py score`，再把輸出檔原樣複製回批次資料夾）。正式的結果表與正式的判定鏈程式都不改；要不要把第二輪併進正式表格，由負責人與主線決定。補跑寫出 DONE 之後的順序：`run`、`diff`、`python ops/r2_round.py read <batch>`、`score`、`python ops/r2_round.py check <batch>`。這個順序由另一支不需要對話的程式接手（修訂 `results/round2/prereg_amendment_2026-12-25c.json`）：`tmux new-session -d -s r2fin_<batch> "cd <這個儲存庫> && python ops/r2_finish.py <batch> >> work/round2/<batch>/finish_stdout.log 2>&1"`。它先把摩擦窗口的讀數排進排程器一次（CPU 工作，其他步驟不等它），等補跑程式寫出 `final.json`，把鏡像的 `run`、`diff`、`marks` 當成一個 CPU 工作排進共用排程器，再計分並跑流程檢查。有兩件事是故意擋住它的。（1）關卡檔 `work/round2/<batch>/finish/AUDIT_OK`：這個檔不存在就不計分；讀數程式的窄稽核讀過、每一個「不符」都更正之後才寫它（一行：稽核檔、日期）。（2）等待規則：補跑要等到一張沒有程式也沒有主人的卡，可能等很久；修訂裡的時間 `t1` 到了而補跑還沒結束，就取一次「暫定」計分並另外存放（`work/round2/<batch>/score_provisional/`，表格在 `results/round2/chain_<batch>/provisional/`），並附上每個案例、每個窗口的註記（`results/round2/chain_<batch>/tied_marks.json`：數值取自哪一遍、有沒有達到目標力矩、實驗卡是否「未定」）；補跑在 `t2` 之前結束的話再取一次正式計分。事件在 `work/round2/<batch>/finish/events.log`，最後一行是 DONE；出現 ALERT 加 STOP 表示某一步失敗或 `diff` 沒過（不會計分）。啟動前先看：`python ops/r2_finish.py <batch> --plan`。決策的測試：`python ops/r2_finish.py selftest`（21 項）。它不寫報告：結論稽核與報告需要對話。鏡像補充：鏡像一次只給一個工作用（`run`、`diff`、`marks`、`score` 會等鎖；正式的判定鏈工作一排進去，預演工作就自動讓開）；批次以外的設計只有在「每一個不同的欄位都是全體排名（`shear_rank`）或這一批新增的 `hp_` 欄」時 `diff` 才放行，各表的表頭紀錄有差異會列出。鏡像少了一張表，檢查就停。表格最上層、設計紀錄以外的內容也會比：一個鍵的差異如果只來自這一批的列、只來自與這一批共用設計簽章的設計，或者它是程式裡點名的鍵（`ALL_DESIGNS_KEYS`：計數、對全體設計算的統計量，以及一份由這種統計量切出來的名單），就列出，並寫出哪些批次外的設計進出名單。其他任何差異都不能計分。差異清單帶有檢查的版本，`score` 不接受別的版本做的清單（修訂 `results/round2/prereg_amendment_2026-12-25e.json`；`python ops/r2_chain_mirror.py selftest`，15 項，其中七項是在替身表格上跑整個檢查）；補跑在 `t2` 之後才結束就不取正式計分；沒有跑完的 `run`、或鏡像表格不是那次 `run` 留下的，`diff` 會拒絕；中途停下的 `run` 不留完成檔；要加一行修補，先手動刪掉鏡像資料夾再 `build`（修補共十行：九行是集合清單，一行是「剪力讀數方法沒有寫出檔案的摩擦窗口就跳過」，籠子只有一種材料時會發生）。替身測試：`python ops/r2_autopilot.py selftest`（9 項，`results/round2/autopilot_selftest.json`）。自動駕駛不做的事：讀數集合清單、判定鏈、`read`、`score`、`check`、結論稽核、gpufe 跑道（註冊沒有要求每輪跑 gpufe）。沒有測過：第一輪之前，自動駕駛沒有在真的跑道上跑過。
- 發想者的種類（PI 2026-12-23，待決第 87 題；修訂 `results/round2/prereg_amendment_2026-12-23d.json`）。第一輪只有一種發想者，18 個點子裡 13 個被貼上同一個機制標籤。第二輪起每批要 15 個點子，三種發想者各 5 個、輪流出場：`lay_medium`（第一輪那一種）、`lay_large`（同一份題目說明、大型模型）、`lay_medium_no_slope`（`roles/prompts/naive_no_slope.md`：題目說明拿掉「椎間盤空間是楔形」那一句，並加一行禁止用骨面凹窩的坡度防滑）。每個標籤最多留 2 個、抽籤規則、B 臂對 R 臂的比較都不變。`B/ideator_kinds.json` 是每一種的統計表；它只是描述，沒有註冊任何「種類之間」的比較。同一份修訂也記下：負責人已在更正後的數字上決定 120 分鐘上限。`r2_round.py init` 會把種類與 `n_naive` 15 寫進第二輪以後的批次設定。
- 一輪要用的四個集合（`pilot_mu03_r2G`、`pilot_mu03_r2GrN`、`r2_tied_prerun`、`r2_tied_split`）在平台的 `human_study/current_settings.json` 已有設定類別（2026-12-11 登記；兩個摩擦類別與 `pilot_mu03G`、`pilot_mu03GrN` 完全相同，2026-12-23 查過）。讀數程式的集合清單那幾行已備好、還沒套用（`results/round2/chain_set_lines_prepared.txt`）：它們在 `read` 與 `score` 之前要套用，跑運算之前不需要。
- 驅動程式的讀數步驟在修正之後跑過三個真的窗口（p913 伸展；p901 伸展與屈曲，屬開發性質的讀出）。`pump --go`、`gpufe --go`、`score` 只在替身資料上跑過。

## 7. 一輪結束之後：下一輪學到什麼（2026-12-28 新增）

比喻：一個班級共用一本筆記。每次考完，由一位書記把「哪些答案有人試過、哪些被判錯、哪些章節沒有人翻過」抄下來。
書記是程式，只從檔案抄事實，沒有意見。下一任老師（指導者 mentor）看整本筆記。四個學生裡只有一個拿到筆記裡的「一行」。
另外三個什麼都不拿，所以這一輪仍然看得到沒有提示的學生會想到什麼。

| 步驟 | 指令 | 寫出 |
|---|---|---|
| 重新計算設計規律（CPU 工作） | `python ops/principles.py <日期>` | `results/principles/features_<日期>.json`、`docs/DESIGN_PRINCIPLES.md` |
| 已計分批次的課本表 | `python ops/r2_learn.py lessons <名稱> --batches <b1> [<b2> ...]` | `results/round2/learn/<名稱>/lessons.json`、`lessons.md`（給指導者的頁面）、`lines.json`（一個事實一行） |
| 計分之後自動做同一件事（不需要對話） | `python ops/r2_learn.py after-score <批次>` | 課本表 `<批次>_provisional` 與 `<批次>_final` |
| 下一個批次取用一張表 | `python ops/r2_learn.py take <批次> <名稱>`（在第一個發想者之前） | `work/round2/<批次>/learn/lessons_taken.json`（路徑、SHA-256、線索的順序） |
| 點子鏈（不需要對話） | `tmux new -d -s r2chain_<批次> "bash ops/r2_idea_chain.sh <批次> <名稱>"` | `learn/chain_events.log`、B 手臂的檔案、`learn/chain_yield.json` |
| 每一步的數量 | `python ops/r2_learn.py yield <批次>` | `learn/chain_yield.json`（點子、標籤、實驗卡、規格、抽籤，按發想者種類分列） |

新一輪的順序：設計規律、課本表、`ops/r2_round.py init <批次> --round N`、點子鏈腳本（它會先取用課本表）、A 與 R 手臂，
然後是 `merge` 與第 1 節的各站。

程式會執行的規則（修訂 `results/round2/prereg_amendment_2026-12-28a.json` 到 `-28h`；`-28f`、`-28g`、`-28h` 是層 B 稽核 2026-12-28b 之後的更正）：

- 句型、選哪些課本、課本的順序都由程式決定。一條課本裡有兩樣東西來自語言模型：「被推翻」或「成立」的那種句子會引用該點子的發想者自己寫的一句機制說明；「沒人提過」和「太擠」的句子依據的是標籤者 tagger 判的機制標籤。
- 沒有計分標記的批次只提供流程事實（標籤、同類上限、退回、編譯器拒絕）。它的結果檔不會被打開。
- 實驗卡的差值有定論，才會變成線索。所需摩擦係數表裡標成下限值的數字，可能讓差值的方向沒有定論；這種卡會列為「沒有定論」，不產生線索。
- 一張表只寫一次。一個批次只取用一張表、只取一次，而且在第一個發想者之前。點子程式每次啟動都核對 SHA-256。
- 測試用的表不能給正式批次取用。批次不能取用由它自己做出來的表。
- 誰看得到課本：指導者（整頁）與發想者種類 `lay_medium_one_lesson`（每個點子一行，順序由種子決定）。另外三種發想者與標籤者 tagger 不會拿到課本。資深者 senior 不應該看到；這一點靠檢查把關，不能保證（見下面「資深者與先前的結果」那一點）。
- 知情種類的點子如果把線索重述出來（詞表 `CLUE_WORDS`），會在同類上限之前離開這一輪。隔離檢查會把「工具輸入裡出現課本檔或計分檔名稱」的資深者判為沒過。指導者步驟會列出引用先前結果的退回（指導者規則 2 不允許用這個理由）。
- 從 r1 之後的批次起，計分程式把「離先前輪次的設計太近」的設計算成不新穎，並把建立在下限值上的實驗卡判成沒有結論。
- 資深者與先前的結果（修訂 2026-12-28e、2026-12-28f、2026-12-28g 與 2026-12-28h）。第一次預演查到：那一次的資深者在寫實驗卡之前看到了 r1 批次的結果。實驗卡結果的統計數字寫在一則提交訊息的標題裡，而在 repo 裡面啟動的角色程序，一開始就會拿到最新五則提交的標題（這不在它的對話紀錄裡）；它還把幾份寫了第一輪運算事實的修訂內容印了出來（照今天的檢查是六份不可以看的修訂）。因此加了三道防線。(1) 角色指令列的最後一個設定項必須是 `{"advisorModel": "", "includeGitInstructions": false}`，不是的話程式拒絕啟動。(2) 資深者的開場文字列出它不可以看的頁面：在第二輪第一個案例編號發出（2026-12-23 20:34）之後才寫的每一份修訂（開場文字會逐一列出可以看的那幾份）、發想者紀錄（`.meta.json`）、一輪的結論稽核頁、`results/round2/learn/`、預演摘要、批次的計分檔，以及所需摩擦係數表裡第二輪案例的列（它改用預先註冊之前的那一份，提交 `104597a`）。(3) 資深者結束時，程式讀它的對話紀錄：工具輸入裡出現不可以看的頁面名稱；工具回傳的內容裡出現那些頁面的文字、別的批次第二輪案例的表格列、或先前某張實驗卡的兩個數字。查到了不會停下批次；隔離檢查判為沒過，`B/senior.process.json` 列出查到的項目，之後由這個批次做出來的課本頁都會寫明。限制：換句話說的結果抓不到，不帶名稱只印數值的也抓不到，卡名與結果分在兩行、線索欄位不照檔案的形式印、逐字改過的文字也抓不到；案例編號旁邊寫的類別少於六個字母、又不是表格列的（類別 PASS；2026-12-30 第二輪沒有案例是這個類別）、卡名與結果在同一行但相隔超過 40 個字、案例編號與類別分在兩行、不可以看的頁面折成短行並在每行前面加上行號、或中間跳著印（例如每 48 個字只印後一半），這些也抓不到；寫在「資深者可以看的頁面」裡的結果也抓不到；資深者仍然在 repo 裡面工作。這些檢查是一張會替批次做標記的網，不是「看不到」的證明。2026-12-28 的狀態：兩次預演的資深者都碰到了第一輪運算的事實（第二次是經由 2026-12-25 的修訂，修訂 2026-12-28e 沒有把它們列為不可以看；由層 B 稽核 2026-12-28b 查到；從修訂 2026-12-28f 起它們列為不可以看）；第一次的資深者看到了實驗卡結果的張數統計和「沒有設計通過」，第二次的兩樣都沒看到；兩次都沒有哪一張卡的結果被連到哪個點子或機制。只放它可以看的東西的專用資料夾還沒有做（平台待決第 110 題）。
- 提示物清單有 28 個。一個批次設定的點子數加上替補數，如果超過清單裡的提示物數，發想步驟會在第一位發想者啟動之前拒絕（20 個點子加 4 個替補需要 24 個）。
- 課本頁對每一張實驗卡列出設計與對照設計各自來自哪一批篩選，並且把每個標籤的實驗卡在「把下限值算進去」之後再數一次。批次取用的表必須是照設定當時生效的規則做的（不是的話 `take` 拒絕）；今天是 `results/round2/learn/r1_f`。預測方向不是「比較低」的實驗卡不產生線索。已經有正式計分的批次不會再計分一次（計分步驟與三個計分函式都會拒絕）。合併幾個批次的手臂表目前沒有地方寫（第一個批次已有正式計分時，計分程式會拒絕）。下面這一句不是程式執行的，是修訂 2026-12-28h 給這條線的規則：在那個地方做好並用修訂註冊之前，不計算也不報告跨批次的兩組比較。

限制：

- 快速估計器學不到文法設計。文法設計沒有基因向量，估計器會把它們排除（r1：R 與 B 手臂的 26 個案例全部排除）。點子鏈的結果只經由課本表傳到下一輪。
- 設計規律是同一家族、同一撐高量下的相關，是假設，不是因果。
- 一張實驗卡的結果只來自一組對照，而且是鬆配合高度下的黏合篩選。
- 詞表只抓得到用了表內字詞的重述；換句話說出來的結果抓不到。
- 「從結果提出新設計參數」的角色還沒有做（架構 C6）。規律只來自 `ops/principles.py`。
- 一輪每種發想者只有 5 個點子，不能據此宣稱課本有沒有效果。

## 8. 只比點子的測試：拿到一行線索的發想者，對上沒拿到的發想者（2026-12-30 新增）

圖像：兩個學生拿到同一張考卷、同一個提示詞。其中一個多拿到去年批改過的考卷裡的一行。書記不被告知誰是誰，
把每一份答案歸到一種做法的名稱底下。程式數的是：兩個學生各有幾次落在「已經被用太多次」的那種做法裡。

原因：負責人 2026-12-30 指示，比較「知道先前模型結果」的發想者與「不知道」的發想者。已在設定批次之前登記：
`results/round2/prereg_amendment_2026-12-30a.json`。

| 步驟 | 指令 | 寫出 |
|---|---|---|
| 設定測試批次 | `python ops/r2_kind_pair.py init <批次>`（修訂檔沒有照現在的內容提交就拒絕） | `work/round2/<批次>/config.json`（測試批次，22 對，每對同一個提示物） |
| 不需要對話就能跑 | `tmux new -d -s r2pair_<批次> "python ops/r2_kind_pair.py run <批次> r1_f"` | 點子、標籤、`B/isolation.json`、`kind_pair/read.json` |
| 只做讀數 | `python ops/r2_kind_pair.py read <批次>` | `kind_pair/read.json`，只寫一次 |

- 兩種發想者是 `lay_medium` 與 `lay_medium_one_lesson`。兩者只差題目說明裡的線索那幾行。同一對的兩個點子拿到同一個提示物。第 k 對拿課本表的第 k 行；每一行只用一次。
- 只跑發想者與標籤者。不跑資深者、不跑指導者、不建設計、不跑求解器。原因：指導者對每個點子都會讀整頁課本，所以過了指導者之後，由「不知道」的點子做出來的設計就不再是不知道的。
- 只檢定一個量：點子的機制標籤不是課本表裡「太多人提」的標籤，就算一次。檢定：對兩邊不同的那些對做精確符號檢定，單尾，5 %。不同的對少於 5 對時，這個檢定到不了 5 %。
- 讀數裡其他的計數（標籤種類數、沒人試過的標籤、各種線索類型）只是描述。沒有檢定，也不作宣稱。
- 讀數說的是「提出了什麼」。它不會說哪個設計比較好：這裡什麼都沒有建。
- 知道結果的那一種只看到「一行」。課本表 `r1_f` 的 22 行裡，15 行來自先前的模型運算（r1 批次的 1 張實驗卡、14 條舊設計庫的規律），7 行來自「先前的發想者提了什麼」的統計。看得到整張表的發想者還沒有做。
- 這個批次是測試批次。它的點子不會進任何真實批次。真實批次的 B 手臂沒有改。

## 9. 三條發想途徑的演練：什麼都不知道、「既然這樣，為何不那樣」、世界模型（2026-12-30 新增）

登記：`results/round2/prereg_amendment_2026-12-30b.json`。程式：`ops/r2_kind_paths.py`。

比喻：三個學生拿同一張考卷、同一個提示詞。第一個只看考卷。第二個多拿到去年批改過的考卷裡的一行，而且必須寫出「既然這樣，為何不那樣」。第三個拿到整份批改過的考卷，加上自己上星期的筆記本；他先改寫筆記本，再從其中一頁作答，並且寫出哪一個測驗可以證明那一頁是錯的。誰都看不到鄰座的桌面。

| 種類 | 題目檔 | 拿到什麼 | 必須寫出什麼 |
|---|---|---|---|
| `lay_medium`（什麼都不知道） | `roles/prompts/naive.md` | 題目與提示物 | 一個點子 |
| `bold_why_not`（大膽嘗試） | `roles/prompts/naive_bold.md` | 一行線索，由程式挑 | 一個點子，另外在獨立欄位寫出「既然…，為何不大膽試試…？」 |
| `world_model`（世界模型） | `roles/prompts/naive_world.md` | 資料夾裡的兩個檔案：全部的線索（`results.txt`），以及同一種發想者前一個點子留下的概念表（`world_model.json`） | 改寫後的概念表（每個概念列出根據的線索編號）、從其中一個概念出發的點子、一個能證明該概念是錯的實驗 |

| 步驟 | 指令 |
|---|---|
| 設定（登記檔沒有照原樣提交就拒絕） | `python ops/r2_kind_paths.py init <batch> [<rows> [<first cue>]]` |
| 不靠對話執行 | `tmux new -d -s r2path_<batch> "python ops/r2_kind_paths.py run <batch> r1_f"` |
| 讀數（只寫一次） | `python ops/r2_kind_paths.py read <batch>` |
| 用替身程式自我測試 | `python ops/r2_kind_paths.py selftest` |

- 三種發想者共用同一個任務、同樣的規則 S1 到 S10、第一輪的答案欄位、同一級模型；同一列也共用同一個提示物。不同的只有途徑。
- 世界模型那一種是一個程序接著一個程序跑：它的概念表會傳下去。另外兩種在旁邊同時跑。同時活著的角色程序最多 3 個。
- 那一句話、概念表與實驗，程式都不放進標籤者讀的點子檔。
- 讀數檢查三件事：每個程序都隔離（`ops/r2_ideation.py` 的隔離規則）；途徑在構造上不同（每份題目裡有什麼、每個資料夾一開始有什麼、傳下去的是什麼）；新種類的每個點子都照它的格式寫。三件都成立記為 "confirmed"，否則記為 "not confirmed"，並寫出哪一件沒過。
- 沒有檢定。各種類、各列的標籤只是描述。讀數不會說哪一條途徑的點子比較好或比較多樣。
- 「驗證」與「一直」這兩件事沒有被展示：實驗只寫出來、沒有跑；兩個點子之間，概念表沒有遇到新的結果。這兩件都要等真實批次的收尾步驟。
- 兩份新題目另外要求輔助檔案留在自己的資料夾（修訂 2026-12-30c）。第一次的批次裡，有兩個世界模型程序把一支輔助小程式寫到共用的暫存資料夾，用完刪掉。這一句是「請它不要」，不是一道牆。隔離是事後從工作階段紀錄讀出來的。
- 兩個新種類不在 `IDEATOR_KINDS` 裡。真實批次不會拿到它們；要放進去，需要修訂與負責人同意。
