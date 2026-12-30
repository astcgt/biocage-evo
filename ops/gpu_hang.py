#!/usr/bin/env python3
"""Is the GPU driver of this machine hung? Read from /proc only: this program never asks a card.

Why: on 2026-12-30 from about 14:53 every card query on this machine (nvidia-smi, and all that call it) stopped in the uninterruptible state D and
could not be ended; the solver of the lane p094 stood in state D too. In that state a new card query only adds one more stuck process, and a signal
sent to the solver stays pending and ends it the moment the driver lets go. So: while the driver is hung, nothing of this repository asks a card,
and the hourly foreman pass (which takes an inventory of the cards and restarts work it reads as hung) does not start.

Hung = a process of this account named nvidia-smi is in state D on two looks 10 s apart with the same CPU time. (A solver in state D alone is not
taken as the sign: a solver waits on disk in state D for short moments in normal work.)

usage:
  python ops/gpu_hang.py check      print what is stuck; exit code 0 = not hung, 3 = hung
  python ops/gpu_hang.py hold       while hung: keep the time stamp work/agents/foreman/last_run fresh, so that ops/evo_daemon.sh does not start a
                                    foreman pass; ends by itself after two looks 10 min apart without a stuck query
                                    (tmux new -d -s evo_foreman_hold "python ops/gpu_hang.py hold"; to let the foreman run: tmux kill-session -t evo_foreman_hold)
"""
import os, sys, glob, time

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAST = os.path.join(EVO, 'work/agents/foreman/last_run')
LOG = os.path.join(EVO, 'work/ops/gpu_hang.log')


def look(names=('nvidia-smi',)):
    """{pid: (name, CPU ticks)} of this account's processes with one of the names that are in state D now. Reads /proc/<pid>/stat only."""
    uid = os.getuid(); out = {}
    for d in glob.glob('/proc/[0-9]*'):
        try:
            if os.stat(d).st_uid != uid: continue
            s = open(d + '/stat').read(); comm = s[s.index('(') + 1:s.rindex(')')]; f = s[s.rindex(')') + 2:].split()
            if f[0] == 'D' and comm in names: out[int(d[6:])] = (comm, int(f[11]) + int(f[12]))
        except (OSError, ValueError, IndexError): pass
    return out


def stuck(gap=10):
    """card queries of this account that stand in state D on two looks with the same CPU time -> {pid: (name, ticks)}; {} = not hung"""
    a = look()
    if not a: return {}
    time.sleep(gap); b = look()
    return {p: v for p, v in b.items() if a.get(p) == v}


def say(t):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {t}"; print(line, flush=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True); open(LOG, 'a').write(line + '\n')


if __name__ == '__main__':
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    if step == 'check':
        s = stuck(); sol = look(('febio4',))
        print(f"hung: {len(s)} card queries of this account stand in state D ({sorted(s)}); solvers in state D now: {sorted(sol)}" if s else f'not hung (no stuck card query of this account); solvers in state D now: {sorted(sol)}')
        sys.exit(3 if s else 0)
    if step == 'hold':
        say('hold: no foreman pass while card queries of this account stand in state D'); clear = 0
        while clear < 2:
            s = stuck()
            if s: clear = 0; os.utime(LAST, None) if os.path.exists(LAST) else open(LAST, 'w').close(); say(f'hung ({len(s)} stuck card queries): work/agents/foreman/last_run made fresh')
            else: clear += 1; say(f'no stuck card query (look {clear} of 2)')
            time.sleep(600)
        say('hold ended: the foreman pass may start again (at the latest one hour after the last fresh time stamp)'); sys.exit(0)
    print(__doc__); sys.exit(2)
