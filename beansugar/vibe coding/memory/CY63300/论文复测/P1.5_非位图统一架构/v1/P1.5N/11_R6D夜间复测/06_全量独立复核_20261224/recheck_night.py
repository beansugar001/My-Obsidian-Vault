"""Read-only evidence verification. Python 3.10+. Run without -O."""
import ast,struct,hashlib,csv,io,json,re,sys
from pathlib import Path
from fractions import Fraction as Q
from zipfile import ZipFile
if not __debug__:raise RuntimeError('Enable assertions')
folder=Path(sys.argv[1])
def sha(b):return hashlib.sha256(b).hexdigest()
def load(path,prefix):
    with ZipFile(path) as z:
        assert z.testzip() is None and len(set(z.namelist()))==len(z.namelist())
        assert all(n.startswith(prefix) for n in z.namelist())
        x={n[len(prefix):]:z.read(n) for n in z.namelist()}
    manifest=x['SHA256SUMS.txt']
    expected={s[66:]:s[:64] for s in manifest.decode('utf-8-sig').splitlines() if s}
    assert expected=={n:sha(b) for n,b in x.items() if n!='SHA256SUMS.txt'},path
    print(path.name,len(expected),sha(path.read_bytes()))
    return x
def fnv(b):
    h=2166136261
    for v in b:h=((h^v)*16777619)&0xffffffff
    return h
def adpcm(ref):
    steps=ast.literal_eval(ref.split('STEP_TABLE =',1)[1].split('INDEX_TABLE',1)[0].strip())
    def wave(i,p):return p//4-abs((i+p//4)%p-p//2)
    pcm=[300*wave(i,64)+96*wave(i,256) for i in range(8000)]
    pred=idx=0
    codes=[]; decoded=[]
    for x in pcm:
        step=steps[idx]
        rem=abs(x-pred)
        quant=0
        for shift in range(3):
            if rem>=step>>shift:
                quant+=4>>shift
                rem-=step>>shift
        change=(step>>3)+sum(step>>i for i in range(3) if quant & (4>>i))
        sign=x<pred
        codes.append(quant+8*sign)
        pred=max(-32768,min(32767,pred+(-change if sign else change)))
        decoded.append(pred)
        idx=max(0,min(88,idx+[-1,-1,-1,-1,2,4,6,8][quant]))
    return [(1024,struct.pack('<8000h',*pcm)),(17408,bytes(16*a+b for a,b in zip(codes[::2],codes[1::2]))),(21504,struct.pack('<8000h',*decoded))]
