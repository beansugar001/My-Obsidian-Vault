from pathlib import Path
import sys,hashlib,io,csv,zipfile,json,struct
from fractions import Fraction as Q
from qa import checkzip
assert __debug__
z=Path(sys.argv[1])
root=z.parents[2]
assert z.name=='P1.5N' and root.name=='论文复测'
out=z/'14_R9三机优化复测'
send=out/'01_发给同学'
qa=Path('D:/CY_SIM/R9_QA')
proof=out/'02_验证记录'
offs=qa/'offline_release'
def sha(b):return hashlib.sha256(b).hexdigest()
def save(f,b):
    if isinstance(b,str):b=b.encode()
    f.parent.mkdir(exist_ok=True,parents=True)
    if not f.exists():
        with f.open('xb') as h:h.write(b)
    assert f.read_bytes()==b,f
def cp(f,d):save(d/f.name,f.read_bytes())
hashes=[]; rows=[];table=[];tot=0
for pkg,v in [('R9A','v1'),('R9B','v4'),('R9C','v6')]:
    folder=qa/v
    src=next(folder.glob(pkg+'_*.zip'))
    d=folder/'qa'/pkg
    record=proof/pkg
    manifest=json.loads((offs/(pkg+'.json')).read_text())
    cp(offs/(pkg+'.json'),record)
    logs=folder/'qa'
    assert 'recovery and scale PASS' in (logs/(pkg+'_verify.log')).read_text()
    count=len(manifest)
    assert (logs/(pkg+'_rebuild.log')).read_text().count('identical ')==2*count
    assert (logs/(pkg+'_02_SMOKE_repeat.log')).read_text().count('checked, skipping')==count
    for f in logs.glob(pkg+'_*.log'):cp(f,record)
    with zipfile.ZipFile(src) as a:
        checkzip(a,pkg)
        for x in manifest:
            name=x['variant']
            assert sha(a.read(pkg+'/engine/table08/images/'+name+'.bin'))==x['sha256']
            cp(offs/(name+'.ram'),record/'ISS_仅功能')
            full,=(d/'manual').glob(name+'_full_*')
            for suffix in ('x.f','e.f','go.f'):
                f=full/'runs'/name/suffix
                cp(f,record/'手动正式参数'/name)
            assert '/images/'+name+'.hex' in f.read_text() and '-runall' in f.read_text()
            tot+=1
    returns=sorted((d/'RETURN').glob('*.zip'))
    assert len(returns)==3
    for f in returns:
        with zipfile.ZipFile(f) as a:
            checkzip(a,f.stem)
            summary=json.loads(a.read(f.stem+'/summary.json'))
            assert summary['status']=='SMOKE_ONLY' and len(summary['rows'])==count
            assert all(t['status']=='PASS' and t['stage']=='smoke' for t in summary['rows'])
            if pkg=='R9C':assert [(r['对照'],r['实验']) for r in summary['comparison']]==[('P0','P1'),('P1','P2'),('P2','P3'),('P1','P4')]
            raw=a.read(f.stem+'/metrics.csv')
            if f==returns[0]:initial=raw
            assert raw==initial
        cp(f,record/'短测回传')
    for item in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        k=item['task']
        assert item['scope']=='DIAG' and not item['both_in5']
        num=int(item['item'])
        label,pc,pr={9:('排序',6400000,'0.40'),17:('20 对',950000,'59'),18:('查询',600,'26.7')}[num]
        cyc=Q(int(item['cycles']),int(item['units']))
        perf={9:cyc/16000000,17:cyc/16000,18:16000/cyc}[num]
        dc=100*(cyc/pc-1)
        dr=100*(perf/Q(pr)-1)
        assert abs(float(dc)-float(item['diff_pct']))<1e-6 and abs(float(dr)-float(item['rate_diff_pct']))<1e-6
        rows.append([pkg,k,num,'DIAG',item['units'],item['cycles'],f'{float(cyc):.8f}',f'{float(dc):+.6f}',f'{float(perf):.8f}',item['perf_unit'],f'{float(dr):+.6f}'])
        table.append(f"|{pkg} · {k} {label}|{pc:,}|{float(cyc):,.4f}|{float(dc):+.2f}%|{float(perf):.6f} {item['perf_unit']}|{float(dr):+.2f}%|")
    cp(src,send)
    hashes.append(sha(src.read_bytes())+'  '+src.name)
