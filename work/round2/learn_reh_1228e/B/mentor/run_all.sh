#!/bin/bash
# writes the specifications, then compiles and checks them; independent parts run side by side (at most 6 processes)
cd "$(dirname "$0")"; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; python make_specs.py || exit 1
for i in 01 02 03 04; do python check.py I-$i > check_$i.part 2>/dev/null & done
for d in 0.800 0.500; do python verify.py $d > verify_$d.part 2>&1 & done; wait
cat check_0?.part > check.out; cat verify_0.800.part verify_0.500.part > verify.out; rm check_0?.part verify_0.?00.part
