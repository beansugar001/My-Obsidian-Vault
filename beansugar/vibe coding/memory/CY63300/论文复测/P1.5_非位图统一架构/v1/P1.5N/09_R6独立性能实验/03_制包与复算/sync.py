import json,hashlib,shutil,sys,csv,subprocess as sp,zipfile,datetime
from pathlib import Path
p,z,d,v,n=map(Path,sys.argv[1:])
r=Path(__file__).resolve().parent
def read(f):return f.read_text(encoding='utf8')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def put(f,s):
    f.parent.mkdir(exist_ok=True,parents=True)
    f.write_text(s,encoding='utf8')
def cp(f,h):
    h.parent.mkdir(exist_ok=True,parents=True)
    if h.exists():assert sha(f)==sha(h)
    else:shutil.copyfile(f,h)
    assert sha(h)==sha(f)
def state(g):
    return json.loads(read(v/'R6/work'/g/'smoke/state.json'))['tasks']
zipfile6=r/'v2/R6.zip'
assert sha(zipfile6)=='1ab51be4bd0ca4d16d675ada127c79abba8312dd13cb711993a282a45cef0fe2'
with zipfile.ZipFile(zipfile6) as arc:
    assert arc.testzip() is None
    for name in arc.namelist():
        assert arc.read(name)==(v/name).read_bytes(),name
for folder in [v.parent/'v1',v]:
    out=d/'02_实测验收'/folder.name
    replay=sp.check_output([sys.executable,'-B',str(r/'review.py'),str(folder),str(v/'R6')],text=True)
    print(replay)
    put(out/'回包复验.txt',replay)
    for f in (folder/'R6/RETURN').glob('*.zip'):cp(f,out/'RETURN'/f.name)
    for f in folder.glob('*.log'):cp(f,out/f.name)
    cp(r/folder.name/'R6.zip',out/'原始输入.zip')
assert len(json.loads(read(v/'manual_settings.json')))==10
cp(v/'manual_settings.json',out/'manual_settings.json')
for f in (v/'R6/manual').glob('ALT_*/**/*'):
    if f.is_file() and not set(f.parts)&{'temp','xsim.dir'} and f.suffix not in ('.wdb','.sdb','.rlx'):cp(f,out/'异输入核对'/f.relative_to(v/'R6/manual'))
for f in r.glob('*.py'):cp(f,d/'03_制包与复算'/f.name)
cp(r/'historical.txt',d/'03_制包与复算/历史全量复算.txt')
for f in (Path('D:/CY_SIM/N8O1/20261223_1246/sim')).glob('full_*/ram.txt'):
    if f.parent.name in ('full_crc_C0','full_adp_A1','full_adp_A0'):cp(f,d/'03_制包与复算'/f.parent.name/f.name)
cp(zipfile6,d/'01_发给同学/R6.zip')
put(d/'01_发给同学/SHA256SUMS.txt',sha(zipfile6)+'  R6.zip\n')
rows=[]
for g in ['C0','C2','B2','B4','BP','BF','A0','A1','T07B','T07S']:
    entry=next(iter(state(g).values()))
    assert entry['status']=='PASS'
    details=entry['details']
    for x in details.get('items',[])+details.get('timing',[]):
        rows.append(dict(group=g,wall_seconds=entry['wall_sec'],**x))
with (d/'02_实测验收/R6_全部诊断.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
    w.writeheader()
    w.writerows(rows)
alt=json.loads(read(next((v/'R6/manual').glob('ALT_*/result.json'))))['details']['vals']['M5']
put(d/'01_复测结果和分工.md',read(r/'result.md').replace('@@ALT@@',str(alt)).replace('@@HASH@@',sha(zipfile6)))
heading='## 2026-12-23 · R6 第一批独立性能实验，十组诊断通过，待服务器全量'
link='[[P1.5_非位图统一架构/v1/P1.5N/09_R6独立性能实验/01_复测结果和分工|R6 分工、偏差与原始证据]]'
msg='R6.zip 默认运行 CRC32 C2 与 Bitcount BF，均先验功能再进入全量。Windows Vivado 2022.2 最终包解压后完成 10/10 组诊断、独立种子核验和 10 组手动全量配置检查。R6 正式长测还未执行，未下发。C2 两轮 8.000076 周期/字节，BF 单轮 7.000488 周期/字，周期与 16 MHz 折算速率均在 ±5% 内。BF 使用新指令，原版 B2 是 17.000488 周期/字，禁止合为同一核。N8O1 历史 ADPCM A1 80 轮已单独复核，编解码均双达标。表 VII 每组 5 次，入口 8、读周期指令 9、C 函数 49、恢复 123 拍。两组 10 万中断暂留独立入口。'+link
snapshot=d/'04_同步前备份'
for f in [p/'各表优化策略.md',p/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
    data=f.read_bytes()
    if heading.encode() in data:continue
    cp(f,snapshot/f.name)
    marker='## 2026-12-23 · R5A 性能审计' if f.name=='各表优化策略.md' else '## '
    idx=data.index(marker.encode())
    newline='\r\n' if b'\r\n' in data else '\n'
    addition=(heading+'\n\n'+msg+'\n\n').replace('\n',newline).encode()
    assert f.read_bytes()==data
    tmp=f.with_name(f.name+'.r6_update')
    assert not tmp.exists()
    tmp.write_bytes(data[:idx]+addition+data[idx:])
    tmp.replace(f)
    assert f.read_bytes().replace(addition,b'',1)==data
    print(f.name,'OK')
print('VERIFIED',sha(d/'01_发给同学/R6.zip'))
