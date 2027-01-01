#!/bin/bash
# Timing test of the FEBio solver on GPU 6 while the GPU driver of the machine is degraded (2027-01-02; GPU 3 faulty, no restart yet).
# NOT a study run: it repeats the extension leg of a finished case (platform al_v2/pilot_g56Gdr/p105, 2026-12-15, same binary, solver, card
# and core count: 203 s, 492 iterations, 60 stiffness reformations) in a folder outside the repositories and reads times only.
# Question and limit (fixed before the run, platform DECISIONS.md 2027-01-02): can the last start of p094 (leg S3b, cap 72 h) end in time?
# The solver is started through only_gpu.sh (a private /dev with card 6 alone). CUDA_VISIBLE_DEVICES is removed inside: there card 6 is
# device 0, and ops/febio_pin.sh would take the 0 for physical card 0 and move the run to the wrong NUMA node. Cores: node 5 (card 6).
# usage (inside tmux session biocage_speedtest): bash ops/driver_speed_test.sh <scratch folder> <record folder> [<repeats>]
set -u
P=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026; W=${1:?scratch folder}; R=${2:?record folder}; N=${3:-3}; S=biocage_speedtest; C=6
OG=/raid/jupyter-alz.ee09/projects/memory_manager/gpu_workaround/only_gpu.sh; SRC=$P/human_study/al_v2/pilot_g56Gdr/p105
mkdir -p "$W" "$R"; cd "$P" || exit 1; exec >> "$R/test.log" 2>&1
say() { echo "$(date '+%F %T') $*"; }
trap 'say "SPEED TEST DONE"' EXIT
tmux has-session -t "=$S" 2>/dev/null || { say "not inside tmux session $S"; exit 1; }
gpusched add --res cpu --threads $C --ram 64 --priority 1 --project biocage --name hold_$S --cmd "bash scripts/5_compute/gpusched_hold.sh $S" || exit 1
until gpusched status 2>/dev/null | grep "hold_$S " | grep -q "存活"; do sleep 20; done; say "placeholder is running"
bash scripts/5_compute/wait_quota.sh $C; say "quota passed"
s=$SECONDS; a=$(timeout 300 $OG 6 nvidia-smi --query-compute-apps=pid --format=csv,noheader); rc=$?; say "card 6 process query: $((SECONDS-s)) s, exit $rc, processes: [$a]"
{ [ $rc -eq 0 ] && [ -z "$a" ]; } || { say "card 6 is not shown to be empty: nothing run"; exit 1; }
cp -L $SRC/case.dmp "$W/case.dmp" || exit 1
CORES=$(python3 - <<'P'
import time
def snap(): return {int(l.split()[0][3:]): (sum(map(int, l.split()[1:])), int(l.split()[4]) + int(l.split()[5])) for l in open('/proc/stat') if l[:3] == 'cpu' and l[3].isdigit()}
a = snap(); time.sleep(3); b = snap(); u = {c: 1 - (b[c][1] - a[c][1]) / max(1, b[c][0] - a[c][0]) for c in a}
f = sorted(range(80, 96), key=lambda c: u[c] + u[c + 128])[:6]; print(','.join(map(str, sorted(f))))
P
); say "cores $CORES"
for i in $(seq 1 $N); do
  d="$W/w_$i"; [ -e "$d" ] && { say "$d exists"; exit 1; }; mkdir "$d"; cp $SRC/w_extension/restart.feb $SRC/w_extension/case.feb "$d/"; cp $SRC/w_extension/*.json $SRC/w_extension/cage_elems.npz "$d/"
  # the plot file is appended to: any plot file with the same header would do; the finished one is copied as the start
  cp $SRC/w_extension/case.xplt "$d/case.xplt"
  t0=$(date +%s.%N); say "run $i start"
  ( cd "$d" && exec env OMP_NUM_THREADS=$C MKL_NUM_THREADS=$C LD_LIBRARY_PATH=$P/third_party/mkl/lib:$P/third_party/cuda/lib KMP_STACKSIZE=1G OMP_STACKSIZE=1G BIOCAGE_STICK_MEMORY=1 \
    timeout -s TERM 2400 $OG 6 env -u CUDA_VISIBLE_DEVICES prlimit --stack=unlimited taskset -c $CORES $P/third_party/FEBio/cbuild_fric/bin/febio4 -r restart.feb -o case.log -silent \
    -output_negative_jacobians=50 -cnf $P/febio_cudss/febio_cudss.xml ) > /dev/null 2> "$R/stderr_$i.log" & p=$!
  : > "$R/progress_$i.tsv"
  while kill -0 $p 2>/dev/null; do
    printf '%.1f\t%s\t%s\n' "$(echo "$(date +%s.%N) - $t0" | bc)" "$(grep -c 'Reforming stiffness' "$d/case.log" 2>/dev/null)" "$(grep -c 'Nonlinear solution status' "$d/case.log" 2>/dev/null)" >> "$R/progress_$i.tsv"; sleep 5
  done
  wait $p; rc=$?; w=$(echo "$(date +%s.%N) - $t0" | bc)
  say "run $i exit $rc wall $w s; $(grep -c 'Reforming stiffness' "$d/case.log") reformations, $(grep -c 'Nonlinear solution status' "$d/case.log") iterations; $(grep -iE 'total elapsed|time in linear solver \.' "$d/case.log" | tr -s ' \t\n' ' ')"
  cp "$d/case.log" "$R/case_$i.log"; rm -f "$d/case.xplt"
  [ $rc -eq 0 ] || break; [ ${w%.*} -gt 1200 ] && { say "slow: no further repeat"; break; }
done
