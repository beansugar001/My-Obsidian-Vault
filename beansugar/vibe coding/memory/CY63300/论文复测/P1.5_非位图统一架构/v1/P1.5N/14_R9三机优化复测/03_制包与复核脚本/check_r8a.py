import json,sys,zipfile,csv,io,hashlib
from pathlib import Path
from fractions import Fraction as F
from qa import checkzip
assert __debug__
z,wx=map(Path,sys.argv[1:3])
out=z/'13_R8三机优化复测'
orig=out/'01_发给同学/R8A_Basicmath.zip'
f=wx/'RETURN_R8A_FULL_DONE_20261224_124807_526115.zip'
base=Path('D:/CY_SIM/R8_QA/v2/qa/R8A')
stage=Path('D:/CY_SIM/R9_QA/r8a_recheck')
def save(p,b):
    p.parent.mkdir(exist_ok=True,parents=True)
    if not p.exists():
        with p.open('xb') as g:g.write(b)
    assert p.read_bytes()==b,p
with zipfile.ZipFile(orig) as a,zipfile.ZipFile(f) as b:
    checkzip(a,'R8A')
    checkzip(b,f.stem)
    for name in a.namelist():
        assert (base.parent/name).read_bytes()==a.read(name)
    def data(name):return b.read(f.stem+'/'+name)
    assert a.read('R8A/SHA256SUMS.txt')==data('inputs.txt')
    h=hashlib.sha256(data('inputs.txt')).hexdigest()
    tasks=json.loads(a.read('R8A/config/tasks.json'))['tasks']
    assert tasks==json.loads(data('tasks.json'))
    summary=json.loads(data('summary.json'))
    assert summary['input_sha256']==h and summary['status']=='FULL_DONE' and not summary['error']
    assert len(summary['rows'])==8 and all(i['status']=='PASS' for i in summary['rows'])
    metrics=list(csv.DictReader(io.StringIO(data('metrics.csv').decode('utf-8-sig'))))
    assert len(metrics)==8
    sys.path.insert(0,str(base/'engine/common'))
    import collector
    result={}
    rounds=['阶段,版本,轮次,开始,结束,周期,输出摘要']
    for s in ['smoke','formal']:
        pre='work/'+s+'/'
        state=json.loads(data(pre+'state.json'))
        assert state['inputs']==h
        for task in tasks:
            key=task['id']
            record=state['tasks'][key]
            assert record['status']=='PASS'
            d='runs/'+key+'/'
            for part in ['run.txt','ram.txt','x.f','e.f','go.f','compile.txt','elab.txt']:
                save(stage/s/d/part,data(pre+d+part))
            assert b'xsim v2025.1' in data(pre+d+'run.txt')
            r=collector.replay(task,stage/s,s=='smoke',record)['details']['items'][0]
            row,=[i for i in metrics if i['scope']==r['scope'] and i['task']==key]
            for field in ['cycles','units','diff_pct','rate_diff_pct','both_in5']:
                assert str(r[field] if r[field]!=None else '')==row[field]
            ram=data(pre+d+'ram.txt').splitlines()
            prev=0;trace=[]
            for i in range(1 if s=='smoke' else 20):
                idx=0xd000//4+i*3
                start,end,x=[int(q,16) for q in ram[idx:idx+3]]
                assert end>start>=prev
                prev=end;trace.append(x)
                rounds.append(f'{s},{key},{i+1},{start},{end},{end-start},{x:08x}')
            if key=='M2':reference=trace
            if key=='M3':assert trace==reference
            if s=='formal':
                assert r['units']==2000000
                cyc=F(r['cycles'],2000000)
                speed=16/cyc
                result[key]=dict(total=r['cycles'],cyc=float(cyc),mops=float(speed),dc=float(100*(cyc/120-1)),dr=float(100*(speed/F('0.133')-1)),passed=r['both_in5'])
assert [v['passed'] for v in result.values()]==[False,False,True,True]
dest=out/'05_正式回传/R8A/20261224_124807'
save(dest/f.name,f.read_bytes())
save(dest/'逐轮复算.csv',('\n'.join(rounds)+'\n').encode('utf-8-sig'))
save(dest/'复核.json',json.dumps(dict(source_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),package_id=h,version='Vivado 2025.1',results=result),indent=2).encode())
save(dest/'复核说明.md',('已核验回传 SHA-256、下发文件清单、正式镜像参数、起止计数器、RAM 与逐轮输出摘要。4 版各 20 轮、每轮 10 万次。M2 和 M3 全部 20 轮摘要一致，M3 查表每次比 M2 多 1.2 周期。M1 速率偏差 +5.48%，不计双达标。M2 与 M3 同属第 10 项，只计一次。\n').encode())
print(result)
