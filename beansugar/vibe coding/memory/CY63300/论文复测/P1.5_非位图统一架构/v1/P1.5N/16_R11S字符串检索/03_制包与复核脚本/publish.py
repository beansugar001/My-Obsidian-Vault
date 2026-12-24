from pathlib import Path
from qa import checkzip,checksum
from fractions import Fraction as F
import sys,json,csv,io,zipfile,subprocess as sp,hashlib
assert __debug__
z=Path(sys.argv[1])
out=z/'16_R11S字符串检索'
send=out/'01_发给Gemini'
qa=Path('D:/CY_SIM/R11_QA')
base=qa/'v3'
src=base/'R11S_Stringsearch.zip'
proof=out/'02_验证记录'
scripts=out/'03_制包与复核脚本'
loc=Path('D:/sim/R11S')
q=base/'qa'
off=base/'offline'
def save(f,data):
    if isinstance(data,str):data=data.encode('utf8')
    f.parent.mkdir(parents=True,exist_ok=True)
    if not f.exists():
        with f.open('xb') as stream:stream.write(data)
    assert f.read_bytes()==data,f
def cp(f,d):save(d/f.name,f.read_bytes())
assert (q/'R11S_rebuild.log').read_text().count('identical ')==20
assert 'recovery and scale PASS' in (q/'R11S_verify.log').read_text()
assert (q/'R11S_02_SMOKE_repeat.log').read_text().count('checked, skipping')==10
assert (q/'R11S_02_SMOKE.log').read_text().count(' PASS ')==10
assert not (q/'R11S/work/R11S/formal').exists()
results=json.loads((off/'R11S.json').read_bytes())
edges=json.loads((base/'edge/results.json').read_bytes())
assert len(results)==10 and len(edges)==9 and sum(e['PASS'] for e in edges.values())==360
digest=checksum(src.read_bytes())
assert digest=='06dc1ac5b5c175cb48979805fcfb6946a8bf45ae4840a59c831c8adcce74d780'
with zipfile.ZipFile(src) as a:
    checkzip(a,'R11S')
    for r in results:
        key=r['variant']
        assert checksum(a.read('R11S/engine/table08/images/'+key+'.bin'))==r['sha256']
        manual,=(q/'R11S/manual').glob(key+'_full_*')
        for fn in ('x.f','e.f','go.f'):
            cp(manual/'runs'/key/fn,proof/'手动正式参数'/key)
        prm=(manual/'runs'/key/'go.f').read_text()
        assert '-runall' in prm and key+'.hex' in prm and '_diag' not in prm
ret=sorted((q/'R11S/RETURN').glob('*.zip'))
assert len(ret)==3
script=Path(__file__).resolve().parent
for idx,f in enumerate(ret):
    log=sp.check_output([sys.executable,'-B',str(script/'review_return.py'),str(src),str(f),'--qa-only'])
    save(proof/('回传复算'+str(idx+1)+'.txt'),log)
    with zipfile.ZipFile(f) as a:
        raw=a.read(f.stem+'/metrics.csv')
        if not idx:metrics=raw
        assert raw==metrics
    cp(f,proof/'XSim诊断回传')
save(proof/'XSim诊断.csv',metrics)
for f in q.glob('R11S*.log'):cp(f,proof)
for f in off.iterdir():
    if f.suffix in ('.json','.ram'):cp(f,proof/'指令级全量功能')
cp(base/'edge/results.json',proof/'原生边界测试')
cp(qa/'wrapper/wrapper_qa.log',proof/'短测拒收演练')
for v in ['v1','v2']:
    for f in [*list((qa/v).glob('*.zip')),*list((qa/v/'qa').glob('*.log')),*list((qa/v/'qa/R11S/RETURN').glob('*.zip'))]:
        cp(f,proof/'过程版本_勿下发'/v)
for f in script.iterdir():
    if f.is_file():cp(f,scripts)