paper={11:(110000,145),12:(120000,133),13:(45,356),14:(42,381),15:(260000,Q('61.5')),16:(220000,Q('72.7'))}
rows=[]; traces=0
for pkg,inp in [('R6C',folder.parent/'10_R6三机独立优化/02_本机/R6C_ADPCM.zip'),('R6D',folder/'01_本机/R6D.zip')]:
    src=load(inp,pkg+'/')
    ret,=folder.glob('RETURN_'+pkg+'_FULL_DONE_*.zip')
    c=pkg=='R6C'
    res=load(ret,ret.stem+'/' if c else '')
    for f in (folder/'03_夜间回传').rglob(ret.name):assert f.read_bytes()==ret.read_bytes()
    assert src['SHA256SUMS.txt']==res['inputs.txt']
    tasks=json.loads(src['config/tasks.json'])['tasks']
    assert tasks==(json.loads(res['tasks.json']) if c else json.loads(res['tasks.json'])['tasks'])
    assert json.loads(res['summary.json'])['status']=='FULL_DONE'
    assert len(tasks)==(2 if c else 11)
    metrics=list(csv.DictReader(io.StringIO(res['metrics.csv'].decode('utf-8-sig'))))
    metrics=[r for r in metrics if r['scope']=='FULL']
    assert len(metrics)==len(tasks)*2
    if c: buf=adpcm(src['engine/common/reference.py'].decode())
    else:
        fft=src['engine/table08/reference/fft.bin']
        assert len(fft)==8192
        gsm=[src['engine/table08/reference/lib22_50f_'+n+'.bin'] for n in ('enc_gsm','dec_pcm')]
        assert list(map(len,gsm))==[1650,16000]
    for task in tasks:
        k=task['id']
        raw='work/formal/runs/'+k+'/'
        def get(n):return res[raw+n].decode('utf-8-sig')
        log=get('run.txt')
        assert log.count('BENCH_END ')==1 and 'xsim v2022.2' in log and '$finish' in log
        assert not re.search('^(ERROR:|Fatal:|SIM_FAIL|SIM_TIMEOUT)',log,re.M)
        assert task['img']==k and '/images/'+k+'.hex' in log and '/images/'+k+'.hex' in get('go.f') and '-runall' in get('go.f')
        assert 'BOOT=0' in log and 'PARK=%x'%task['park'] in log and 'BASE_MODE' in get('x.f')
        ram=bytes().join(struct.pack('<I',int(s,16)) for s in get('ram.txt').splitlines())
        assert len(ram)==65536
        m=struct.unpack_from('<16I',ram,0xf000);e=struct.unpack_from('<16I',ram,0xf100)
        v={n:int(val,16) for n,val in re.findall(r'([ME]\d+)=([0-9a-fA-F]{8})',log)}
        assert v=={tag+str(i):x for tag,data in [('M',m),('E',e)] for i,x in enumerate(data)}
        assert all(v[n]==val for n,val in task['check'].items()) and m[12]==task['park'] and m[9]==m[10]==1
        if c:
            assert m[2:5]==(8000,80,80) and m[6:9]==e[1:4]
            assert all(ram[off:off+len(data)]==data for off,data in buf)
            assert all(e[i]-e[i-1]==e[i+1]>0 for i in (2,8))
        else:
            per=list(csv.DictReader(io.StringIO(get('per_call.csv'))))
            isgsm=k.startswith('G')
            assert m[5]==1 and m[2:5]==((50,8,8) if isgsm else (512,250,250)) and m[7]-m[6]==m[8]
            assert len(per)==(800 if isgsm else 500)
        for j,(item,field,n,_,_) in enumerate(task['items']):
            assert n==(640000 if c else 400 if isgsm else 250)
            total=v[field]
            if not c:
                off=0x4000+4096*j
                gold=gsm[j] if isgsm else fft[j*4096:j*4096+4096]
                assert ram[off:off+len(gold)]==gold
                if isgsm:
                    width=[33,320][j]
                    hashes=[fnv(gold[t:t+width]) for t in range(0,len(gold),width)]
                else:
                    hashes=[(fnv(gold[:2048])^(fnv(gold[2048:])<<1))&0xffffffff]
                vals=[]
                for a in range(n):
                    dt,h=struct.unpack_from('<II',ram,(0x9000 if isgsm else 0x6000)+8*(j*n+a))
                    row=per[j*n+a]
                    rnd,frame=divmod(a,len(hashes))
                    assert row['variant']==k and [int(row[key],0) for key in ['item','round','frame','cycles','fnv']]==[item,rnd+1,frame+1,dt,h]
                    assert dt>0 and h==hashes[frame]
                    vals.append(dt);traces+=1
                assert sum(vals)==total and e[4*j+2]==n
                if isgsm:assert vals==vals[:50]*8
                else:assert len(set(vals))==1
            rec,=[r for r in metrics if r.get('task',r.get('variant'))==k and int(r['item'])==item]
            assert (int(rec['cycles']),int(rec['units']))==(total,n)
            pc,pr=paper[item]
            cyc=Q(total,n); rate=(16000 if c else 16000000)/cyc
            dc=100*(cyc/pc-1);dr=100*(rate/pr-1)
            ok=max(abs(dc),abs(dr))<=5
            assert (rec['both_in5']=='True')==ok and abs(float(rec.get('cycle_diff_pct',rec['diff_pct']))-float(dc))<1e-6 and abs(float(rec['rate_diff_pct'])-float(dr))<1e-6
            rows.append([k,item,total,n,f'{float(cyc):.6f}',f'{float(dc):+.4f}',f'{float(rate):.6f}',f'{float(dr):+.4f}',ok])
assert len(rows)==26 and traces==7000
print('FULL',len(rows),'traces',traces)
for row in rows:print(*row)
if len(sys.argv)>2:
    with Path(sys.argv[2]).open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['版本','表VIII序号','计时总周期','工作量','单位周期','周期偏差%','16MHz速率(ADPCM为ksps，GSM为帧/s，FFT为次/s)','速率偏差%','双达标'])
        w.writerows(rows)
