from pathlib import Path
import shutil,sys,json,zipfile,hashlib,subprocess as sp,os
p,z,out,q=map(Path,sys.argv[1:])
root=Path(__file__).resolve().parent
ver=root/'v1'
qa=q/'v1'
def hashfile(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def cp(f,h):
    h.parent.mkdir(parents=True,exist_ok=True)
    if not h.exists():shutil.copyfile(f,h)
    assert hashfile(h)==hashfile(f)
def put(f,s):
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_bytes(s.encode())
sums=[]
for arc in sorted(ver.glob('*.zip')):
    g=arc.name[:3]
    check=sp.check_output([sys.executable,'-B',str(root/'verify.py'),str(qa/g)],env=dict(os.environ,PYTHONIOENCODING='utf-8'),encoding='utf8')
    print(g,check.splitlines()[-2:])
    with zipfile.ZipFile(arc) as a:
        assert a.testzip() is None
        for name in a.namelist():assert a.read(name)==(qa/name).read_bytes()
    evidence=out/'03_验收'/g
    put(evidence/'回包与调度核验.txt',check)
    for f in qa.glob(g+'_*.log'):cp(f,evidence/f.name)
    for f in (qa/g/'RETURN').glob('*.zip'):cp(f,evidence/'RETURN'/f.name)
    for f in (qa/g/'manual').rglob('*.f'):cp(f,evidence/f.relative_to(qa/g))
    sub='02_本机' if g=='R6C' else '01_发给同学'
    cp(arc,out/sub/arc.name)
    sums.append(hashfile(arc)+'  '+sub+'/'+arc.name)
    if g=='R6C':
        dest=Path('D:/sim/R6C')
        if not dest.exists():
            dest.mkdir()
            with zipfile.ZipFile(arc) as a:a.extractall(dest.parent)
        with zipfile.ZipFile(arc) as a:
            assert all(a.read(f)==(dest.parent/f).read_bytes() for f in a.namelist())
        assert not (dest/'work').exists()
assert len(sums)==3
put(out/'SHA256SUMS.txt','\n'.join(sums)+'\n')
cp(root/'notes.md',out/'00_三机分工与收包.md')
for f in root.glob('*.py'):cp(f,out/'04_制包脚本'/f.name)
heading='## 2026-12-23 · R6 三机配对包已验收，待下发和夜间运行'
desc='R6A 服务器跑 Bitcount B2 与 BF，R6B 同学二跑 CRC32 C0 与 C2，R6C 本机跑 ADPCM A0 与 A1。每包默认原版和优化版配对全量，一份 ZIP 回传。Windows XSim 2022.2 实际解压诊断 6/6，Bitcount、CRC32、ADPCM 编码分别减少 58.82%、8.57%、14.73% 周期，解码持平。候选诊断的周期及 16 MHz 折算速率均在论文 ±5% 内。BF 使用自定义指令，单列硬件架构。ADPCM 有历史全量依据，拆包后本轮尚未开始正式长测。本机启动文件为 D:\\sim\\R6C\\01_START.cmd。[[P1.5_非位图统一架构/v1/P1.5N/10_R6三机独立优化/00_三机分工与收包|任务、证据与回传规则]]'
for f in [p/'各表优化策略.md',p/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
    raw=f.read_bytes()
    if heading.encode() in raw:continue
    pos=raw.index('## 2026-12-23 · R6 第一批'.encode())
    cp(f,out/'05_同步前备份'/f.name)
    breakline='\r\n' if b'\r\n' in raw else '\n'
    addition=(heading+'\n\n'+desc+'\n\n').replace('\n',breakline).encode()
    tmp=f.with_suffix('.r6split_tmp')
    assert not tmp.exists()
    tmp.write_bytes(raw[:pos]+addition+raw[pos:])
    assert raw==f.read_bytes()
    tmp.replace(f)
    assert f.read_bytes().replace(addition,b'',1)==raw
    print('UPDATED',f.name)
print('\n'.join(sums))