cp(src,send)
save(send/'SHA256SUMS.txt',digest+'  '+src.name+'\n')
with zipfile.ZipFile(send/src.name) as a:
    if not loc.exists():a.extractall(loc.parent)
    assert {f.relative_to(loc.parent).as_posix() for f in loc.rglob('*') if f.is_file()}==set(a.namelist())
    for name in a.namelist():assert (loc.parent/name).read_bytes()==a.read(name)
(out/'05_正式回传').mkdir(exist_ok=True)
wrapper=scripts/'start_and_archive.ps1'
save(out/'给Gemini_R11S.md',r'''# 请直接运行 Table VIII 第 8 项 R11S，完成验收后再回复

本机只跑 R11S。不得重复启动 R8C、R10A、R10B 或已完成的 R10C。先读 D:\sim\R11S\00_先读我.md。已从最终 ZIP 全新解压，不要覆盖或另建副本。不要改镜像、测试量或计时，不上板、不综合、不做布局布线。所有日志和临时文件用 D 盘。确保 D 盘剩余至少 2 GiB，空间不足先报告，不要删历史数据。

先查看进程和工作目录。若已有同包任务，运行 D:\sim\R11S\05_STATUS.cmd 查看，不得重复启动。若已完成，核验已有结果。首次执行请在 PowerShell 运行下列命令一次。它会调用 01_START.cmd，先诊断再自动全量，结束后把结果复制到 Obsidian 并自动复算。

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "'''+str(wrapper)+r'''"
~~~

请等待实际结束，工具等待窗口到期时先查运行状态，不得杀掉 XSim。最多两路并行，XSim 无墙钟限时。进程确已中断时保留原现场，在上面命令末加空格和 -Recover，调用 03_RECOVER 复核已完成镜像并续跑。任务停止且没有回传包时，先用 04_COLLECT.cmd 手动补收。若仅归档失败，勿重跑仿真，用同目录 archive.py 参数依次传入实际完整回包路径和 D:\sim\R11S_run_时间戳.log。失败包和错误同样保留。

核验 FULL_DONE，10 组诊断 PASS 和 10 组正式 PASS，metrics.csv 有 10 条 FULL。S4 为作者原文 20 词 × 200 轮，S5 为单次首命中 × 250 轮，只报每次搜索周期，留空两组吞吐、百分比及论文判定。S6 至 S13 各搜索 32,768 字节 × 250 轮，每轮 35 个匹配。全部列出起止差累计周期、周期/字节、16 MHz 折算 MB/s、两项有符号偏差和是否同时在 ±5% 内。不得以诊断或指令模拟结果替代正式周期，不得剔除过快、过慢或失败的版本。说明算法、输入与计时范围的不同，保留所有方案，暂不更新 Word。

交付时报告运行时间、版本、正式结果、异常、ZIP 路径和 SHA-256。自动归档位置为

'''+str(out/'05_正式回传')+'\n')
rows=list(csv.DictReader(io.StringIO(metrics.decode('utf-8-sig'))))
assert len(rows)==10
table=[];close=[]
for i in rows:
    k=i['task'];c=F(int(i['cycles']),int(i['units']))
    if k in ['S4','S5']:
        table.append(f'|{k}|{float(c):.2f} 周期/次|—|—|—|')
    else:
        dc=100*(c/10-1);dr=100*(10/c-1)
        if max(abs(dc),abs(dr))<=5:close.append(k)
        table.append(f'|{k}|{float(c):.5f} 周期/字节|{float(dc):+.2f}%|{float(16/c):.5f}|{float(dr):+.2f}%|')
