"""Status of the gpufe verification items from ONE file (results/gpufe_verify/status.json) and a consistency check of the
records against it. Prints the count sentence that every record must use (English and Chinese).
--check: (1) every PASSED item and every registered run has a conclusion audit that exists and whose verdict line equals
the registered verdict; a PASSED item with a registered verdict that is not 通過 must carry a caveat (it becomes part of the
count sentence), (2) the status cell of each item's row in results/gpufe_verify/VERIFICATION.md starts with the
status word of the file, (3) VERIFICATION.md contains the count sentence, (4) when the file carries 'closed': every item that
is not PASSED and is a gpufe item carries 'accepted' (a text of at least 40 characters with a date; the check cannot tell
whether the text is true), the block has all its fields, both restriction texts say that R04 stays, and VERIFICATION.md
contains the closing sentence. An item that keeps OPEN or DEV after a registered check that was not passed is marked * in
the third line. Closing by acceptance ends the work; it does not lift the restriction. Exit code 1 when a check fails.
usage: python gpufe/verify/status.py [--check]"""
import os, re, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); V = os.path.join(ROOT, 'results/gpufe_verify')
S = json.load(open(os.path.join(V, 'status.json'))); it = S['items']; sub = S['sub_items']
key = lambda k: int(re.sub(r'\D', '', k))
passed = sorted((k for k, v in it.items() if v['status'] == 'PASSED'), key=key); subp = sorted(k for k, v in sub.items() if v['status'] == 'PASSED')
failed = sorted((k for k, v in it.items() if v['status'].startswith('FAILED')), key=key)
en = (f"Of the {len(it)} numbered items {len(passed)} passed in full ({', '.join(passed)})" + (f" and {len(subp)} sub-item{'s' if len(subp) > 1 else ''} passed ({', '.join(subp)})" if subp else ''))
zh = f"{len(it)} 個編號裡 {len(passed)} 個全過（{'、'.join(passed)}）" + (f"，另有子項 {'、'.join(subp)} 通過" if subp else '') + (f"；{'、'.join(failed)} 有不通過的部分" if failed else '')
cav = [k for k in passed if it[k].get('caveat')]                      # a passed item with a history that every record must state
if cav: en += '; ' + '; '.join(f"{k}: {it[k]['caveat']}" for k in cav); zh += '；' + '；'.join(f"{k}：{it[k]['caveat_zh']}" for k in cav)
cavs = [k for k in subp if sub[k].get('caveat')]                      # a passed sub-item with a proviso written in its registration
if cavs: en += '; ' + '; '.join(f"{k}: {sub[k]['caveat']}" for k in cavs); zh += '；' + '；'.join(f"{k}：{sub[k]['caveat_zh']}" for k in cavs)
regfail = sorted((k for k, v in it.items() if v['status'] in ('OPEN', 'DEV') and any(r['item'] == k and r['verdict'] == '不通過' for r in S['registered'])), key=key)
if regfail: zh += f"；{'、'.join(regfail)} 的狀態字照註冊維持 OPEN，但有一次註冊檢查不通過"     # the word alone would hide a registered failure
print(en); print(zh); print('not passed or open:', ', '.join(f"{k} {v['status']}{'*' if k in regfail else ''}" for k, v in sorted(it.items(), key=lambda kv: key(kv[0])) if v['status'] != 'PASSED'))
acc = [k for k, v in sorted(it.items(), key=lambda kv: key(kv[0])) if v.get('accepted')]          # a failure the PI accepted in writing (plan section 8)
if acc: print('failure accepted in writing by the PI:', '; '.join(f"{k}: {it[k]['accepted']}" for k in acc))
NEED = ('date', 'accepted_by', 'accepted_by_zh', 'restriction_kept', 'restriction_kept_zh')
CL = S.get('closed'); CLBAD = 'closed' in S and not (isinstance(CL, dict) and all(str(CL.get(x, '')).strip() for x in NEED))
if CLBAD: CL = None
rest = [k for k, v in sorted(it.items(), key=lambda kv: key(kv[0])) if v['status'] not in ('PASSED', 'NOT_GPUFE')]
if CL:                                                                # closed: the two sentences every record uses
    en_c = (f"closed: {CL['date']}; {len(passed)} of the {len(it)} numbered items passed in full; {len(rest)} gpufe items ({', '.join(rest)}) ended as "
            f"unfinished or not passed, {CL['accepted_by']}; the solver is not verified; {CL['restriction_kept']}")
    zh_c = (f"結案：{CL['date']}；{len(it)} 個編號裡 {len(passed)} 個全過；{len(rest)} 個 gpufe 項目（{'、'.join(rest)}）以「未完成或未通過」結束，{CL['accepted_by_zh']}；"
            f"求解器沒有通過驗證；{CL['restriction_kept_zh']}")
    print(en_c); print(zh_c)