assert tot==12 and len(rows)==12
save(send/'SHA256SUMS.txt','\n'.join(hashes)+'\n')
buf=io.StringIO(newline='')
w=csv.writer(buf)
w.writerow(['包','版本','Table VIII 项号','阶段','诊断样本数','原始计时周期','单位周期','周期偏差%','16 MHz折算耗时或速率','单位','耗时或速率偏差%'])
w.writerows(rows)
save(proof/'诊断复算.csv',buf.getvalue().encode('utf-8-sig'))
from collections import deque
peaks=[]
for src in range(20):
    dist=[9999]*64
    dist[src]=0
    queue=deque([(0,src)])
    peak=1
    while queue:
        cost,u=queue.popleft()
        for j in range(64):
            alt=cost+1+(31*u+17*j)%50
            if u!=j and (u+j)%7 and alt<dist[j]:
                dist[j]=alt
                queue.append((alt,j))
                peak=max(peak,len(queue))
    peaks.append(peak)
assert max(peaks)==305
save(proof/'FIFO峰值.csv',('源点,目标,峰值,超过256\n'+''.join(f'{i},{i+32},{n},{int(n>256)}\n' for i,n in enumerate(peaks))).encode('utf-8-sig'))
for version,pkg in [('v2','R9B'),('v3','R9C'),('v5','R9C')]:
    prev=proof/'旧包留档_勿下发'/(version+'_'+pkg)
    src=qa/version
    for f in [*src.glob('*.zip'),*(src/'qa').glob(pkg+'*.log'),*(src/'qa'/pkg/'RETURN').glob('*.zip')]:
        cp(f,prev)
assert 'D0 FAIL' in (qa/'v2/qa/R9B_02_SMOKE.log').read_text(encoding='utf8')
for f in Path(__file__).resolve().parent.iterdir():
    if f.is_file():cp(f,out/'03_制包与复核脚本')
for f in ['r9report.py','r9math.py','render24.ps1','r9math.docx','r9math.pdf']:
    cp(Path('report23')/f,out/'03_制包与复核脚本/报告')
dest=Path('D:/sim/R9C')
with zipfile.ZipFile(send/'R9C_Patricia.zip') as a:
    checkzip(a,'R9C')
    if not dest.exists():a.extractall(dest.parent)
    assert not (dest/'work').exists() and not (dest/'RETURN').exists()
    assert {f.relative_to(dest.parent).as_posix() for f in dest.rglob('*') if f.is_file()}==set(a.namelist())
    for f in a.namelist():assert (dest.parent/f).read_bytes()==a.read(f)
