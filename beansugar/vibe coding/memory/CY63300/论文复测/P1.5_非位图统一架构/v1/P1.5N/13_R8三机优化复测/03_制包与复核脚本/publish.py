from pathlib import Path
import sys,hashlib,io,csv,zipfile,json,struct
from fractions import Fraction as Q
from qa import checkzip
assert __debug__
z=Path(sys.argv[1])
root=z.parents[2]
assert z.name=='P1.5N' and root.name=='论文复测'
out=z/'13_R8三机优化复测'
send=out/'01_发给同学'
qa=Path('D:/CY_SIM/R8_QA')
proof=out/'02_验证记录'
offs=qa/'offline_final'
def sha(b):return hashlib.sha256(b).hexdigest()
def save(f,b):
    if isinstance(b,str):b=b.encode()
    f.parent.mkdir(exist_ok=True,parents=True)
    if not f.exists():
        with f.open('xb') as h:h.write(b)
    assert f.read_bytes()==b,f
def cp(f,d):save(d/f.name,f.read_bytes())
hashes=[]; rows=[];table=[];tot=0
for pkg,v in [('R8A','v2'),('R8B','v1'),('R8C','v4')]:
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
            raw=a.read(f.stem+'/metrics.csv')
            if f==returns[0]:initial=raw
            assert raw==initial
        cp(f,record/'短测回传')
    for item in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        k=item['task']
        assert item['scope']=='DIAG' and not item['both_in5']
        num=int(item['item'])
        label,pc,pr={8:('检索',10,'1.6'),10:('定点运算',120,'0.133'),15:('编码',260000,'61.5'),16:('解码',220000,'72.7')}[num]
        cyc=Q(int(item['cycles']),int(item['units']))
        perf=(16 if num<11 else 16000000)/cyc
        dc=100*(cyc/pc-1)
        dr=100*(perf/Q(pr)-1)
        assert abs(float(dc)-float(item['diff_pct']))<1e-6 and abs(float(dr)-float(item['rate_diff_pct']))<1e-6
        rows.append([pkg,k,num,'DIAG',item['units'],item['cycles'],f'{float(cyc):.8f}',f'{float(dc):+.6f}',f'{float(perf):.8f}',item['perf_unit'],f'{float(dr):+.6f}'])
        table.append(f"|{pkg} · {k} {label}|{pc:,}|{float(cyc):,.4f}|{float(dc):+.2f}%|{float(perf):.6f} {item['perf_unit']}|{float(dr):+.2f}%|")
    cp(src,send)
    hashes.append(sha(src.read_bytes())+'  '+src.name)
assert tot==11 and len(rows)==14
save(send/'SHA256SUMS.txt','\n'.join(hashes)+'\n')
buf=io.StringIO(newline='')
w=csv.writer(buf)
w.writerow(['包','版本','Table VIII 项号','阶段','诊断样本数','原始计时周期','单位周期','周期偏差%','16 MHz折算速率','单位','速率偏差%'])
w.writerows(rows)
save(proof/'诊断复算.csv',buf.getvalue().encode('utf-8-sig'))
prev=proof/'初版R8C_归档勿下发'
for f in [*list((qa/'v3').glob('*.zip')),*list((qa/'v3/qa').glob('R8C*.log')),*list((qa/'v3/qa/R8C/RETURN').glob('*.zip'))]:cp(f,prev)
for f in Path(__file__).resolve().parent.iterdir():
    if f.is_file():cp(f,out/'03_制包与复核脚本')
def inst(k,j):
    ram=(offs/(k+'.ram')).read_bytes()
    return [struct.unpack_from('<I',ram,0x9000+3200*j+8*i)[0] for i in range(400)]
assert inst('G6',0)==inst('G7',0)==inst('G8',0)
assert {b-a for a,b in zip(inst('G6',1),inst('G7',1))}=={37120}
assert all((offs/(s+'.ram')).read_bytes()[0x9000:0x9000+16000]==(offs/'S0.ram').read_bytes()[0x9000:0x9000+16000] for s in ['S1','S2','S3'])
assert all((offs/'M2.ram').read_bytes()[i:i+4]==(offs/'M3.ram').read_bytes()[i:i+4] for i in range(0xd008,0xd000+20*12,12))
dest=Path('D:/sim/R8B')
with zipfile.ZipFile(send/'R8B_GSM.zip') as a:
    assert not (dest/'work').exists() and not (dest/'RETURN').exists()
    if not dest.exists():
        dest.mkdir()
        a.extractall(dest.parent)
    assert {f.relative_to(dest.parent).as_posix() for f in dest.rglob('*') if f.is_file()}==set(a.namelist())
    for n in a.namelist():assert a.read(n)==(dest.parent/n).read_bytes()
