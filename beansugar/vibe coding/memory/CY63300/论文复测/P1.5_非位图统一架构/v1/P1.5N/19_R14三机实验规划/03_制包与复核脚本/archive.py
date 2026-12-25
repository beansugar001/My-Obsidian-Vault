from pathlib import Path
import hashlib, shutil, csv, json, zipfile, sys, math
from resource_run import area
here=Path(__file__).resolve().parent
base=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N')
vault=base/'19_R14三机实验规划'
work=Path('D:/sim/R14check')
qa=work/'release1'
dest=here/'delivery'
packs=dest/'01_下发任务包'
reports=dest/'02_解压验收'
scripts=dest/'03_制包与复核脚本'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,data):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_bytes(data.encode('utf8'))
def copy(p,q):
    q.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(p,q)
    assert sha(p)==sha(q)
def load(p):return json.loads(p.read_bytes())
def content(p):return p.read_text('utf-8-sig')
hashes=['1d503e9b78f8816983afac9ef49add4af5f105d0df15ca00c7cd4e1fb6533249','a9dc6276055dbb6af63fdbc3359e958602fb328f12aaa68303a63f7a8d30783e','e78cc53fed3721c176cf632779744c201d63fad1569fb437464208fb92b97ca1']
idname={'2':'AES 加密','3':'AES 解密','4':'Blowfish 加密','5':'Blowfish 解密','7':'Bitcount','8':'字符串检索'}
tables=[]
manifest=[]
full=0
for g,h in zip('ABC',hashes):
    name='R14'+g
    zpath,=(here/'release1').glob(name+'*.zip')
    assert sha(zpath)==h
    with zipfile.ZipFile(zpath) as z:
        assert z.testzip()==None and len(set(z.namelist()))==len(z.namelist())
        for f in z.namelist():assert z.read(f)==(qa/f).read_bytes()
    copy(zpath,packs/zpath.name)
    manifest.append(h+'  '+zpath.name)
    d=reports/name
    for f in [qa/(g+'.log'),*qa.glob(name+'_*.*')]:copy(f,d/f.name)
    for f in ['config/iss_function.json','config/tasks.json','work/environment.json']:copy(qa/name/f,d/Path(f).name)
    status=load(d/(name+'_summary.json'))
    assert status['status']=='SMOKE_ONLY'
    assert len(status['states']['smoke'])==10 and all(t['status']=='PASS' for t in status['states']['smoke'].values())
    assert all(t['status']=='PENDING' for t in status['states']['formal'].values())
    count=len(status['states']['formal'])
    full+=count
    iss=load(d/'iss_function.json')
    assert len(iss)==count*2 and all(x['function']=='PASS' for x in iss)
    logs=content(d/(name+'_post.log'))
    assert logs.count('SMOKE_ONLY verified')>=3 and 'modified evidence' in logs and 'not requested completion type' in logs
    copy(qa/'qa2'/(name+'.log'),d/'负向试验及固件重编.log')
    origin=sorted((qa/name/'RETURN').glob('*SMOKE_ONLY*.zip'))[0]
    copy(origin,d/origin.name)
    for p in [work/'pilot'/(g+'.log'),*list((work/'pilot'/name/'RETURN').glob('*.zip'))]:copy(p,reports/'开发过程_非下发版'/p.name)
    rows=list(csv.DictReader((d/(name+'_metrics.csv')).open(encoding='utf-8-sig')))
    tbl=['## '+name+' 单轮诊断','','|任务|项目|计时周期|工作量|论文单位周期|本次单位周期|周期偏差|论文速率|折算速率|速率偏差|双项在范围内|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for r in rows:
        assert r['stage']=='smoke' and r['both_in5']=='DIAG' and r['rounds']=='1'
        c=int(r['cycles'])/int(r['units'])
        v=16/c
        dc=(c/float(r['paper_cycles'])-1)*100
        dv=(v/float(r['paper_rate'])-1)*100
        for field,value in zip(['unit_cycles','rate16','pct_cycles','pct_rate'],[c,v,dc,dv]):assert abs(float(r[field])-value)<1e-8
        yes='是' if max(abs(dc),abs(dv))<=5 else '否'
        tbl.append(f"|{r['task']}|{idname[r['item']]}|{r['cycles']}|{r['units']}|{r['paper_cycles']}|{c:.6f}|{dc:+.3f}%|{r['paper_rate']}|{v:.6f}|{dv:+.3f}%|{yes}|")
    tables.append('\n'.join(tbl))
assert full==26
put(packs/'SHA256SUMS.txt','\n'.join(manifest)+'\n')
copy(work/'lx0/R14A/work/smoke/state.json',reports/'开发过程_非下发版'/'LX首轮记录.json')
for f in (work/'lx0/R14A/RETURN').glob('*.zip'):copy(f,reports/'开发过程_非下发版'/f.name)
put(reports/'开发过程_非下发版'/'开发包摘要.txt',''.join(sha(f)+'  '+str(f.relative_to(here))+'\n' for g in ('pilot','trial') for f in (here/g).glob('*.zip')))
copy(here/'edge/results.json',reports/'R14C'/'边界差分120例.json')
assert sum(v['PASS'] for v in load(here/'edge/results.json').values())==120
assert 'manual evidence PASS' in content(qa/'hand/hand.log')
copy(qa/'hand/hand.log',reports/'手动入口/hand.log')
for f in (qa/'hand/R14B/work/smoke/runs/DECODE_DUAL').iterdir():
    if f.is_file() and f.suffix in ['.txt','.json','.f','.hex']:copy(f,reports/'手动入口'/f.name)
for fn in ('synth.txt','common.xdc','estimated_timing.rpt','hierarchy.rpt','util.rpt'):copy(work/'synthtest'/fn,reports/'DUAL单配置综合'/fn)
assert area(work/'synthtest/util.rpt')==dict(LUT=23280,FF=10169,BRAM=0,DSP=4)
assert 'R14_SYNTH_OK DUAL xc7z020clg400-1' in content(work/'synthtest/synth.txt')
assert '-10.325' in content(work/'synthtest/estimated_timing.rpt')
for pat in ['*.py','*.tcl','offline/iss.c','offline/*.log']:
    for f in here.glob(pat):copy(f,scripts/f.relative_to(here))
for fn in ['author.c','corpus.json']:copy(here.parent/'R11'/fn,scripts/'R11原始输入'/fn)
evidence=[]
for g,h,new,offset in [('13*/05_正式回传/R8C/*/RETURN*zip','S3','S3_T1',4096),('16*/05_正式回传/*/RETURN*zip','S13','S13_T2',0)]:
    archive,=base.glob(g)
    def raw(content):return b''.join(int(x,16).to_bytes(4,'little') for x in content.split())
    with zipfile.ZipFile(archive) as z:
        key=next(n for n in z.namelist() if n.endswith('/formal/runs/'+h+'/ram.txt'))
        old=raw(z.read(key))[offset:offset+32768]
    now=raw((qa/'R14C/work/smoke/runs'/new/'ram.txt').read_bytes())[:32768]
    assert len(now)==32768 and old==now
    evidence.append(dict(old=str(archive),member=key,offset=offset,current=new,bytes=len(now),sha256=hashlib.sha256(now).hexdigest(),match=True))
put(reports/'R14C/语料逐字节核验.json',json.dumps(evidence,ensure_ascii=False,indent=2))
print('verified 3 ZIPs, 26 formal images, 30 diagnostics, 52 ISS, 120 boundary cases, 2 corpora')
