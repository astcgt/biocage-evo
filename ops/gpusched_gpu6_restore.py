#!/usr/bin/env python3
"""Put GPU 6 back into the shared scheduler settings (~/.config/gpusched/config.json) when its reason has ended.

Why this exists: on 2026-12-30 14:32 the foreman pass took 6 out of `gpus` and `gpus_preferred` of the account-wide settings (note key
`_foreman_20261230_1435`, backup config.json.bak_foreman_20261230_1435), to keep jobs of the shared scheduler off the card of the lane
biocage_cyc24_p094 after the lane p110 lost its solver to an allocation failure on a shared card. The note says "put 6 back when the lane ends",
and nothing did that. The settings file belongs to every project of the account, so the way back is a program with one narrow edit, not a memory.

What it does, and only when ALL of these hold:
  - the note key of the foreman's edit is still in the settings (else somebody already dealt with it: no edit);
  - the tmux session of the lane is gone (three looks, 20 s apart);
  - no process of this account computes on GPU 6 (another lane on that card has the same exposure);
  - the file ~/.config/gpusched/KEEP_GPU6_OUT does not exist (the PI's or anybody's stop: `touch` it to keep 6 out).
Then: read the settings as they are NOW, add 6 to the two lists if it is missing (sorted), take the note key out, keep every other key and value
as found (another project may have changed the file since), copy the file as it was to config.json.bak_restore_<time>, and write in one step.
It never copies the old backup over the file.

usage:
  python ops/gpusched_gpu6_restore.py check       say what holds now; no edit
  python ops/gpusched_gpu6_restore.py once        one look; edit if everything holds
  python ops/gpusched_gpu6_restore.py wait        look every 5 min until the edit is done or is no longer needed
                                                  (tmux new -d -s evo_gpu6_restore "python ops/gpusched_gpu6_restore.py wait")
  python ops/gpusched_gpu6_restore.py selftest    the edit on a stand-in file; the conditions on the real machine, no edit
"""
import os, sys, json, time, shutil, subprocess

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(EVO, 'ops'))
CFG = os.path.expanduser('~/.config/gpusched/config.json')
KEEP = os.path.expanduser('~/.config/gpusched/KEEP_GPU6_OUT')
NOTE = '_foreman_20261230_1435'
SESSION = 'biocage_cyc24_p094'
GPU = 6
LOG = os.path.join(EVO, 'work/ops/gpusched_gpu6_restore.log')


def say(t):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {t}"; print(line, flush=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True); open(LOG, 'a').write(line + '\n')


def gone(returncode, stderr):
    """reading of one `tmux has-session`: True = alive, False = gone, None = a doubt. Gone only on the two plain answers of tmux; any other error is a doubt."""
    if returncode == 0: return True
    e = (stderr or '').lower()
    return False if ("can't find session" in e or 'no server running' in e) else None


def session_alive(name):
    """True / False; None when tmux cannot be asked or answers anything else (taken as alive: no edit on a doubt)"""
    try: r = subprocess.run(['tmux', 'has-session', '-t', '=' + name], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired): return None
    return gone(r.returncode, r.stderr)


