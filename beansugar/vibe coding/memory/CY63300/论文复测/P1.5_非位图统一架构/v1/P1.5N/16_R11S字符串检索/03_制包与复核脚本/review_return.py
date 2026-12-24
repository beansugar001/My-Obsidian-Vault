"""Read-only replay, independent of the runner, using the sender's frozen package."""
from pathlib import Path
from fractions import Fraction as F
import csv,io,json,zipfile,struct,sys,hashlib,re
assert __debug__
src,ret=map(Path,sys.argv[1:3])
smoke=sys.argv[3:]==['--qa-only']
def sha(x):return hashlib.sha256(x).hexdigest()
def verify(a,folder):
    assert a.testzip()==None
    names=a.namelist()
    assert len(names)==len(set(names))
    def get(x):return a.read(folder+'/'+x)
    seen={'SHA256SUMS.txt'}
    for line in get('SHA256SUMS.txt').decode().splitlines():
        h,k=line.split('  ',1)
        assert sha(get(k))==h,k
        seen.add(k)
    assert {folder+'/'+k for k in seen}==set(names)
    return get
with zipfile.ZipFile(src) as a,zipfile.ZipFile(ret) as b:
    original=verify(a,'R11S');read=verify(b,ret.stem)
    assert original('SHA256SUMS.txt')==read('inputs.txt')
    s=json.loads(read('summary.json'))
    assert s['input_sha256']==sha(read('inputs.txt')) and s['package']=='R11S'
    assert not s['error'] and s['status']==('SMOKE_ONLY' if smoke else 'FULL_DONE')
    stages=['smoke'] if smoke else ['smoke','formal']
    metrics=list(csv.DictReader(io.StringIO(read('metrics.csv').decode('utf-8-sig'))))
    variants=range(4,14)
    assert len(metrics)==len(s['rows'])==len(stages)*len(variants) and all(r['status']=='PASS' for r in s['rows'])
    code=original('engine/table08/author_stringsearch.c').decode('utf-8-sig')
    corpus=''.join(re.findall(r'"([^"]+)"',code.split('search_text[] =')[1].split(';')[0])).encode('ascii')
    words=[w.encode('ascii') for w in re.findall(r'"([^"]+)"',code.split('patterns[] = {')[1].split('};')[0])]
    text=(corpus*35)[:32768]
    pattern=b'Sphinx of black quartz judge my '
    offsets=[m.start() for m in re.finditer(b'(?='+re.escape(pattern)+b')',text)]
    assert (len(corpus),len(words),len(offsets),offsets[0])==(939,20,35,161)
    for stage in stages:
        diag=stage=='smoke'
        for j in variants:
            k='S'+str(j)
            r,=[r for r in metrics if r['task']==k and r['scope']==('DIAG' if diag else 'FULL')]
            item,=[w for w in s['rows'] if w['stage']==stage and w['task']==k]
            runs=1 if diag else 200 if j==4 else 250
            ref=[corpus.find(w)&65535 for w in words] if j==4 else offsets[:1] if j==5 else offsets
            head='work/'+stage+'/runs/'+k+'/'
            log=read(head+'run.txt').decode(errors='replace')
            assert '/images/'+k+('_diag' if diag else '')+'.hex ' in log and log.count('BENCH_END ')==1
            ram=struct.pack('<16384I',*(int(x,16) for x in read(head+'ram.txt').split()))
            assert ram[:32768]==text and bytes(struct.unpack_from('<32I',ram,0xe000))==pattern
            m=struct.unpack_from('<16I',ram,0xf000)
            assert all(int(re.search('^M'+str(i)+'=([0-9a-fA-F]+)',log,re.M)[1],16)==x for i,x in enumerate(m))
            assert m[4:8]==(runs,1,len(ref)*runs,j)
            start=total=0
            for t in range(runs):
                pos=0x8000+t*4*((len(ref)+1)//2)
                assert list(struct.unpack_from('<%dH'%len(ref),ram,pos))==ref
                lo,hi=struct.unpack_from('<II',ram,0xd000+t*8)
                assert start<=lo<hi
                total+=hi-lo;start=hi
            units=runs*(20 if j==4 else 1 if j==5 else 32768)
            c=F(total,units)
            assert m[3]==total==int(r['cycles']) and units==int(r['units'])
            if j<6:
                assert not any(r[field] for field in ['diff_pct','perf_16mhz','both_in5','rate_diff_pct'])
                print(stage,k,total,round(float(c),6),'cyc/search control')
            else:
                dc=100*(c/10-1);dr=100*(10/c-1)
                assert abs(float(r['diff_pct'])-float(dc))<1e-6 and abs(float(r['rate_diff_pct'])-float(dr))<1e-6
                assert abs(float(r['perf_16mhz'])-float(16/c))<1e-7
                assert r['both_in5']==('' if diag else str(max(abs(dc),abs(dr))<=5))
                print(stage,k,total,round(float(c),6),round(float(16/c),6),r['both_in5'])
    print(s['status'],'verified',sha(ret.read_bytes()))
