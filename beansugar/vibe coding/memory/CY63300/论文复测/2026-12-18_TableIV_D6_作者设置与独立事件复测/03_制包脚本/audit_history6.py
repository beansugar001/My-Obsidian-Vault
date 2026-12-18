from pathlib import Path as P
import csv,shutil,json,hashlib
e=P('TIV_D6/engine')
h=P((e/'history_source.txt').read_text(encoding='utf8').splitlines()[0])
assert hashlib.sha256(h.read_bytes()).hexdigest()==(e/'history_source.txt').read_text(encoding='utf8').splitlines()[1]
b=P('d6history');b.mkdir(exist_ok=True)
reports=[]
for v in csv.DictReader((e/'history.csv').open(encoding='utf-8-sig')):
 if v['bench']!='exp05_hfree_df_n1000' and not v['bench'].endswith('_trap_n10000'):continue
 logs=list(h.parent.parent.rglob(v['log_file']));assert len(logs)==1
 p=logs[0]
 q=dict(s.split('=',1) for s in next(t for t in p.read_text(errors='replace').splitlines() if t.startswith('T4_RESULT,')).split(',')[1:])
 assert all(v[k]==val for k,val in q.items())
 assert q['faults']==q['n_ops'] and q['pass']=='1' and q['xz']==q['commits_ls']=='0'
 shutil.copy(p,b)
 reports.append(dict(file=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),**q))
assert len(reports)==5
(b/'核对.json').write_text(json.dumps(reports,indent=2))
print('historical log rows',len(reports))

