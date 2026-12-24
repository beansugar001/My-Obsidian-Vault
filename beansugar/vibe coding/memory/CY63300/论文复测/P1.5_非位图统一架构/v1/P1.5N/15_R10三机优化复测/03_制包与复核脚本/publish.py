from pathlib import Path
import sys,hashlib,io,csv,zipfile,json,struct
from fractions import Fraction as Q
from qa import checkzip
assert __debug__
z=Path(sys.argv[1])
root=z.parents[2]
assert z.name=='P1.5N' and root.name=='论文复测'
out=z/'15_R10三机优化复测'
send=out/'01_发给同学'
qa=Path('D:/CY_SIM/R10_QA')
proof=out/'02_验证记录'
offs=qa/'full_checked'
def sha(b):return hashlib.sha256(b).hexdigest()
def save(f,b):
    if isinstance(b,str):b=b.encode()
    f.parent.mkdir(exist_ok=True,parents=True)
    if not f.exists():
        with f.open('xb') as h:h.write(b)
    assert f.read_bytes()==b,f
def cp(f,d):save(d/f.name,f.read_bytes())
hits=[];hashes=[]; rows=[];table=[];tot=0
for pkg,v in [('R10A','v8'),('R10B','v3'),('R10C','v9')]:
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
            pairs={'R10A':['Q0Q3','Q3Q4','Q0Q5','Q3Q6','Q6Q7'],'R10B':['D3D4','D3D5','D3D6','D4D7'],'R10C':['P4P5','P5P6','P6P7','P7P8','P8P9']}
            assert [r['对照']+r['实验'] for r in summary['comparison']]==pairs[pkg]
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
        if max(abs(dc),abs(dr))<=5:hits.append(k)
        rows.append([pkg,k,num,'DIAG',item['units'],item['cycles'],f'{float(cyc):.8f}',f'{float(dc):+.6f}',f'{float(perf):.8f}',item['perf_unit'],f'{float(dr):+.6f}'])
        table.append(f"|{pkg} · {k} {label}|{pc:,}|{float(cyc):,.4f}|{float(dc):+.2f}%|{float(perf):.6f} {item['perf_unit']}|{float(dr):+.2f}%|")
    cp(src,send)
    hashes.append(sha(src.read_bytes())+'  '+src.name)
assert tot==17 and len(rows)==17
save(send/'SHA256SUMS.txt','\n'.join(hashes)+'\n')
buf=io.StringIO(newline='')
w=csv.writer(buf)
w.writerow(['包','版本','Table VIII 项号','阶段','诊断样本数','原始计时周期','单位周期','周期偏差%','16 MHz折算耗时或速率','单位','耗时或速率偏差%'])
w.writerows(rows)
save(proof/'诊断复算.csv',buf.getvalue().encode('utf-8-sig'))

for v,k in [('v1','R10B'),('v2','R10A'),('v4','R10C'),('v5','R10A'),('v6','R10C'),('v7','R10C')]:
    d=qa/v
    folder=proof/'过程版本_勿下发'/(v+'_'+k)
    for f in [*d.glob('*.zip'),*(d/'qa').glob('*.log'),*(d/'qa'/k/'RETURN').glob('*.zip')]:cp(f,folder)
    if v=='v6':
        fail=d/'qa/R10C/work/R10C/smoke/runs/P5'
        for f in [fail/'run.txt',*fail.glob('hs_err*.log')]:cp(f,folder)
        assert 'EXCEPTION_ACCESS_VIOLATION' in (fail/'run.txt').read_text()
for f in Path(__file__).resolve().parent.iterdir():
    if f.is_file():cp(f,out/'03_制包与复核脚本')
for pkg,old,k in [('R10A','R9A','Q0'),('R10B','R9B','D3'),('R10C','R9C','P4')]:
    with zipfile.ZipFile(next(send.glob(pkg+'*.zip'))) as b,zipfile.ZipFile(next((z/'14_R9三机优化复测/01_发给同学').glob(old+'*.zip'))) as a:
        for ext in ['.bin','_diag.bin']:
            name='/engine/table08/images/'+k+ext
            assert a.read(old+name)==b.read(pkg+name)
