"""Recheck extracted inputs and evidence, exercise both dispatch paths without running full jobs."""
import sys,os,json,copy,math,zipfile,hashlib,subprocess,csv,io
from pathlib import Path
from fractions import Fraction
from qa import checkzip

def single(base,name):
    d=base/'qa'/name
    sys.path.insert(0,str(d/'engine/common'))
    import dispatch as dp
    import collector as co
    assert dp.ROOT==d and dp.config['task_timeout_sec'] is None
    tasks=dp.tasks
    assert len(tasks)=={'R8A':4,'R8B':3,'R8C':4}[name]
    assert {t['id'] for t in tasks}=={'R8A':{'M0','M1','M2','M3'},'R8B':{'G6','G7','G8'},'R8C':{'S0','S1','S2','S3'}}[name]
    folder=d/'work'/name/'smoke'
    state=dp.load(folder)
    with zipfile.ZipFile(next(base.glob(name+'_*.zip'))) as z:
        checkzip(z,name)
        for entry in z.namelist():
            assert (d.parent/entry).read_bytes()==z.read(entry)
    for task in tasks:
        key=task['id']
        record=state['tasks'][key]
        assert dp.valid(folder,record)
        vals=co.replay(task,folder,True,record)['details']
        for i in vals['items']:
            assert i['both_in5'] is None and i['scope']=='DIAG'
            assert i['units']=={'R8A':10000,'R8B':2,'R8C':32768}[name]
            print(key,i['item'],i['cycles'],i['units'],i['cyc_per_unit'],i['perf_16mhz'])
            goal,rate={8:(10,'1.6'),10:(120,'0.133'),15:(260000,'61.5'),16:(220000,'72.7')}[i['item']]
            value=Fraction(i['cycles'],i['units'])
            speed=(16000000 if name=='R8B' else 16)/value
            assert abs(i['diff_pct']-100*(value/goal-1))<1e-6 and abs(i['rate_diff_pct']-100*(speed/Fraction(rate)-1))<1e-6
        bad=copy.deepcopy(record)
        bad['details']['items'][0]['cycles']+=1
        for smoke,rec in [(True,bad),(False,record)]:
            try:co.replay(task,folder,smoke,rec)
            except ValueError:pass
            else:raise ValueError('bad evidence accepted')
        tampered=copy.deepcopy(record)
        tampered['evidence']['runs/'+key+'/ram.txt']='0'*64
        assert not dp.valid(folder,tampered)
        assert all(it[2]=={'R8A':2000000,'R8B':400,'R8C':8192000}[name] for it in task['items'])
        if name=='R8A':
            from reference_math import checkpoints
            ref=checkpoints(key,10000,20)
            assert ref[-1]==task['check']['M2'] and (key!='M0' or ref[-1]==0x46d30985)
            assert json.loads((d/'engine/table08/sources'/key/'reference.json').read_text())==ref
        if name=='R8B':
            assert len((folder/'runs'/key/'per_call.csv').read_text().splitlines())==5
            assert vals['vals']['E0']==state['tasks']['G6']['details']['vals']['E0']
        if name=='R8C':
            assert vals['vals']['E0']==16 and vals['vals']['M2']==32768
            assert task['check']['E1']==4000
            if key in ['S2','S3']:
                assert vals['vals']['E3']==state['tasks']['S1']['details']['vals']['E3']
    # Keep the actual dispatch logic. Intercept at run_stage, before any full tool call.
    def stop(*args,**kw): raise RuntimeError('no simulation permitted here')
    dp.execute_task=stop
    dp.collector.collect=lambda *args: 'INCOMPLETE'
    for mode in ['start','recover']:
        for ok in [False,True]:
            stages=[]
            def observe(group,selected,stage,cmd,env,k):
                assert cmd==mode and group==name and selected==tasks and k==1
                stages.append(stage)
                return ok
            dp.run_stage=observe
            sys.argv=['dispatch.py','--mode',mode,'--max-workers','1']
            dp.main()
            assert stages==(['smoke','formal'] if ok else ['smoke'])
    assert not (d/'work'/name/'formal').exists()
    for tag,mode in [('01_START','start'),('03_RECOVER','recover'),('02_SMOKE','smoke'),('04_COLLECT','collect'),('05_STATUS','status')]:
        for ext in ['cmd','sh']:
            assert '--mode '+mode in (d/(tag+'.'+ext)).read_text()
        subprocess.run(['D:/git/Git/bin/bash.exe','-n',tag+'.sh'],cwd=d,check=True)
    print(name,'Bash syntax PASS, recalculated all diagnostic rates and cycle errors')
    print(name,'input, replay, reject tampering, formal gate, recovery and scale PASS')

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--single':
        single(Path(sys.argv[2]).resolve().parent.parent,Path(sys.argv[2]).name)
        sys.exit(0)
    for s in sys.argv[1:]:
        base=Path(s).resolve()
        if base.name in ['R8A','R8B','R8C']:
            dst=base.parent/(base.name+'_verify.log')
            with dst.open('wb') as log:
                rc=subprocess.call([sys.executable,'-B',__file__,'--single',str(base)],stdout=log,stderr=subprocess.STDOUT)
            print(dst.read_text(encoding='utf8',errors='replace')[-680:])
            assert rc==0
        else:
            for file in base.glob('R8*_*.zip'):
                key=file.name[:3]
                dst=base/'qa'/(key+'_verify.log')
                with dst.open('wb') as log:
                    rc=subprocess.call([sys.executable,'-B',__file__,'--single',str(base/'qa'/key)],stdout=log,stderr=subprocess.STDOUT)
                print(dst.read_text(encoding='utf8',errors='replace')[-680:])
                assert rc==0