if '--check' not in sys.argv: raise SystemExit(0)
bad = []
def verdict_of(p):
    m = re.search(r'\*\*判定\*\*：(\S+)', open(os.path.join(ROOT, p), encoding='utf-8').read()); return m.group(1) if m else None
for k, v in list(it.items()) + list(sub.items()):
    if v['status'] == 'PASSED' and not (v.get('audit') and os.path.exists(os.path.join(ROOT, v['audit'])) and verdict_of(v['audit']) == '通過'): bad.append(f'{k}: PASSED without a passing conclusion audit')
for k in passed:                                                      # passed, but a registered run of the item was not: needs the caveat
    if any(r['item'] == k and r['verdict'] != '通過' for r in S['registered']) and not (it[k].get('caveat') and it[k].get('caveat_zh')): bad.append(f'{k}: PASSED with a registered verdict that is not 通過, and no caveat')
for r in S['registered']:
    if not os.path.exists(os.path.join(ROOT, r['audit'])): bad.append(f"{r['name']}: audit file missing")
    elif verdict_of(r['audit']) != r['verdict']: bad.append(f"{r['name']}: audit verdict {verdict_of(r['audit'])} != {r['verdict']}")
txt = open(os.path.join(V, 'VERIFICATION.md'), encoding='utf-8').read(); rows = {}
for line in txt.splitlines():
    c = [x.strip() for x in line.split('|')]
    if len(c) > 5 and re.fullmatch(r'V\d+[ab]?(-V\d+)?', c[1]): rows[c[1]] = c[4]
WORD = dict(PASSED='PASSED', OPEN='OPEN', DEV='DEV', NOT_GPUFE='not a gpufe item', FAILED_PART='part', FAILED='FAILED')
for k, v in list(it.items()) + list(sub.items()):
    cell = rows.get(k)
    if cell is None:
        for rk, rv in rows.items():
            m = re.fullmatch(r'V(\d+)-V(\d+)', rk)
            if m and int(m.group(1)) <= key(k) <= int(m.group(2)): cell = rv
    if cell is None and k + 'a' in rows: cell = rows[k + 'a']           # V2 is listed as V2a / V2b
    if cell is None: bad.append(f'{k}: no row in VERIFICATION.md'); continue
    if not cell.startswith(WORD[v['status']]): bad.append(f"{k}: status {v['status']} but the row starts with '{cell[:30]}'")
if re.sub(r'\s+', ' ', en) not in re.sub(r'\s+', ' ', txt): bad.append('VERIFICATION.md does not contain the count sentence: ' + en)
if CLBAD: bad.append('closed: the block is empty or lacks one of ' + ', '.join(NEED))
if not S['restriction'].startswith('R04 stays'): bad.append('restriction: the text no longer begins with "R04 stays"')
if not CL and re.search(r'closed: \d{4}-\d{2}-\d{2}', txt): bad.append('VERIFICATION.md carries a closing sentence, but status.json has no valid closed block')
if CL:
    if 'R04 stays' not in CL['restriction_kept']: bad.append('closed: restriction_kept does not say that R04 stays')
    for k in rest:                                                   # an acceptance is a text with a date, not a mark
        a = (it[k].get('accepted') or '').strip()
        if len(a) < 40 or not re.search(r'\d{4}-\d{2}-\d{2}', a): bad.append(f'{k}: closed, but neither PASSED nor accepted in writing (an acceptance text with its date)')
    if re.sub(r'\s+', ' ', en_c) not in re.sub(r'\s+', ' ', txt): bad.append('VERIFICATION.md does not contain the closing sentence: ' + en_c)
print('CHECK', 'FAIL' if bad else 'ok', *bad, sep='\n  ' if bad else ' '); raise SystemExit(1 if bad else 0)