dest=Path('D:/sim/R10C')
with zipfile.ZipFile(send/'R10C_Patricia.zip') as a:
    checkzip(a,'R10C')
    if not dest.exists():a.extractall(dest.parent)
    assert not (dest/'work').exists() and not (dest/'RETURN').exists()
    assert {f.relative_to(dest.parent).as_posix() for f in dest.rglob('*') if f.is_file()}==set(a.namelist())
    for f in a.namelist():assert (dest.parent/f).read_bytes()==a.read(f)
for k in ['R10A','R10B','R10C']:(out/'05_正式回传'/k).mkdir(parents=True,exist_ok=True)
save(out/'给同学的转发说明.md',r'''# Table VIII 独立全量复测

服务器同学只跑 R10B_Dijkstra.zip，另一位同学只跑 R10A_Qsort.zip。R10C 由本机运行。每人只需自己的 ZIP。

1. 将 ZIP 解压到英文短路径，如 D:\sim，先看包内 00_先读我.md。需 Python 3.10 以上及 Vivado XSim，至少预留 2 GiB 空间。可直接使用内置的冻结镜像。
2. Windows 运行 01_START.cmd。Linux 加载 Vivado settings64.sh 后执行 bash 01_START.sh。会先检查环境、文件和诊断，再自动跑正式全量。保持终端打开，避免系统睡眠。
3. 查进度用 05_STATUS。中断后用 03_RECOVER 续跑。仅在任务停止后使用 04_COLLECT 手动收集。各脚本均有 .cmd 和 .sh 版本。
4. 将 SEND THIS ZIP 所指的 RETURN 下本轮完整 ZIP 原样回传。成功应为 FULL_DONE。失败也请发回 ZIP 和报错，勿删除 work。SMOKE_ONLY 只有诊断，不能作为正式数据。
''')
save(out/'给Gemini_R10C.md',r'''# 本机只执行 R10C 的六组正式 Vivado XSim 实验

请读 D:\sim\R10C\00_先读我.md。目录已从最终 ZIP 解压并逐字核验。不要启动 D:\sim\R9C 的旧包，不要重复解压，不启动其他包，不改镜像、源码、工作量、计时或判定。不连板，不综合，不布局布线。请先查看当前目录和进程，已有同包任务时只查 05_STATUS.cmd，已完成时直接验收。中断后按原目录执行 03_RECOVER.cmd。工作盘至少留 2 GiB，所有临时文件和日志放 D 盘。空间不足时报告，禁止清理历史工程。

首次运行时在 PowerShell 执行以下命令，等待实际退出。不要因终端等待超时结束 XSim。

~~~powershell
Set-Location -LiteralPath 'D:\sim\R10C'
$env:R6_BATCH='1'
$env:VIVADO_BIN='D:\Xilinx\Vivado\2022.2\bin'
$env:PYTHONUTF8='1'
$log='D:\sim\R10C_run_'+(Get-Date -Format 'yyyyMMdd_HHmmss')+'.log'
& .\01_START.cmd 2>&1 | Tee-Object -FilePath $log
$LASTEXITCODE
~~~

检查 SEND THIS ZIP 指向的文件。核对内部 SHA256SUMS.txt、summary.json、metrics.csv 和各版 run.txt、ram.txt。应有 6 组诊断及 6 组正式 PASS。P4 至 P9 各 50000 次，全部计入建树，独立列出各版的单位周期及每秒千次，速率用 16 MHz 折算。以原始总周期和次数判断两项是否都在 ±5%，不得补等、选数或把诊断当作正式。失败保留原始包，必要时在进程停止后用 04_COLLECT.cmd 补收。

将完整回传 ZIP 和控制台日志复制到以下目录的独立时间戳子文件夹，核对复制前后 SHA-256，报告文件路径、每版输入量、功能状态及误差。保留一切失败记录，不覆盖历史。

'''+str(out/'05_正式回传/R10C')+'\n')
assert set(hits)=={'Q7','D7','P9'}
save(out/'00_R10三机分工与独立验收.md','''# Table VIII · R10 正式复测前的判断
     
**本轮只发 01_发给同学 内的 R10 三包。R9 独立保存，未启动的旧包无需重复运行。** 已核对 R10 的 Q0、D3、P4 正式及诊断 BIN 与相应 R9 版本逐字节相同。若旧任务已在运行，保留原结果，在不同目录执行新版。两个版本的回传分开存放。各包独立，不用其他机器的目录。
     
|运行人|包|正式规模|重点保留|
|---|---|---|---|
|服务器同学|R10B_Dijkstra.zip|5 版，每版 25 批 × 20 对|D3 旧版、D4 普通堆、D7 组合键堆，另有 D5、D6|
|另一位同学|R10A_Qsort.zip|6 版，每版 4,096 个整数 × 5 轮|Q0 标准库和 Q5 小型库，Q3、Q4、Q6、Q7 通用交换对照|
|本机 Gemini|R10C_Patricia.zip|6 版，每版 50,000 次连续检索|P4 至 P9，比较节点清零、掩码处理和分支定位|
     
## 依据和计时
     
原论文 TDSC-2026-05-2160_Main_Manuscript.pdf 第 11 页表 VIII 和左栏末段给出 16 MHz 硅片条件。Patricia 是 50k lookups × 1。此前样片的 500 × 100 只是本组分批方法。公开 Repo_Fanglongrui/test/benchmarks 的 qsort.c、dijkstra.c、patricia.c 和 benchmark.h 用于确定输入、算法、计时。公开 Get_counter 在 test/lib/risc_time.c 中把周期按默认 16 MHz 除以 16 后返回微秒，BENCH_START 在第一次读数后还会打印起始行。本轮用 rdcycle 计内核原始周期，排除串口，按 16 MHz 折算。无法用微秒差直接当周期，也没有实测串口开销。所有版本同一整核，不涉及板卡和布局布线。
     
## Windows Vivado 2022.2 XSim 诊断
     
|版本及计量单位|论文参考周期|实测单位周期|周期偏差|16 MHz 折算|耗时或速率偏差|
|---|---:|---:|---:|---:|---:|
'''+'\n'.join(table)+'''
     
诊断规模为每版 1 次完整排序、1 批 20 对最短路、1 批 64 次查询。Qsort 的 640 万拍由论文给出的 0.40 秒按 16 MHz 换算，只有一个独立指标。原始周期和分母见 [[诊断复算.csv]]。这些结果用于筛选，未作为正式复测结果。XSim 全量未开始。
     
## 三项实验分别改变了什么
     
1. **Qsort**。Q0 和 Q5 使用公开接口与标准或小型 C 库。两者约 0.095 秒，换库本身解释不了原差距。Q3 改用末元素枢轴和比较器回调，按字节交换，Q4 用整字交换。Q6、Q7 在相同分区下使用临时区和三次 memcpy 交换不同位置的记录，分别链接标准库与小型库。每轮重建相同的 4,096 个无符号整数，核验完整有序数组。Q7 诊断耗时 0.413614 秒，偏差 +3.40%。Q7 比 Q0 慢，属于替代实现的敏感性实验。作者原始库实现尚待确认，不可将 Q7 的接近程度当成原版复现证据。
2. **Dijkstra**。作者每次调用处理 20 对。公开程序按 FIFO 继续计算其他终点。R10 所有版本均以目标最短距离确定为结束，独立 Floyd 算法检查所有返回值。D4 和 D7 平局都取编号较小的顶点。D7 的比较键是距离左移 6 位再合入 0 至 63 的编号，保留顺序并减少间接访存。D4 的 1,041,845 拍降至 976,783 拍，减少 65,062 拍。相对论文 +2.82%，耗时 +3.47%。D6 更快。早停与完整单源必须分列，论文 run 对应的调用边界待确认。
3. **Patricia**。每 64 次按作者输入重新插入 64 个 /24 地址，计入建树，5 万次为 781 整批及 16 次尾批。P5 从结构体赋零改用作者的 memset，P6 恢复掩码槽搜索，P7 换小型 C 库，P8 使用前导零数确定首次不同位，P9 只给内部节点需要清空的掩码数组及计数字段清零，直接写入键、位号和子节点。叶子不变。P7 的 686.45 拍降到 P9 的 571.52 拍，P4 仍然更快。P9 速率 +4.85%，距边界约 0.15 个百分点，尾批和编译差异需正式核验。论文未给出 5 万条地址轨迹和重建频率。
     
## 交付和复核
     
- 诊断后固定 Q7、D7、P9 为后续关注版本，同时报告全部对照。没有插入延时、修改输入拟合目标或删减算法调用。这些候选是多版本探索后筛出的，正式实验仍用相同公开输入，属于重复性验证。不得将其声称为作者确切实现或独立新数据集上的泛化结论。
- 3 份最终 ZIP 独立解压，17 个 XSim 诊断通过，34 个正式与诊断镜像的 BIN、HEX 均重编一致。RV32IM 指令模拟器执行 17 个完整正式镜像，核验排序、每版 500 个距离和每版 50,000 次查询，指令数只作功能检查。核对 17 份手动正式参数、9 份自动或补收回包、CRC 与 SHA-256、状态和比较顺序，篡改证据与诊断冒充正式均被拒收。复跑已验证镜像会跳过。正式和恢复调度在仿真前截断验证。Linux 仅做 bash 语法检查。XSim 无墙钟超时，编译和展开各 600 秒，单镜像保护上限 12 亿拍。
- 过程版本 v6 的 P5 在 $finish 后出现 XSim EXCEPTION_ACCESS_VIOLATION，按失败处理。错误文件没有调用栈，未确认原因。过程包、回传、日志分列于 02_验证记录/过程版本_勿下发/v6_R10C。最终版全新解压，P5 和其余版本全部正常结束。若复发，先保留回包及日志，确认进程退出后用 03_RECOVER.cmd --max-workers 1 续跑。
- 仅发 01_发给同学 中的三个 ZIP，各自运行 01_START。请回传 RETURN 中完整 ZIP。验收检查 FULL_DONE、每个版本正式 PASS，FULL 分别 6、5、6 行。周期和折算值按原始总数精确判断闭区间 ±5%。失败和超差照常保留，未取得正式结果前不更改 Word 达标数。
'''.replace('     \n','\n'))
heading='## 2026-12-24 · Table VIII R10 正式复测待分发'
entry=heading+'''

R10 取代未运行的 R9，旧版保留。服务器 R10B 最短路 5 版，另一位同学 R10A 排序 6 版，本机 Gemini R10C 路由检索 6 版。作者公开输入不变，按 16 MHz 换算。论文表 VIII 的 Patricia 是 50,000 次 × 1，早期 500 × 100 为本组分批方式。

17 项 Windows XSim 诊断及 17 个正式镜像的全量指令级功能检查通过。Q7 的 0.413614 秒（+3.40%）为自实现通用交换对照，作者接口 Q0 仍为 0.094341 秒。D7 按终点早停，每 20 对 976,783 拍（+2.82%），61.049 ms（+3.47%）。P9 含建树 571.5156 拍（−4.75%），27.9957 千次/秒（+4.85%）。旧版本 P5 退出异常已归档，最终包独立重测通过。保留全部版本，正式全量 XSim 待回传，诊断不计入正式达标数。

[[P1.5_非位图统一架构/v1/P1.5N/15_R10三机优化复测/00_R10三机分工与独立验收|R10 全部结果、实现差异与回传验收要求]]

'''
for p in [root/'各表优化策略.md',root/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
    raw=p.read_bytes()
    if heading.encode() not in raw:
        idx=raw.index('## 2026-12-24 · Table VIII R8A、R8B'.encode())
        save(out/'04_备份'/p.name,raw)
        tmp=p.with_suffix('.r10_tmp')
        save(tmp,raw[:idx]+entry.encode()+raw[idx:])
        assert raw==p.read_bytes()
        tmp.replace(p)
    assert p.read_bytes().count(heading.encode())==1
    assert p.read_bytes().replace(entry.encode(),b'')==(out/'04_备份'/p.name).read_bytes()
    print(p.name)
print(hits)
print(*hashes,sep='\n')
print(out)