print(*table,sep='\n')
print('diagnostic only',close)
label='、'.join(close) if close else '无'
save(out/'00_R11S复测计划与验收.md', '''# Table VIII · R11S 字符串检索复测计划与验收

2026-12-24 已完成制包和解压验收。待 Gemini 执行全量 Vivado XSim。R10A 和 R10B 由同学执行，已复核的 R10C 不重复运行。R8C 随机语料保留独立记录。

打开 [[给Gemini_R11S]]。本机工作目录为 `D:\\sim\\R11S`，正式回传在本目录的 `05_正式回传` 下。使用提示词里的入口可以自动归档。异机运行请发送 `01_发给Gemini/R11S_Stringsearch.zip`，结束后回传 RETURN 中本轮 ZIP。

''' + (script/'R11S.md').read_text(encoding='utf-8-sig') + '''
## 最终 ZIP 在 Windows 上的 XSim 诊断

以下每版只跑一轮，首命中两组单列。正式结果需要独立全量回传。

|编号|诊断周期|周期偏差|16 MHz 折算 MB/s|速率偏差|
|---|---:|---:|---:|---:|
'''+'\n'.join(table)+f'''

诊断双项进入 ±5% 的版本为 {label}。S10 到 S13 的循环展开、编译分支提示、静态表布局依次降低了每字节周期。S13 仍高于周期上限 10.5。全量重点复核每轮分布与结果位置，固定输入下增加轮次不保证均值向论文靠近。首命中只搜索到首个匹配，按全文字节数算吞吐会高估效率。

## 已完成的验证

- ZIP SHA-256 为 `{digest}`。归档与本机解压目录逐文件核对。正式与诊断共 20 个镜像重建一致。
- 十组正式镜像已在 RV32IM 指令模拟器检查完整工作量和输出。S5 至 S13 另通过 360 个主机边界和差分用例。指令模拟只用于功能核查。
- 解压后 10 组 XSim 诊断通过，复跑时 10 组已验证记录全部跳过。自动回传、补收和复跑得到的三个诊断包逐个复核，指标文件相同。这三个包来自同一次诊断。
- 十个手动正式配置指向正式镜像。检查了中断续跑、篡改拒收、短测拒收及正式调度，调度演练在启动全量仿真之前截停。Linux 入口仅检查语法。
- `02_验证记录` 含诊断原始回传、复算、构建和过程版本。`03_制包与复核脚本` 含源码、复核工具及本机归档入口。

## 全量验收顺序

先检查每一轮输入与所有命中位置，再复算每一轮结束周期减开始周期之和。八个全文版本各处理 8,192,000 字节，合计应核对 70,000 个位置。对每个版本同时列出两项相对偏差，按未舍入值判定，超出区间的版本照常保留。若仍超差，先对照 S11、S12、S13 的反汇编检查访存和分支指令，保持语料、匹配语义及建表开销一致。等 R8C 回传后，另列随机与重复语料的差别。暂不替换 Word 数据。
''')
root=z.parents[2]
heading='## 2026-12-24 · R11S 字符串搜索独立补测待运行'
entry=heading+f'''

- [[P1.5_非位图统一架构/v1/P1.5N/16_R11S字符串检索/00_R11S复测计划与验收|R11S 复测计划与验收]] · [[P1.5_非位图统一架构/v1/P1.5N/16_R11S字符串检索/给Gemini_R11S|本机 Gemini 指令]]。已制包，等待执行。R10A、R10B 继续等回传，R10C 已核验。
- Table VIII 字符串检索，S4、S5 核验首命中，S6 至 S13 以作者短文重建 32 KiB 输入，每版全文 250 轮，核对全部位置。与 R8C 随机语料分开。
- Windows 最终 ZIP 解压后 XSim 诊断 10/10 通过，全规模指令级功能 10/10 通过。S13 诊断为 10.58038 周期/字节（+5.80%）、16 MHz 折算 1.51223 MB/s（−5.49%）。诊断双项达标版本为 {label}。正式全量 XSim 待运行，不计入正式完成数。原始日志、短测回包及核验程序随计划归档。

'''
for p in [root/'各表优化策略.md',root/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
    raw=p.read_bytes()
    if heading.encode() not in raw:
        idx=raw.index('## 2026-12-24 · R10C Patricia 正式回传已独立复核'.encode())
        save(out/'04_备份'/p.name,raw)
        tmp=p.with_suffix('.r11s_tmp')
        save(tmp,raw[:idx]+entry.encode()+raw[idx:])
        assert p.read_bytes()==raw
        tmp.replace(p)
    assert p.read_bytes().count(heading.encode())==1
    assert p.read_bytes().replace(entry.encode(),b'')==(out/'04_备份'/p.name).read_bytes()
print(out)
