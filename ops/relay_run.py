"""Run one relay leg: w_<leg>/restart.feb of a window case built by scripts/5_compute/h47_restart_pilot.py build (platform repository), in place,
with a checkpoint written at the end of the leg (-dump=2). The launch is the one of h47_restart_pilot.py run (same binary, cuDSS plugin, cores by
taskset, the restart_env of the case parameters, same lock and idle-core rule); the differences are: the leg folder, the -dump=2 argument, the
plot file the leg appends to (argument 5, default <case>/case.xplt), and the end record.
After the leg: the checkpoint the run wrote in the leg folder is renamed to leg_end.dmp (FEBio names it after the archive it started from);
resources_<leg>.json records normal end, the checkpoint (dump_ok), and that the archive the leg started from is unchanged (sha256 before = after).
ONE start per leg: a leg with started_at_<leg> is refused. A refusal before the start (no valid h24 preflight, too few idle cores) exits non-zero
without started_at_<leg>.
usage: python3 relay_run.py <case_dir, relative to the platform repository> <gpu> <cores> <leg> [<plot file>]"""
import os, sys, re, json, glob, shutil, subprocess, time, fcntl
PLAT = '/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026'
sys.path.insert(0, os.path.join(PLAT, 'scripts/5_compute'))


def command(cores, febio, cnf):
    """the h47 run command with -dump=2 (checkpoint at the end of the analysis step); a property test compares it with the h47 source"""
    return ['prlimit', '--stack=unlimited', 'taskset', '-c', ','.join(map(str, cores)), febio, '-r', 'restart.feb', '-o', 'case.log',
            '-silent', '-output_negative_jacobians=50', '-dump=2', '-cnf', cnf]


