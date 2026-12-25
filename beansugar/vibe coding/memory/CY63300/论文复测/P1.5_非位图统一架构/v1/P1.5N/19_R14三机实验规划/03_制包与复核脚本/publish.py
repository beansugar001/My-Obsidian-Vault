from pathlib import Path
import hashlib,zipfile,os,shutil
base=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N')
vault=base/'19_R14三机实验规划'
root=base.parents[2]
here=Path(__file__).resolve().parent
src=here/'delivery'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,b):
    tmp=p.with_name(p.name+'.newR14')
    with tmp.open('xb') as f:f.write(b)
    os.replace(tmp,p)
def copy(p,q):
    q.parent.mkdir(exist_ok=True,parents=True)
    if not q.exists():shutil.copyfile(p,q)
    assert sha(p)==sha(q),q
docs=[root/'各表优化策略.md',root/'CY63300_SEHTAG_论文复测进度表.md',base/'04_执行看板.md',base/'04_任务管理/下发登记.md',vault/'00_R14三机实验规划.md']
anchor='## 2026-12-25 · 原表 Word 已更新，R14 三包进入规划'
header='## 2026-12-25 · R14 三包验收完成，待下发'
old='2026-12-25。当前阶段为方案及输入审查。下列任务号预留，正式 ZIP 需完成开发、实际解压、诊断和回传复核后发布。'
changes=[]
for i,p in enumerate(docs):
    raw=p.read_bytes()
    key=(old if i==4 else anchor).encode()
    assert raw.count(key)==1 and header.encode() not in raw,p
    link=os.path.relpath(vault,p.parent).replace(chr(92),'/')
    top=f"""[下发目录]({link}/01_下发任务包/) · [诊断全表与验收记录]({link}/00_R14制包与验收.md) · [本机 Gemini 执行说明]({link}/发给Gemini_R14C.md)

|负责人|任务包|实际验收与下步|
|---|---|---|
|服务器同学|[R14A]({link}/01_下发任务包/R14A_AES.zip)|AES 10 个正式镜像待跑，每方向 16 KiB × 140 遍。LX A5 单遍加解密各 25.0628 周期/字节。新增硬件单列，保留 A0、A1、A2、A4。A3 缺可验证的标准实现，未测。|
|第二位同学|[R14B]({link}/01_下发任务包/R14B_Unified.zip)|双扩展核待跑 6 个正式镜像和 4 组综合。Bitcount 单遍 7.0005 周期/字，Blowfish 两方向 40.3755 周期/字节。DUAL 独立综合 23,280 LUT、10,169 FF，10 ns 估算 WNS −10.325 ns，未布局布线。|
|本机 Gemini|[R14C]({link}/01_下发任务包/R14C_Search.zip)|原核字符串检索 10 组各 250 轮待跑。主语料 T2 单轮 S14 为 9.8318、S15 为 10.0817 周期/字节。保留 T1、T3 与超差组。|

Windows Vivado 2022.2 从最终 ZIP 解压实跑 30/30 项诊断通过，含 4 个译码探针。52 个镜像离线功能检查、26 个正式入口配置核对和回包复算通过。正式 XSim 仍待回传。全量功能正确且周期和 16 MHz 折算速率相对论文均在 ±5% 内才计入目标，单轮结果不改变原表统计。原核与扩展核分开。"""
    if i==4:top+='\n\n## 下发前的原始规划\n\n以下保留初始设计与验收目标。实际交付范围及未验证项见上方验收记录。'
    else:top+='\n\n'+anchor
    new=(header+'\n\n'+top).replace('\n','\r\n' if b'\r\n' in raw else '\n').encode()
    changes.append((p,raw,raw.replace(key,new,1)))
copy(here/'publish.py',src/'03_制包与复核脚本/publish.py')
for f in src.rglob('*'):
    if f.is_file():copy(f,vault/f.relative_to(src))
for g in 'ABC':(vault/'04_正式回传'/('R14'+g)).mkdir(parents=True,exist_ok=True)
for line in (vault/'01_下发任务包/SHA256SUMS.txt').read_text().splitlines():
    h,n=line.split('  ')
    p=vault/'01_下发任务包'/n
    assert sha(p)==h
    with zipfile.ZipFile(p) as z:assert z.testzip()==None
    print('published',p.name,p.stat().st_size,h)
for p,raw,new in changes:
    assert p.read_bytes()==raw
    copy(p,vault/'05_制包前记录备份'/p.name)
for p,raw,new in changes:
    assert p.read_bytes()==raw
    save(p,new)
    assert p.read_bytes()==new
    print('updated',p.name)
print('done')