prompt=r'''请在这台 Windows 电脑上只运行 Table VIII 的 R8B GSM 包。已验收的完整包在 D:\sim\R8B，先读 00_先读我.md。不要重复解压，不要启动旧 R7B 或其他人的 R8A、R8C。不要修改输入、RTL、镜像或计时，不上板，不综合，不布局布线。

先确认同目录没有正在运行的任务，D 盘空闲至少 2 GiB。C 盘紧张，临时文件和日志均放 D 盘。PowerShell 进入 D:\sim\R8B 后执行以下命令。日志文件名按时间区分。

Set-Location -LiteralPath 'D:\sim\R8B'
$env:R6_BATCH='1'
$env:VIVADO_BIN='D:\Xilinx\Vivado\2022.2\bin'
$env:PYTHONUTF8='1'
$log='D:\sim\R8B_run_'+(Get-Date -Format 'yyyyMMdd_HHmmss')+'.log'
& .\01_START.cmd 2>&1 | Tee-Object -FilePath $log
$LASTEXITCODE

保持电脑唤醒，不设执行器墙钟超时。01_START 会自动在完整诊断通过后执行 G6、G7、G8 正式实验。另开窗口用 05_STATUS.cmd 看进度。误关后先确认原任务已停止，保留原目录运行 03_RECOVER.cmd。失败时先保留失败包，确认没有活动仿真再用 04_COLLECT.cmd 补收。输入校验失败需停止并报告，禁止改清单绕过。不要因偏差超标删除或重跑。

收尾检查 RETURN 中最新 ZIP 的 CRC 和 SHA256SUMS.txt，summary.json 应为 FULL_DONE，正式 3 组均 PASS，metrics.csv 应有 6 行 FULL。每方向每版 400 帧，核对 per_call.csv 及原始周期。按 16 MHz 折算，分别对照 260,000 周期/帧、61.5 帧/s 和 220,000 周期/帧、72.7 帧/s，按未舍入值判定双指标 ±5%。优先核查 G7 同一镜像的编解码，所有版本原样保留，禁止跨版本拼接。将完整 ZIP 和控制台日志留在 D:\sim 并复制到以下目录下新建的时间戳子目录，回报路径、耗时、每组结果和异常。禁止覆盖已有记录。
'''
save(out/'给Gemini_R8B.md',prompt+str(out/'05_正式回传'/'R8B')+'\n')
save(out/'给同学的转发说明.md','''每人只发一个 ZIP。服务器同学跑 R8A，另一位同学跑 R8C。已在跑旧版的机器请保留旧任务，避免与新包共用目录。

请完整解压到本机短英文路径，打开 00_先读我.md。工作盘至少空出 2 GiB。Windows 双击 01_START.cmd，Linux 先加载 Vivado 环境，再运行 bash 01_START.sh。会先诊断，再自动跑全量和生成 ZIP。期间保持唤醒。结束请把 RETURN 里本次 ZIP 原样发回，并附包名、工具版本、耗时和是否中断。失败包也发，没出包就发控制台日志。恢复用 03_RECOVER，补收用 04_COLLECT，查询用 05_STATUS。
''')
title='00_R8三机分工与独立验收'
save(out/(title+'.md'),'''# Table VIII · R8 三机分工与独立验收

2026-12-24。三份 ZIP 待下发，正式 XSim 长测未启动。先取得全量结果再更新正式达标数。01_发给同学 下每台机器只取一个包。启动使用 01_START，自动完成诊断、正式运行和打包，最多并发 2 路。XSim 无墙钟超时，编译、展开各限 600 秒，每镜像上限 12 亿拍。控制台显示的 SEND THIS ZIP 为回传地址。

|分工|版本与工作量|事先指定的核查重点|
|---|---|---|
|服务器同学 R8A|M0、M1、M2、M3，每版 200 万次|主看 M2。M0 至 M2 与 R7A 相同。M3 多用 1,440 B 表空间，与 M2 同精度，核对 20 轮摘要及代价。|
|本机 Gemini R8B|G6、G7、G8，每版每方向 50 帧 × 8 轮|主看 G7 同一镜像的两个方向。沿用 R7B 的 G6，保留 G8 扩大函数调用范围的对照。已解压到 D:/sim/R8B，见给Gemini_R8B.md。|
|同学二 R8C|S0、S1、S2、S3，每版 32 KiB × 250 轮|保留 S0 跳表原理，S1 至 S3 对照相同逐位置搜索，主看 S2 到 S3 的分支收益。|

## 诊断结果

下表仅为 Windows Vivado 2022.2 XSim 诊断。M 系列 1 万次，G 系列各方向两帧，S 系列每版一轮。单位周期分别按次、帧和字节计。两项偏差均以论文值为分母，按原始整数和工作量重新计算。每个项目均要求周期、16 MHz 折算速率同时在 ±5% 内。原核使用 BASE_MODE。无新增硬件指令，未做综合、布局布线或上板。

|版本|论文周期|诊断周期|周期偏差|折算速率|速率偏差|
|---|---:|---:|---:|---:|---:|
'''+'\n'.join(table)+'''

## 选择依据与边界

G6 只改变编码访存。解码已包括短时合成和去加重等后处理。G7 在短时合成中恢复 libgsm 提供的 gsm_mult_r、gsm_sub、gsm_add 调用。每帧 160 个样本，每个样本 8 级，每级调用 4 次，共 5,120 次。G8 再把同类调用扩展到长时合成和后处理。三个版本均仅对 gsm_encode 与 gsm_decode 计时，复制和输出校验在外。调用版耗时上升，属于相同输出的实现对照。不能据此认定原作者使用了相同编译方式。

全量指令模拟确认三版全部 400 帧编码指令数逐帧相同。G7 相对 G6 每帧解码多 37,120 条指令，400 帧差值恒定。指令条数仅用于解释执行路径。G7 短测两帧解码分别为 222,171 和 222,174 拍，G8 已接近 231,000 拍的周期上限。按双指标，解码可接受区间约 209,602.41 至 231,000 拍。全量时仍须逐帧核验，保留 3 个完整版本，不能跨版本拼表。

M0 至 M2 逐步修正角度与求根舍入。M3 改用 360 项角度表，短测下查表比直接计算慢。M2、M3 在指令模拟中 20 轮摘要逐一相同。采用本组重建的 6:3:1 定点组合。

S0 使用 BMH 跳表，按需求跳过大量不可能命中的位置。它仍是这组里最快的实现。S1、S2、S3 每轮均比较 33,717 次，依次更改读取方式及循环分支。S3 在常见尾字节不匹配时直接前进，比较范围和命中位置不变。所有版本均在计时内保存偏移，结果与历史只留摘要的数字分列。S3 用于验证顺序搜索这一假设，作者语料与算法尚待核实。S3 的加入依据 v3 对照结果，首版 S0 至 S2 的记录保留在 02_验证记录/初版R8C_归档勿下发。

## 发布检查

1. 独立解压最终三包。核对 CRC、输入清单和所有源文件，22 份正式及诊断 BIN、HEX 重建一致。G7、G8 修改的 C 模块另与对应汇编比对。11 个正式手动入口均生成 full 参数及 -runall，未启动正式长测。
2. Windows 实际运行 02_SMOKE、05_STATUS、04_COLLECT，重跑诊断跳过已核验镜像。11 组全部 PASS。自动、补收、重复诊断共 9 个回传 ZIP 均验证 CRC、SHA 和诊断标识，三次指标相同。验证修改摘要、缺失凭证及短测冒充正式均会被拒绝。01_START、03_RECOVER 在进入正式执行前截断验证调度路径。Linux 入口通过 bash -n，未实跑 Linux Vivado。
3. 对正式固件另用本项目第五批 GSM 所用 RV32IM 指令模拟器执行完整工作量。逐帧验证编码和解码摘要及最终输出，逐轮核对定点摘要，逐字节核对检索输入及每版 4,000 个偏移。ISS 只验功能，其计数器统计指令，严禁作为仿真周期引用。记录见各包 ISS_仅功能 及 JSON。原始实测和参数文件见各包短测回传和手动正式参数。
4. 正式回传验收须核对 SHA-256、FULL_DONE、全部正式镜像 PASS 和 FULL 行数。R8A、R8B、R8C 分别应有 4、6、4 行。失败、超差和对照结果均保留。未启动旧版的同学只运行本轮对应包。R7C 的 Bitcount 新种子实验仍单列，未计入本轮。
''')
heading='## 2026-12-24 · Table VIII R8 三机任务包验收，待正式回传'
entry=heading+'''

R8A 服务器同学，Basicmath 4 版，每版 200 万次。R8B 本机 Gemini，GSM 3 版，每版编解码各 400 帧。R8C 同学二，Stringsearch 4 版，每版 32 KiB × 250 轮。均已制包，未代发、未启动正式 XSim。沿用 G6 作为对照，G7 使用 libgsm 短时合成定点函数，S3 调整顺序扫描的循环分支。R7A 与 G6 的已有镜像保留，勿重复启动旧包。

11 组 XSim 诊断通过，22 份镜像重编一致，11 份正式镜像在指令模拟器中完成全量功能核验。诊断单位周期为 M2 115.8234，G7 编码 260,449.5、解码 222,172.5，S3 10.4328。G7 解码比内联实现慢，S3 与跳表基准属于不同算法，需分别报告。正式达标数不变。

[[P1.5_非位图统一架构/v1/P1.5N/13_R8三机优化复测/00_R8三机分工与独立验收|R8 分工、证据、计时范围和回收要求]]

'''
for p in [root/'各表优化策略.md',root/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
    raw=p.read_bytes()
    if heading.encode() not in raw:
        idx=raw.index('## 2026-12-24 · R7'.encode())
        save(out/'04_修改前备份'/p.name,raw)
        temp=p.with_suffix('.r8_tmp')
        save(temp,raw[:idx]+entry.encode()+raw[idx:])
        assert p.read_bytes()==raw
        temp.replace(p)
    assert p.read_bytes().count(heading.encode())==1
    print(p.name)
print(*hashes,sep='\n')
print(out)
