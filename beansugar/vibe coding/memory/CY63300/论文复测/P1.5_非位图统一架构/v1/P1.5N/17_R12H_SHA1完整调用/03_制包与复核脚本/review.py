"""Independently check evidence from R12H. No code loaded from returned archives."""
from pathlib import Path
import io,sys,zipfile,json,struct,csv,hashlib,re
from fractions import Fraction as F
if not __debug__:raise SystemExit('Run without -O')
def sha(x):return hashlib.sha256(x).hexdigest()
def read_zip(f,folder):
    z=zipfile.ZipFile(f)
    assert not z.testzip() and len(z.namelist())==len(set(z.namelist()))
    get=lambda k:z.read(folder+'/'+k)
    seen={'SHA256SUMS.txt'}
    for row in get('SHA256SUMS.txt').decode().splitlines():
        expected,k=row.split('  ',1)
        assert sha(get(k))==expected and k not in seen,k
        seen.add(k)
    assert set(z.namelist())=={folder+'/'+s for s in seen}
    return get
def replay(src,ret,diagonly=False):
    a=read_zip(src,'R12H');b=read_zip(ret,ret.stem)
    assert a('SHA256SUMS.txt')==b('inputs.txt') and a('build.json')==b('build.json')
    assert a('config/server.json')==b('server.json')
    assert json.loads(a('config/tasks.json'))['tasks']==json.loads(b('tasks.json'))
    assert sha(a('engine/table08/images/H0.bin'))=='b52db3aeaa2f7394bc4331cbeF69632008d83b87d677fa847870292f21eabba4'.lower()
    summary=json.loads(b('summary.json'))
    assert summary['package']=='R12H' and not summary['error'] and summary['input_sha256']==sha(b('inputs.txt'))
    assert summary['status']==('SMOKE_ONLY' if diagonly else 'FULL_DONE')
    table=lambda k:list(csv.DictReader(io.StringIO(b(k+'.csv').decode('utf-8-sig'))))
    items=table('metrics')
    compare=table('comparison')
    which=['smoke'] if diagonly else ['smoke','formal']
    assert len(items)==len(summary['rows'])==6*len(which) and len(compare)==4*len(which)
    seed=0x12345678
    raw=bytearray()
    for _ in range(8192):
        seed=(seed+0x01020304)&0xffffffff
        raw.extend((seed^0x55aa33cc).to_bytes(4,'big'))
    digest=hashlib.sha1(raw).digest()
    print(ret.name,sha(ret.read_bytes()),digest.hex())
    for stage in which:
        diag=stage=='smoke'
        n=1 if diag else 70
        for i in range(6):
            k='H'+str(i)
            st,=[s for s in summary['rows'] if s['stage']==stage and s['task']==k]
            assert st['status']=='PASS'
            spec,=[s for s in items if s['scope']==('DIAG' if diag else 'FULL') and s['task']==k]
            run=lambda file:b('work/'+stage+'/runs/'+k+'/'+file).decode(errors='replace')
            txt=run('run.txt')
            rom='/images/'+k+('_diag' if diag else '')+'.hex '
            assert txt.count('BENCH_END ')==1 and 'R6_OPS count=0' in txt and rom in txt and rom in run('go.f')
            assert 'BASE_MODE' in run('x.f') and '-runall' in run('go.f')
            assert not re.search('^(?:ERROR|FATAL|SIM_FAIL|SIM_TIMEOUT)',txt,re.M|re.I)
            v=dict((m,int(val,16)) for m,val in re.findall(r'\b([ME]\d+)=(\w{8})',txt))
            mem=[int(t,16) for t in run('ram.txt').split()]
            assert len(mem)==16384 and len(v)==32
            for tag,offset in [('M',15360),('E',15424)]:
                assert [v[tag+str(j)] for j in range(16)]==mem[offset:offset+16]
            assert v['M2']==32768 and v['M3']==v['M4']==n
            assert struct.pack('>5I',*mem[15424:15429])==digest
            if i==0:
                assert struct.pack('>8208I',*mem[4096:12304])==raw+b'\x80'+bytes(55)+struct.pack('>Q',262144)
                dt=v['M7']-v['M6']
            else:
                assert struct.pack('<8192I',*mem[4096:12288])==raw and v['M5']==i
                parts=[0]*3;end=0
                for j in range(n):
                    row=mem[9*j:9*j+9]
                    assert end<=row[0]<row[1]<row[2]<row[3] and struct.pack('<5I',*row[4:])==digest
                    end=row[3]
                    for t in range(3):parts[t]+=row[t+1]-row[t]
                assert parts==[int(spec[field+'_cycles']) for field in ('init','update','final')]
                dt=sum(parts)
            assert dt==v['M8']==int(spec['cycles']) and int(spec['units'])==n*32768
            val=F(dt,32768*n);rate=16/val;dc=val/48-1;dr=rate/F(33,100)-1
            assert all(abs(float(spec[name])-float(w))<1e-6 for name,w in [('diff_pct',100*dc),('rate_diff_pct',100*dr),('perf_16mhz',rate),('cyc_per_unit',val)])
            assert spec['both_in5']==('' if diag or not i else str(max(abs(dc),abs(dr))<=F(1,20)))
            if i>1:
                entry,=[r for r in compare if r['阶段']==stage and r['实验']==k]
                assert entry['对照']=='H'+str(i-1) and int(entry['对照总周期'])==prev and int(entry['实验总周期'])==dt
                assert abs(float(entry['周期减少百分比'])-100*(1-dt/prev))<1e-6
            prev=dt
            print(stage,k,dt,round(float(val),5),round(float(rate),6),spec['both_in5'])
    print('PASS',summary['status'])
    return items
if __name__=='__main__':
    replay(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['--qa-only'])