def own_on_gpu(gpu):
    """process ids of this account that compute on the card; None when the card cannot be asked (no edit on a doubt)"""
    try:
        import gpu_hang
        if gpu_hang.stuck(): return None      # the driver is hung (2026-12-30): a card query would stop in state D and never return; no query, no edit
    except ImportError: return None
    try: r = subprocess.run(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader', '-i', str(gpu)], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired): return None
    if r.returncode: return None
    own = []
    for p in r.stdout.split():
        try:
            if os.stat(f'/proc/{int(p)}').st_uid == os.getuid(): own.append(int(p))
        except (OSError, ValueError): pass
    return own


def state(cfg=CFG, session=SESSION, gpu=GPU, looks=3, gap=20):
    """-> (what to do, why): 'done' (nothing to restore), 'wait', 'restore'"""
    try: C = json.load(open(cfg))
    except (OSError, ValueError) as e: return 'wait', f'the settings cannot be read ({str(e)[:80]}): no edit'
    if NOTE not in C: return 'done', f"the note key {NOTE} is not in the settings: somebody dealt with it (gpus {C.get('gpus')}, gpus_preferred {C.get('gpus_preferred')}); no edit"
    if os.path.exists(KEEP): return 'wait', f'{KEEP} exists: {gpu} stays out'
    for k in range(looks):
        a = session_alive(session)
        if a is not False: return 'wait', f"the tmux session {session} is {'alive' if a else 'not readable'}"
        if k < looks - 1: time.sleep(gap)
    own = own_on_gpu(gpu)
    if own is None: return 'wait', f'GPU {gpu} cannot be asked for its processes'
    if own: return 'wait', f'the session {session} is gone, but processes of this account still compute on GPU {gpu}: {own}'
    return 'restore', f'the session {session} is gone and no process of this account computes on GPU {gpu}'


def restore(cfg=CFG, gpu=GPU):
    """the one narrow edit; returns what changed"""
    raw = open(cfg).read(); C = json.loads(raw); before = {k: C.get(k) for k in ('gpus', 'gpus_preferred')}
    if NOTE not in C: return dict(changed=False, why='no note key')
    for k in ('gpus', 'gpus_preferred'):
        if isinstance(C.get(k), list) and gpu not in C[k]: C[k] = sorted(C[k] + [gpu])
    note = C.pop(NOTE); bak = f"{cfg}.bak_restore_{time.strftime('%Y%m%d_%H%M%S')}"; shutil.copy2(cfg, bak)
    tmp = cfg + '.tmp_restore'; json.dump(C, open(tmp, 'w'), indent=2, ensure_ascii=False); open(tmp, 'a').write('\n'); os.replace(tmp, cfg)
    return dict(changed=True, before=before, after={k: C.get(k) for k in ('gpus', 'gpus_preferred')}, note_taken_out=note[:200], file_as_it_was=bak)


def once():
    what, why = state()
    if what != 'restore': say(f'{what}: {why}'); return what
    r = restore(); say(f"restored: {why}; {r['before']} -> {r['after']}; the file as it was: {r['file_as_it_was']}")
    try: open(os.path.join(EVO, 'work/ops/foreman_actions.log'), 'a').write(f"{time.strftime('%Y-%m-%d %H:%M')} ops/gpusched_gpu6_restore.py (a program, not the foreman pass): GPU {GPU} put back into gpus and gpus_preferred of ~/.config/gpusched/config.json, note key {NOTE} taken out; {why}\n")
    except OSError: pass
    return 'done'


def selftest():
    import tempfile
    c = {}; d = tempfile.mkdtemp(prefix='gpu6_'); f = os.path.join(d, 'config.json')
    import hashlib
    real0 = hashlib.sha256(open(CFG, 'rb').read()).hexdigest(); n0 = sorted(os.listdir(os.path.dirname(CFG)))
    try:
        base = dict(_note='x', gpus=[0, 1, 2, 3, 4, 5], gpu_max_util=25, gpus_preferred=[3, 4, 5], gpu_workers=12)
        json.dump(dict(base, **{NOTE: 'why', 'gpu_workers': 14, 'new_key_of_another_project': [1]}), open(f, 'w'))      # another project changed a value and added a key since the foreman's edit
        r = restore(f); C = json.load(open(f))
        c['the_edit_adds_6_to_both_lists_takes_the_note_out_and_keeps_everything_else'] = (r['changed'] and C == dict(base, gpus=[0, 1, 2, 3, 4, 5, 6], gpus_preferred=[3, 4, 5, 6], gpu_workers=14, new_key_of_another_project=[1])
                                                                                         and json.load(open(r['file_as_it_was']))[NOTE] == 'why' and not os.path.exists(f + '.tmp_restore'))
        r2 = restore(f); c['a_second_call_changes_nothing'] = not r2['changed'] and json.load(open(f)) == C
        json.dump(dict(base, gpus=[0, 1, 2, 3, 4, 5, 6], **{NOTE: 'why'}), open(f, 'w')); restore(f); C3 = json.load(open(f))
        c['a_list_that_already_holds_6_is_left_as_it_is'] = C3['gpus'] == [0, 1, 2, 3, 4, 5, 6] and C3['gpus_preferred'] == [3, 4, 5, 6]
        json.dump(base, open(f, 'w')); c['no_note_key_means_done_without_an_edit'] = state(f)[0] == 'done' and json.load(open(f)) == base
        json.dump(dict(base, **{NOTE: 'why'}), open(f, 'w')); real = session_alive(SESSION)
        c['a_live_lane_session_means_wait'] = state(f, looks=1)[0] == 'wait' if real else True
        c['a_missing_session_is_read_as_gone_and_a_live_one_as_alive'] = session_alive('no_such_session_of_this_test') is False and (session_alive('evo_daemon') in (True, False))
        c['only_the_two_plain_answers_of_tmux_mean_gone'] = ([gone(0, ''), gone(1, "can't find session: x"), gone(1, 'no server running on /tmp/x'), gone(1, 'error connecting to /tmp/x (Permission denied)'), gone(1, ''), gone(127, 'tmux: not found')]
                                                             == [True, False, False, None, None, None])
        import gpu_hang
        if gpu_hang.stuck():      # no card is asked while the driver is hung: the two checks that need a card are left out, and the test says so
            w = state(f, session='no_such_session_of_this_test', looks=1); c['with_a_hung_driver_no_card_is_asked_and_the_answer_is_wait'] = own_on_gpu(GPU) is None and w[0] == 'wait' and 'cannot be asked' in w[1]
        else:
            own = own_on_gpu(GPU); w = state(f, session='no_such_session_of_this_test', looks=1)
            c['a_gone_session_with_an_own_process_on_the_card_means_wait'] = (w[0] == 'wait' and 'still compute' in w[1]) if own else (w[0] == 'restore')
            c['the_card_can_be_asked'] = own is not None
        open(os.path.join(d, 'bad.json'), 'w').write('{'); c['settings_that_cannot_be_read_mean_wait'] = state(os.path.join(d, 'bad.json'))[0] == 'wait'
        c['the_real_settings_are_not_touched_by_the_test'] = hashlib.sha256(open(CFG, 'rb').read()).hexdigest() == real0 and sorted(os.listdir(os.path.dirname(CFG))) == n0
    finally: shutil.rmtree(d, ignore_errors=True)
    print(json.dumps(c, indent=1)); ok = all(c.values()); print('selftest', 'passed' if ok else 'NOT PASSED', f'({sum(c.values())} of {len(c)})'); return ok


if __name__ == '__main__':
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    if step == 'selftest': sys.exit(0 if selftest() else 1)
    if step == 'check': w = state(looks=1); print(f'{w[0]}: {w[1]}'); sys.exit(0)
    if step == 'once': once(); sys.exit(0)
    if step == 'wait':
        say(f'waiting: {GPU} goes back into the two lists of {CFG} when the session {SESSION} is gone and no process of this account computes on GPU {GPU}')
        last = None
        while True:
            what, why = state()
            if what == 'restore': once(); break
            if what == 'done': say(f'done: {why}'); break
            if why != last: say(f'wait: {why}'); last = why
            time.sleep(300)
        sys.exit(0)
    print(__doc__); sys.exit(2)
