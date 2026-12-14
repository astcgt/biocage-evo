"""FEBio-only: the e04 read-out of FEBio window directories, as the judge of the second V20 registration will see it (the same
call as the 'febio' block of v19_plot.py gpufe), next to the numbers of v20b_ref_check.py. No gpufe run, nothing is written
into the FEBio directories. It shows that the facts table of the registration and the judge read the same numbers, and at
which time a window that does not reach the target is read.

usage: v20b_febio_e04.py <tag> <refprefix> <FEBio window dir> [<FEBio window dir> ...]     -> v20b_febio_e04_<tag>.json
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, 'methods')); sys.path.insert(0, ROOT)
import e04_dislocation as e4
tag, REF = sys.argv[1], sys.argv[2]; rep = dict(prov=provenance(), windows={}); same = True
for cd in sys.argv[3:]:
    cd = os.path.abspath(cd); d = os.path.basename(os.path.dirname(cd)).split('_')[0]; w = os.path.basename(cd)[2:]
    f = e4.main(cd)['windows'][w]; sch = json.load(open(os.path.join(cd, 'physio_schedule.json')))['windows'][0]
    ref = json.load(open(os.path.join(OUT, f'v20b_ref_{REF}_{d}_{w}.json')))
    r = dict(t=f['t'], target_reached=bool(f['target_reached']), M_at_target=f['M_at_target'], mu_squeeze=f['mu_squeeze'], N_total=f['N_total'],
             t_peak=sch['t_peak'], read_before_window_end=bool(not f['target_reached'] and f['t'] < sch['t_peak'] - 1e-6), n_invalid=len(f['eval']['invalid']),
             ref_reached=ref['reached'], ref_mu_squeeze=ref['mu_squeeze_readout'])
    r['same_as_ref'] = bool(r['target_reached'] == ref['reached'] and abs(r['mu_squeeze'] - ref['mu_squeeze_readout']) <= 1e-12)
    same &= r['same_as_ref']; rep['windows'][f'{d}_{w}'] = r
    print(d, w, 't %.5f reached %s M %.2f mu %.6f' % (r['t'], r['target_reached'], r['M_at_target'], r['mu_squeeze']), 'same as ref', r['same_as_ref'], 'read before window end', r['read_before_window_end'])
rep['all_same_as_ref'] = bool(same); rep['read_before_window_end'] = [k for k, r in rep['windows'].items() if r['read_before_window_end']]
print('all same as ref', same, 'read before window end', rep['read_before_window_end']); print(save('v20b_febio_e04_' + tag, rep))
