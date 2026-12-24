import sys,os,json,hashlib,zipfile,csv,subprocess as sp,tempfile
from pathlib import Path
t=Path(sys.argv[1])
work=t/'R6/work'
full=Path(sys.argv[2])
sys.path.insert(0,str(full/'engine/common'))
import validators,audit
def read(p):return p.read_text(encoding='utf8')
def sha(x):return hashlib.sha256(x).hexdigest()
def load(p):return json.loads(read(p))
lookup=load(full/'config/tasks.json')['tasks']
manifest=sha((full/'SHA256SUMS.txt').read_bytes())
files=list((t/'R6/RETURN').glob('*.zip'))
assert len(files)==20
for f in files:
    with zipfile.ZipFile(f) as z:
        assert z.testzip() is None
        prefix=z.namelist()[0].split('/')[0]+'/'
        for line in z.read(prefix+'SHA256SUMS.txt').decode().splitlines():
            h,n=line.split('  ',1)
            assert sha(z.read(prefix+n))==h
        s=json.loads(z.read(prefix+'summary.json'))
        assert s['stage']=='SMOKE' and s['overall_status']=='DONE' and s['input_sha256']==sha((t/'R6/SHA256SUMS.txt').read_bytes())
        assert s['counts']['PASS']==1
print('return zips verified',len(files))
for task in lookup:
    group=task['group']
    folder=work/group/'smoke/runs'/task['id']
    log=read(folder/'run.txt')
    if task['mode']=='bench':
        item=dict(task,**task['diagnostic'])
        result=validators.validate_bench(log,item,False)
        assert result['func_pass'],result
        audit.bench(result,item,log,folder,True)
        assert not validators.validate_bench(log,task,False)['func_pass'],'short as full'
        if item['pop']:
            try:audit.bench(result,item,log.replace('count=8192','count=8191'),folder,True)
            except ValueError:pass
            else:raise AssertionError('truncated op count accepted')
        print(group,[(v['cycles'],v['units'],v['diff_pct'],v['rate_diff_pct']) for v in result['details']['items']])
    else:
        result=validators.validate_irq(log,5,task['paper_p99'])
        audit.timing(result,task,log,folder,5,True)
        assert not validators.validate_irq(log,100000,task['paper_p99'])['func_pass']
        print(group,result['note'])
    if t.name=='v2':
        r=load(folder.parent.parent/'state.json')['tasks'][task['id']]
        for k,v in r['evidence'].items():
            assert sha((folder.parent.parent/k).read_bytes())==v
        assert r['details']==result['details']
        assert r['within_5pct']==None
from fractions import Fraction
for x,c in [(95,True),(105,True),(Fraction(949999,10000),False),(Fraction(1050001,10000),False)]:
    assert audit.diff(x,100)[1]==c
print('exact boundaries, non-mixing and opcode-count checks passed')
if t.name=='v2':
    att=list((t/'R6/manual').glob('ALT_*/result.json'))
    assert len(att)==1
    alt=load(att[0])
    assert alt['func_pass'] and alt['details']['pc_reference']=='PASS' and alt['details']['ops']==8192
    print('ALT',alt['details']['vals']['M5'],alt['note'])