def run(cd, gpu, ncores, leg, plot=None):
    from h06_run_cpu_batch import cpu_busy, claimed_cores, P
    import h24_preflight, h47_restart_pilot as h47
    os.chdir(P); cd = os.path.normpath(cd); prm = json.load(open(cd + '_params.json')); wd = os.path.join(cd, 'w_' + leg); sfx = '_' + leg
    if os.path.exists(os.path.join(cd, 'started_at' + sfx)): sys.exit(f'{cd} leg {leg}: already started once, not started again')
    if not h24_preflight.valid(cd): sys.exit(f'{cd}: no valid preflight (h24)')
    arch = os.path.normpath(os.path.join(wd, re.search(r'<Archive>([^<]+)</Archive>', open(os.path.join(wd, 'restart.feb')).read()).group(1)))
    if not os.path.isfile(arch): sys.exit(f'{cd} leg {leg}: archive {arch} does not exist')
    plot = plot or os.path.join(cd, 'case.xplt')
    if not os.path.isfile(plot): sys.exit(f'{cd} leg {leg}: plot file {plot} does not exist')
    if glob.glob(os.path.join(wd, '*.dmp')) or os.path.exists(os.path.join(wd, 'case.log')): sys.exit(f'{cd} leg {leg}: the leg folder already holds outputs')
    legs = os.path.join(cd, 'relay_legs.json')                 # h24 covers the case and w_flexion, not the leg folders: the leg input must be the one the build gated
    if os.path.isfile(legs):
        want = (json.load(open(legs)).get('legs') or {}).get(leg, {}).get('restart_sha256')
        if want != h24_preflight.sha(os.path.join(wd, 'restart.feb')): sys.exit(f'{cd} leg {leg}: restart.feb is not the input recorded by the build (relay_legs.json)')
    sha0 = h24_preflight.sha(arch)
    lock = open(os.path.join(P, 'human_study', '.cpu_launch.lock'), 'w'); fcntl.flock(lock, fcntl.LOCK_EX)
    busy = cpu_busy(); usable = [c for c in sorted(busy, key=busy.get) if busy[c] < 0.10 and c not in claimed_cores()]
    if len(usable) < ncores: sys.exit(f'only {len(usable)} idle cores')
    cores = sorted(usable[:ncores])
    libs = ':'.join([os.path.join(P, 'third_party/mkl/lib'), os.path.join(P, 'third_party/cuda/lib')])
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), OMP_NUM_THREADS=str(ncores), MKL_NUM_THREADS=str(ncores),
               LD_LIBRARY_PATH=libs, KMP_STACKSIZE='1G', OMP_STACKSIZE='1G', **{k: str(v) for k, v in (prm.get('restart_env') or {}).items()})
    shutil.copy(plot, os.path.join(wd, 'case.xplt'))            # the restart appends to the plot file named in the archive (case.xplt in its own folder)
    cmd = command(cores, h47.FEBIO_FRIC, h47.CNF)
    t0 = time.time(); open(os.path.join(cd, 'started_at' + sfx), 'w').write(str(t0))
    json.dump(dict(cmd=cmd, env={k: env[k] for k in env if k.startswith(('BIOCAGE_', 'CUDA_', 'OMP_'))}, febio=h47.FEBIO_FRIC,
                   febio_sha256=h24_preflight.sha(h47.FEBIO_FRIC), lib_sha256=h24_preflight.sha(os.path.join(P, 'third_party/FEBio/cbuild_fric/lib/libfebiomech.so')),
                   leg=leg, archive=os.path.relpath(arch, P), archive_sha256=sha0, plot_source=os.path.relpath(plot, P), plot_source_bytes=os.path.getsize(plot),
                   solver_plugin=h24_preflight.solver_plugin(h47.CNF)), open(os.path.join(cd, 'launch' + sfx + '.json'), 'w'), indent=1)
    p = subprocess.Popen(cmd, cwd=wd, env=env, stdout=subprocess.DEVNULL, stderr=open(os.path.join(cd, 'stderr' + sfx + '.log'), 'w'))
    print(f'started {os.path.relpath(cd, P)} leg {leg} on GPU {gpu}, cores {cores[0]}..{cores[-1]}, env {prm.get("restart_env")}', flush=True)
    time.sleep(3); fcntl.flock(lock, fcntl.LOCK_UN)
    p.wait(); wall = time.time() - t0
    lg = os.path.join(wd, 'case.log'); txt = open(lg, errors='ignore').read() if os.path.exists(lg) else ''
    err = open(os.path.join(cd, 'stderr' + sfx + '.log'), errors='ignore').read(); drops = err.count('CRSSparseMatrix::add')
    new = [f for f in glob.glob(os.path.join(wd, '*.dmp')) if os.path.getmtime(f) >= t0 - 1]
    dump = None
    if len(new) == 1:
        dump = dict(written_as=os.path.basename(new[0]), bytes=os.path.getsize(new[0])); os.replace(new[0], os.path.join(wd, 'leg_end.dmp'))
    conv = [float(v) for v in re.findall(r'converged at time : ([0-9.eE+-]+)', txt)]
    res = dict(exit=p.returncode, normal='N O R M A L' in txt[-4000:], wall_s=round(wall, 1), gpu=gpu, cores=ncores, core_h=round(ncores * wall / 3600, 3),
               gpu_h=round(wall / 3600, 3), profile_drops=drops, valid=(drops == 0), n_converged=len(conv), t_last=max(conv) if conv else None,
               dump=dump, n_new_checkpoints=len(new), dump_ok=bool(dump) and 'N O R M A L' in txt[-4000:],
               archive_unchanged=h24_preflight.sha(arch) == sha0, restart_point_lines=[l.strip() for l in txt.splitlines() if 'Restart point created' in l][-2:],
               env_lines=[l.strip() for l in txt.splitlines() if 'BIOCAGE patch 7' in l][:6],
               stick_memory_logged=any('stick_memory = 1' in l for l in txt.splitlines() if 'BIOCAGE patch 7' in l))
    json.dump(res, open(os.path.join(cd, 'resources' + sfx + '.json'), 'w'), indent=1); print(os.path.relpath(cd, P), leg, res, flush=True)
    open(os.path.join(cd, 'done' + sfx), 'w').write(str(time.time()))


if __name__ == '__main__':
    if len(sys.argv) < 5: sys.exit(__doc__)
    run(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], *(sys.argv[5:6]))
