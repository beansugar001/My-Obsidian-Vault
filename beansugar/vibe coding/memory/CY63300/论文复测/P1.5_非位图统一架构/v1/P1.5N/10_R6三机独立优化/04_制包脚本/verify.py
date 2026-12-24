import csv,zipfile,hashlib,json,sys,os,shutil,tempfile,io
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
p=Path(sys.argv[1]).resolve()
g=p.name
sys.path.insert(0,str(p/'engine/common'))
import dispatch,collector
def read(f):return f.read_text(encoding='utf8')
def js(f):return json.loads(read(f))
assert dispatch.env_check.verify_sha256sums()['ok']
assert not (p/'work'/g/'formal').exists()
arcs=sorted((p/'RETURN').glob('*.zip'))
assert len(arcs)==3
for f in arcs:
    with zipfile.ZipFile(f) as z:
        assert z.testzip()==None
        get=lambda n:z.read(f.stem+'/'+n)
        lines=get('SHA256SUMS.txt').decode().splitlines()
        assert len(lines)==len(z.namelist())-1
        for line in lines:
            h,name=line.split('  ',1)
            assert sha(get(name))==h
        summary=json.loads(get('summary.json'))
        assert summary['package']==g and summary['status']=='SMOKE_ONLY' and len(summary['rows'])==2
        assert summary['input_sha256']==sha((p/'SHA256SUMS.txt').read_bytes())
        rows=list(csv.DictReader(io.StringIO(get('comparison.csv').decode('utf-8-sig'))))
        assert len(rows)==(2 if g=='R6C' else 1)
        for r in rows:assert r['阶段']=='smoke' and r['双指标验收']=='仅诊断'
        assert all(r['status']=='PASS' for r in summary['rows'])
        for t in dispatch.tasks:
            d='work/smoke/runs/'+t['id']+'/'
            assert get(d+'ram.txt') and b'BENCH_END ' in get(d+'run.txt')
            assert t['id']+'_diag.hex' in get(d+'go.f').decode()
            assert ('R6_POP=1' in get(d+'x.f').decode())==t['pop']
print(g,'verified automatic, resumed smoke and manual collection',rows)
entries=js(p/'work'/g/'smoke/state.json')['tasks']
for t in dispatch.tasks:
    r=entries[t['id']]
    assert r['details']['pc_reference']=='PASS'
    assert r['within_5pct']==None
    dr=next((p/'manual').glob(t['id']+'_full_*/runs/'+t['id']))
    assert '/images/'+t['img']+'.hex' in read(dr/'go.f') and '_diag' not in read(dr/'go.f')
    assert ('R6_POP=1' in read(dr/'x.f'))==t['pop']
    try:collector.replay(t,p/'work'/g/'smoke',False,r)
    except ValueError:pass
    else:raise AssertionError('short accepted as formal')
# Verify default and recovery scheduling. Guard stops before the formal simulator.
root=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(dir=root) as tmp:
    shadow=Path(tmp).relative_to(Path.cwd())
    folder=shadow/'work'/g/'smoke'
    folder.mkdir(parents=True)
    for file in (p/'work'/g/'smoke').rglob('*'):
        if file.is_file() and 'temp' not in file.parts and 'xsim.dir' not in file.parts:
            dest=folder/file.relative_to(p/'work'/g/'smoke')
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(file,dest)
    dispatch.ROOT=shadow
    old=dispatch.run_stage
    triggered=[]
    dispatch.collector.collect=lambda *args: 'INCOMPLETE'
    def guard(group,selected,stage,mode,env,workers):
        if stage=='smoke':return old(group,selected,stage,mode,env,workers)
        triggered.append((mode,[t['id'] for t in selected],workers))
        return False
    dispatch.run_stage=guard
    def blocked(*args):raise RuntimeError("unexpected launch")
    dispatch.execute_task=blocked
    for mode in ['start','recover']:
        sys.argv=['dispatch.py','--mode',mode]
        assert dispatch.main()==3
        assert triggered[-1][:2]==(mode,[t['id'] for t in dispatch.tasks])
    print('dry run stopped at formal boundary',triggered)
    path=folder/'runs'/dispatch.tasks[0]['id']/'run.txt'
    path.write_text('truncated QA copy')
    s=dispatch.load(folder)
    dispatch.check_saved(folder,s)
    assert [s['tasks'][t['id']]['status'] for t in dispatch.tasks]==['FAIL','PASS']
    print('damaged copy rejected, intact peer preserved')
