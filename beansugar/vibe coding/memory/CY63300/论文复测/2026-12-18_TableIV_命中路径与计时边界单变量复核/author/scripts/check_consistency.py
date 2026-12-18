"""Cross-check invariants in an aggregated raw CSV."""
import csv, sys
path=sys.argv[1]
errors=[]
with open(path,newline='',encoding='utf-8') as f:
    rows=(line for line in f if not line.lstrip().startswith('#'))
    for n,r in enumerate(csv.DictReader(rows),2):
        it=int(r.get('iterations') or 0); hit=int(r.get('mc_hit') or 0); miss=int(r.get('mc_miss') or 0)
        if r.get('test','').startswith(('checked_load','ldmeta','metacache')) and hit+miss not in (0,it):
            errors.append(f'line {n}: hit+miss={hit+miss}, iterations={it}')
        if int(r.get('pass') or 0)!=1: errors.append(f'line {n}: test failed: {r.get("test")}')
if errors:
    print('\n'.join(errors)); raise SystemExit(1)
print('consistency checks passed')