for k in ['R9A','R9B','R9C']:(out/'05_正式回传'/k).mkdir(parents=True,exist_ok=True)
save(out/'给同学的转发说明.md',r'''# Table VIII 独立全量复测

服务器同学只跑 R9B_Dijkstra.zip，另一位同学只跑 R9A_Qsort.zip。R9C 由本机运行。每人只需自己的 ZIP。

1. 将 ZIP 解压到英文短路径，如 D:\sim，先看包内 00_先读我.md。需 Python 3.10 以上及 Vivado XSim，至少预留 2 GiB 空间。可直接使用内置的冻结镜像。
2. Windows 运行 01_START.cmd。Linux 加载 Vivado settings64.sh 后执行 bash 01_START.sh。会先检查环境、文件和诊断，再自动跑正式全量。保持终端打开，避免系统睡眠。
3. 查进度用 05_STATUS。中断后用 03_RECOVER 续跑。仅在任务停止后使用 04_COLLECT 手动收集。各脚本均有 .cmd 和 .sh 版本。
4. 将 SEND THIS ZIP 所指的 RETURN 下本轮完整 ZIP 原样回传。成功应为 FULL_DONE。失败也请发回 ZIP 和报错，勿删除 work。SMOKE_ONLY 只有诊断，不能作为正式数据。
''')
save(out/'给Gemini_R9C.md',r'''# 本机只执行 R9C 的五组正式 Vivado XSim 实验

请读 D:\sim\R9C\00_先读我.md。目录已从最终 ZIP 解压并逐字核验。不要重复解压，不启动其他包，不改镜像、源码、工作量、计时或判定。不连板，不综合，不布局布线。请先查看当前目录和进程，已有同包任务时只查 05_STATUS.cmd，已完成时直接验收。中断后按原目录执行 03_RECOVER.cmd。工作盘至少留 2 GiB，所有临时文件和日志放 D 盘。空间不足时报告，禁止清理历史工程。

首次运行时在 PowerShell 执行以下命令，等待实际退出。不要因终端等待超时结束 XSim。

~~~powershell
Set-Location -LiteralPath 'D:\sim\R9C'
$env:R6_BATCH='1'
$env:VIVADO_BIN='D:\Xilinx\Vivado\2022.2\bin'
$env:PYTHONUTF8='1'
$log='D:\sim\R9C_run_'+(Get-Date -Format 'yyyyMMdd_HHmmss')+'.log'
& .\01_START.cmd 2>&1 | Tee-Object -FilePath $log
$LASTEXITCODE
~~~

检查 SEND THIS ZIP 指向的文件。核对内部 SHA256SUMS.txt、summary.json、metrics.csv 和各版 run.txt、ram.txt。应有 5 组诊断及 5 组正式 PASS。P0 为 3200 次，P1 至 P4 各 50000 次。P0 和纯查询 P3 单列。P1、P2、P4 均计入建树，独立列出各版的单位周期及每秒千次，速率用 16 MHz 折算。以原始总周期和次数判断两项是否都在 ±5%，不得补等、选数或把诊断当作正式。失败保留原始包，必要时在进程停止后用 04_COLLECT.cmd 补收。

将完整回传 ZIP 和控制台日志复制到以下目录的独立时间戳子文件夹，核对复制前后 SHA-256，报告文件路径、每版输入量、功能状态及误差。保留一切失败记录，不覆盖历史。

'''+str(out/'05_正式回传/R9C')+'\n')
save(out/'00_R9三机分工与独立验收.md','''# Table VIII · R9 分工与验收

三包均已通过 Windows Vivado 2022.2 XSim 诊断和完整输入的软件功能核验。尚未分发，未执行正式全量 XSim，下面的周期均只供判断方案。只转发 01_发给同学 下对应版本。各包独立，解压后运行 01_START。日志与自动回传方法详见给同学的转发说明。本轮使用同一整核，改变软件和工作负载实现，没有新增硬件指令。

|优先顺序|安排|正式规模|主要比较|
|---|---|---|---|
|1|服务器同学 R9B|4 版，各跑 25 批，每批 20 对起终点|D0 和 D1 看队列去重。D1 和 D2 看距离分桶。D3 只需终点，单列|
|2|本机 Gemini R9C|P0 为 3,200 次，P1 至 P4 各 50,000 次|P1 和 P4 看节点布局与插入处理，P1 与 P2 看分支定位。P3 仅查询，单列|
|3|另一位同学 R9A|3 版，每版 4,096 个整数，独立初始化 5 轮|Q0 用工具链 C 库。Q1 与 Q2 用同一分区算法，比较间接回调和内联|

## 验收与进度

上轮 R8A 已验收 4 版，每版 200 万次。M0 周期和速率分别偏差 −5.46% 和 +6.04%。M1 为 −4.96% 和 +5.48%。M2 为 −2.33% 和 +2.65%。M3 为 −1.33% 和 +1.61%。M3 查表多用 1,440 字节，平均多用 1.2 周期。M2 与 M3 的 20 轮摘要相同。M3 列作与论文对照的版本，同时保留更快的 M2。R8B G7 编码和解码每帧为 259,181.08 与 222,186.08 周期，两个方向均达标。R8C 待回传。桌面 Word 第 6、7 页已更新，表 VIII 原核 8/18，计入扩展核 BF 共 9/18。

## XSim 诊断数据

|版本及单位|参照周期|本次单位周期|周期偏差|16 MHz 折算|耗时或速率偏差|
|---|---:|---:|---:|---:|---:|
'''+'\n'.join(table)+'''

每版排序诊断 1 轮，最短路诊断 1 批，路由查询诊断 64 次。12 组均超出 ±5%。这些负载重复性较高，增加轮数本身很难消除如此大的偏差。不要用长测承诺达标。原始计数、单位与偏差见 [[诊断复算.csv]]。

### 正式实验要回答的问题

- **Dijkstra**。公开程序一次处理 20 对。本轮按 20 对计 1 批。论文 950,000 周期、59 ms 对应的 run 是否有相同工作量待确认。D2 算到全部节点都完成，D3 在目标距离确定时结束。D3 返回正确的目标距离，但求解范围比 D2 小。不能用 D3 代表全节点最短路。后续优先索取论文的调用循环和起止位置。
- **Patricia**。上一轮样片只计查询，使用 20 条混合掩码。此次按公开的 64 个地址和 /24 掩码验证，P4 使用作者的节点字段，并为每次插入申请节点。P1 与 P4 都有重建成本，P3 在计时前建树。P0 是公开程序循环规模。P1、P2、P4 的总查询次数与论文一致，分批仍按公开地址序列，各 64 次重建，末批 16 次。论文表中 500 × 100 的地址集和重建频率待核实。
- **qsort**。论文仅给每次 0.40 秒，6,400,000 周期由 16 MHz 折算，只计一个指标。Q0 采用 xPack 8.3.0 的 qsort 库和作者无符号输入。Q1 经可变函数指针调用，和 Q2 的差包含指针加载、调用与编译优化。Q0 和 Q1 的分区实现也不同。仍需作者的库版本、链接记录和计时范围。所有版本排除串口打印。

### 验收记录和异常处理

1. 实际解压 3 份发布 ZIP，校验文件清单和 CRC，24 份诊断与正式 BIN、HEX 重建一致。各包 02_SMOKE、05_STATUS、04_COLLECT 均实跑。重复诊断跳过已核验任务，9 个诊断回传 ZIP 的 CRC、内部 SHA-256 和状态均通过，同包三次指标一致。
2. 用原始计时寄存器和 RAM 重放，拒收改动过的计量、错误证据哈希和冒充正式的短测。检查 12 组手动 full 参数。01_START 和 03_RECOVER 调度在启动正式仿真前截断，验证诊断失败时会阻止下阶段。Linux 只做 bash -n 语法检查。编译、展开各限 600 秒，XSim 无墙钟超时，每镜像保护上限 12 亿拍。
3. RV32IM 指令模拟器逐份执行 12 个正式镜像。复核排序完整数组及每轮摘要、每版 500 个目标距离、全部检索索引和输入地址。ISS 仅用于功能验证。正式结果以全量 XSim 为准。回传必须确认 FULL_DONE 和所有正式行，A、B、C 分别 3、4、5 行。16 MHz 为统一折算基准。用未舍入的偏差与闭区间 ±5% 比较。
4. 旧版失败和修改记录保存在 02_验证记录/旧包留档_勿下发。D0 的 256 项队列实际溢出，M5 为零导致验收失败。无容量上限重放得到峰值 305，改 512 后保留溢出检测。Patricia 初版核查器有 24 个输入地址第三段少 1，分组相同使得索引相同。最终逐字检查全部 64 个输入并检查 P4 的节点总数。P3 纯查询不参加达标判定。新增 P4 对照后修正回传比较顺序，避免用纯查询基线计算含建树的提速。
''')
heading='## 2026-12-24 · Table VIII R8A、R8B 全量验收及 R9 三机分工'
entry=heading+'''

**已回传。** R8A 用 Vivado 2025.1，每版 20 轮共 200 万次。M0、M1 速率超差，M2 与 M3 同时满足周期和速率 ±5%。表中 M3 为 118.3994 周期（−1.33%），0.1351 百万次/秒（+1.61%）。M2 更快，117.1994 周期。M3 查表增加 1,440 字节，20 轮输出摘要一致。R8B 的 G7 编码与解码各 400 帧，平均 259,181.08、222,186.08 周期，均达标。R8C 尚未见正式回传。原核累计 8/18，计入 BF 扩展核共 9/18。Word 第 6、7 页已同步。

**R9 待下发。** R9B 给服务器，比较队列去重、距离分桶和目标提前结束，各 25 批 × 20 对。R9C 本机 Gemini，比较路由建树与检索，共 5 版。R9A 给另一位同学，各 5 轮 × 4,096 个整数，比较库函数、回调和内联。12 组 Windows XSim 诊断及 12 个正式镜像的全量指令级功能校验通过。诊断均超差，未启动正式 XSim，不计入达标数。最短路按批与按单源、路由含建树与纯查询均分列。未上板、未做布局布线。

[[P1.5_非位图统一架构/v1/P1.5N/14_R9三机优化复测/00_R9三机分工与独立验收|R9 分工、各版实测诊断、口径、失败记录及回传标准]]

'''
for p in [root/'各表优化策略.md',root/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
    raw=p.read_bytes()
    if heading.encode() not in raw:
        idx=raw.index('## 2026-12-24 · Table VIII R8'.encode())
        save(out/'04_备份'/p.name,raw)
        tmp=p.with_suffix('.r9_tmp')
        save(tmp,raw[:idx]+entry.encode()+raw[idx:])
        assert raw==p.read_bytes()
        tmp.replace(p)
    assert p.read_bytes().count(heading.encode())==1
    print(p.name)
print(*hashes,sep='\n')
print(out)
