#!/bin/bash
# ARDIAG lane (pre-registration results/method/fric/ARDIAG_PREREGISTRATION.md): one trial of the bounded diagnosis of the axial-rotation ramp window.
# Design p094, ONE window (AR_left). Steps, as in ops/murampg_lane.sh:
#   (1) process-G insertion with the trial's facet-joint change, human_study/al_v2/pilot_ardiag<T>/p094 (h18, cbuild_fric, stick memory on; the class
#       declares the marker BIOCAGE_WINDOWS_BY_RESTART, this step does not export it, so h31 stops after the insertion and writes the t 3.5 checkpoint);
#   (2) h47 build of the window case pilot_ardiag<T>r/p094 (byte-identical deck; h24 must pass);
#   (3) the window AR_left, one run, cap 2.2 hours (registered bound: 8 GPU hours for the whole study).
# ONE run per step: a started step without an end record is marked interrupted and NOT rerun. The project watchdog may stop a stalled run (45 min).
# usage: ardiag_lane.sh <gpu> <trial A|B|C>     log: platform human_study/al_v2/pilot_ardiag_lane.log     last line of a trial: ARDIAG TRIAL DONE <T>
cd "$(dirname "$(readlink -f "$0")")/../../biocage_simulation_test_oct2026" || exit 1     # the platform repository beside this one
G=$1; T=$2; p=p094; w=AR_left; C=6; CAP=7920; ICAP=1620; A=human_study/al_v2; I=$A/pilot_ardiag$T; W=$A/pilot_ardiag${T}r/$p
case "$T" in A|B|C) ;; *) echo "usage: ardiag_lane.sh <gpu> <A|B|C>"; exit 2;; esac
exec >> $A/pilot_ardiag_lane.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
done_() { echo "$(stamp) ARDIAG TRIAL DONE $T"; exit 0; }
[ -d $I/$p ] || { echo "$(stamp) trial $T: the case is not built (ops/ardiag_build.py): nothing run"; done_; }
if ! ls $I/${p}_gpu*/resources.json > /dev/null 2>&1; then
  # "started" = h18 wrote started_at (it does so just before it starts the solver). The run folder alone is not the proof: h18 makes the folder before
  # its two refusals (QA D-20261223-70).
  if ls $I/${p}_gpu*/started_at > /dev/null 2>&1; then echo "$(stamp) trial $T insertion was started and has no end record: interrupted, NOT rerun"; done_; fi
  tries=0
  bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) trial $T insertion start on GPU $G"
  while :; do
    timeout -s TERM $ICAP env -u BIOCAGE_WINDOWS_BY_RESTART -u BIOCAGE_RIGID_STATIC_REST BIOCAGE_FEBIO=$PWD/third_party/FEBio/cbuild_fric/bin/febio4 BIOCAGE_STICK_MEMORY=1 \
        python scripts/5_compute/h18_run_gpu_case.py $G $I/$p $C; rc=$?
    if [ $rc -eq 124 ]; then                                                   # registered insertion cap (ICAP seconds): stop the solver of this folder, mark it, no window
      for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$I/${p}_gpu$G" ] && kill $q; done
      echo "$(stamp) trial $T insertion stopped at the time cap ($ICAP s)"; touch $I/TIME_CAP_insertion; done_
    fi
    ls $I/${p}_gpu*/started_at > /dev/null 2>&1 && break                         # the solver was started: no second start, whatever the exit code
    # not started: 3 = too few idle cores, 4 = h24 refused (a launch fingerprint file changed after the build). Refresh the check, wait, try again.
    tries=$((tries+1)); echo "$(stamp) trial $T insertion not started (h18 exit $rc, refused before the start): retry $tries of 12 in 10 min"
    [ $tries -ge 12 ] && break
    python -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; h.valid('$I/$p') or print('preflight refreshed', h.check('$I/$p')['ok'])"
    sleep 600; bash scripts/5_compute/wait_quota.sh $C
  done
  if ! ls $I/${p}_gpu*/started_at > /dev/null 2>&1; then echo "$(stamp) trial $T insertion NOT started (h18 exit $rc): nothing was run"; touch $I/NOT_STARTED_insertion; done_; fi
  echo "$(stamp) trial $T insertion ended: $(tr -d '\n ' < $(ls $I/${p}_gpu*/resources.json 2>/dev/null | head -1) 2>/dev/null | cut -c1-160)"
fi
src=$(ls -d $I/${p}_gpu* 2>/dev/null | head -1)
# the insertion reached its end only when the log says so by name (QA D-20261223-71: a checkpoint file alone is not the proof)
# (QA D-20261223-71: normal end line AND last converged time 3.5 AND the checkpoint file; the audited test of ops/f13fric_read.py, which writes nothing)
if [ -z "$src" ] || ! python3 ../biocage-evo/ops/f13fric_read.py reached $src > /dev/null; then echo "$(stamp) trial $T: the insertion did not end normally with a checkpoint: not computable (insertion)"; done_; fi
if [ ! -f $src/windows_skipped.json ]; then echo "$(stamp) trial $T: the insertion step did not stop before the windows (no windows_skipped.json): window NOT run"; done_; fi
if [ ! -f $W/preflight.json ]; then
  python scripts/5_compute/h47_restart_pilot.py build $W $src || { echo "$(stamp) trial $T window build REFUSED: no window run"; done_; }
fi
sfx=_$w
if [ -f $W/resources$sfx.json ]; then echo "$(stamp) trial $T window $w already has an end record"; done_; fi
if [ -f $W/started_at$sfx ]; then echo "$(stamp) trial $T window $w was started and has no end record: interrupted, NOT rerun"; touch $W/INTERRUPTED_not_rerun_$w; done_; fi
tries=0
while :; do
  bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) trial $T window $w start on GPU $G"
  timeout -s TERM $CAP python scripts/5_compute/h47_restart_pilot.py run $W $G $C $w; rc=$?
  [ -f $W/started_at$sfx ] && break
  tries=$((tries+1)); echo "$(stamp) trial $T window $w not started (h47 exit $rc, refused before the start): retry $tries of 12 in 10 min"
  [ $tries -ge 12 ] && { echo "$(stamp) trial $T window $w gave up: never started"; touch $W/NOT_STARTED_$w; done_; }
  python -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; h.valid('$W') or print('preflight refreshed', h.check('$W')['ok'])"
  sleep 600
done
if [ $rc -eq 124 ]; then
  for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$W/w_$w" ] && kill $q; done
  echo "$(stamp) trial $T window $w stopped at the time cap"; touch $W/TIME_CAP_$w
fi
echo "$(stamp) trial $T window $w ended (h47 exit $rc): $(tr -d '\n ' < $W/resources$sfx.json 2>/dev/null | cut -c1-140)"
done_
