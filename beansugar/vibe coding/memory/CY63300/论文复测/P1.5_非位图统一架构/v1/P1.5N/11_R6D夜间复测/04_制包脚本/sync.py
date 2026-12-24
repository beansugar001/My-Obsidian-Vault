import contextlib
import io
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
from verify import build,qa,sim,night,pkg,digest,verify,verify_archive

p=Path(sys.argv[1])
z=p/'P1.5_非位图统一架构/v1/P1.5N'
out=z/'11_R6D夜间复测'
source=Path(__file__).resolve().parent
log=io.StringIO()
with contextlib.redirect_stdout(log):
    verify()
print(log.getvalue())

def write(path, data):
    if isinstance(data,str):
        data=data.encode()
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        with path.open('xb') as f:
            f.write(data)
    assert path.read_bytes()==data,path

def cp(f,to):
    write(to,f.read_bytes())

def save_version(version,archive):
    evidence=out/'02_验收'/version
    root=qa.parent/version
    with zipfile.ZipFile(archive) as a:
        assert a.testzip() is None
        assert all(a.read(k)==(root/k).read_bytes() for k in a.namelist())
    for f in root.glob('*.log'):
        cp(f,evidence/f.name)
    for f in (root/'R6D/RETURN').glob('*.zip'):
        with zipfile.ZipFile(f) as a:
            assert a.testzip() is None
            for entry in a.read('SHA256SUMS.txt').decode().splitlines():
                h,name=entry.split('  ',1)
                assert digest(a.read(name))==h
            for name in ['summary.json','metrics.csv','status.csv']:
                write(evidence/name,a.read(name))
        cp(f,evidence/f.name)
    for f in (root/'R6D/manual').rglob('*.f'):
        cp(f,evidence/f.relative_to(root/'R6D'))

archive=build/'R6D.zip'
old=source/'v1/R6D.zip'
save_version('v1',old)
save_version('v2',archive)
cp(old,out/'02_验收/v1/R6D_v1_历史诊断.zip')
cp(archive,out/'01_本机/R6D.zip')
write(out/'SHA256SUMS.txt',digest(archive.read_bytes())+'  01_本机/R6D.zip\n')
cp(source/'plan.md',out/'01_本机/执行计划_v2.md')
for f in source.glob('*.py'):
    cp(f,out/'04_制包脚本'/f.name)
write(out/'02_验收/v2/复核.txt',log.getvalue())
target=sim/'R6D'
if not target.exists():
    with zipfile.ZipFile(archive) as a:
        a.extractall(sim)
verify_archive(archive,sim)
assert not any((target/x).exists() for x in ('work','RETURN','manual'))

rows=[]
sizes=[]
tool='D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-size.exe'
for t in sorted(night.tasks,key=lambda t:t['id'],reverse=False):
    key=t['id']
    rec=night.saved(t,'smoke')
    vals=rec['details']['items']
    fields=[key]
    for it in vals:
        fields+=[f"{it['cyc_per_unit']:,.2f} ({it['cycle_diff_pct']:+.2f}%)",
                 f"{it['perf_16mhz']:.2f} ({it['rate_diff_pct']:+.2f}%)"]
    rows.append('|'+'|'.join(fields)+'|')
    elf=pkg/'engine/table08/sources'/key/(key+'.elf')
    parts=subprocess.check_output([tool,'-A',str(elf)],encoding='utf8').splitlines()
    entries={s.split()[0]:int(s.split()[1]) for s in parts if s.startswith('.')}
    sizes.append('|'+key+'|'+ '|'.join(str(entries.get(x,0)) for x in ['.text','.rodata','.data','.bss'])+'|'+str(elf.with_suffix('.bin').stat().st_size)+'|')
    write(out/'02_验收/v2/size'/(key+'.txt'),'\n'.join(parts))

def table(prefix,names):
    selected=sorted((line for line in rows if line.startswith('|'+prefix)),key=lambda line:line.split('|')[1])
    return '\n'.join([names,'|---|---:|---:|---:|---:|']+selected)

report=r"""# Table VIII · R6D v2 本机夜间计划与验收

2026-12-23。正式进度 R6C 0/2、R6D 0/11。已完成 R6D 的 11 组 XSim 诊断。每个方向只跑 2 帧或 2 次变换，以下数值供筛选。正式记录取自全量运行回包中 scope 为 FULL 的行。

## 睡前操作

只启动一次 "D:\sim\R6D\00_NIGHT.cmd"。自动调用同级 R6C 的 ADPCM，再运行 R6D 的 5 组 GSM 和 6 组 FFT。保持电脑供电和唤醒。状态查看用各自目录下 05_STATUS.cmd。意外中断重开联合入口，校验通过的组跳过，中断的组从头执行。04_COLLECT.cmd 可在退出后分别补收。

本机保留两个 RETURN 目录，并在 03_夜间回传 下按包保存。D 盘运行前每个镜像须至少有 2 GiB 空间。XSim 按程序结束标志退出，无墙钟超时。每镜像最多 12 亿拍，编译和展开各限 600 秒。R6C 单路，R6D 最多两路。按 8 小时安排，机器降为单路时可能跨过窗口。

## 统一实验口径

Vivado 2022.2，RV32IM，BASE_MODE。对照为 G0 和 F0，全量 BIN 与原 R5A 一致。所有变体固定相同输入和算法输出精度。读取 CSR 0xC00，开始点在调用前，结束点在返回后。输入准备、参考检查和散列均在窗口外。长期预测的预展开、运行时位逆序等算法工作在窗口内。GSM 每方向 50 帧连续运行，重置状态后共 8 轮。解码用固定参考码流。FFT 正反方向各 250 次，每次重新装入 512 点输入。每轮检查散列，最终输出逐字节比对，逐笔周期之和须与整组计数相等。全部结果保留同一版本的两个方向。

论文值为 GSM 编码 260,000 周期/帧与 61.5 帧/s、解码 220,000 与 72.7。FFT 110,000 周期/次与 145 次/s、IFFT 120,000 与 133。括号为相对论文偏差。速率用 16,000,000 除以未舍入的平均周期，代表 16 MHz 折算。正式验收同时要求功能通过和周期、速率两项绝对偏差均 ≤5%。

## GSM 短测

"""+table('G','|组|编码周期/帧|编码帧/s|解码周期/帧|解码帧/s|')+"""

G4 只在长期预测中恢复 94 处原生读取。G2 将范围扩大到编码专用路径的 276 处。对比 G0、G4、G2 可量化预测器和其余编码路径的贡献。G1 采用数据复用，保留全字访问。G3 将原生读扩大到编解码库共 353 处，解码周期进一步下降，解码与论文的差距扩大。短测只覆盖前两帧，正式运行须复核余下 48 帧及每轮状态。

## FFT 短测

"""+table('F','|组|FFT 周期/次|FFT 次/s|IFFT 周期/次|IFFT 次/s|')+"""

F0、F1、F2 分别使用预计算表、分级交换和递推进位。F3、F4、F5 按对应顺序改用分块遍历。比较 F0 与 F3、F1 与 F4、F2 与 F5 可以隔离遍历顺序的影响。输入固定，重复变换检查稳定性，样本范围限于当前输入。

## 正式程序存储占用（字节）

|组|.text|.rodata|.data|.bss|BIN 含填充|
|---|---:|---:|---:|---:|---:|
"""+'\n'.join(sizes)+"""

GSM 固定停止地址 54260，FFT 固定停止地址 7668。BIN 长度受链接填充影响，比较代码规模看 .text。细分见 02_验收/v2/size。

## 证据与版本

- 00_执行计划.md 为首版 8 组计划，当前 11 组按 [[01_本机/执行计划_v2]] 执行。G4、F4、F5 是首版短测后补充的探索对照。保留所有变体，逐项列示。
- 首版首轮在 G1、F1 运行中中断，复核后跳过已完成的 G0、F0，续跑通过 8/8。中断现场见 02_验收/v1 的回传包 work/history。v2 重新解压验证 11/11，自动与手工补收回包均已复核 CRC、SHA256、22 条诊断记录及每组逐笔数据。
- 02_验收/v2 下有 02_SMOKE.log、metrics.csv、复核.txt、手动正式参数和两个回传 ZIP。原始数据在回传内 work/smoke/runs/组号 下的 run.txt、ram.txt、per_call.csv 与 record.json。联合调度通过模拟启动接口验证，手动模式核到全量 go.f 参数。本次限软件与整核行为仿真，未上板、未综合或布局布线。
- 01_本机/R6D.zip 内有源码、预编译镜像、构建命令、操作与手动仿真说明。正式镜像参数为 full，诊断镜像名带 _diag。回传 summary.json 的 FULL_DONE 表示运行与功能检查完成，性能结论按 metrics.csv 的 FULL 行和 both_in5 字段逐项判断。两个方向均达标方可称整组达标。
"""
write(out/'00_夜间运行与验收_v2.md',report)
heading='## 2026-12-23 · Table VIII 夜间队列 R6D v2 已验收，待正式启动'
desc=r"""本机一次启动 D:\sim\R6D\00_NIGHT.cmd，先顺序完成 R6C 的 ADPCM 原版与优化版，再以最多两路运行 R6D 的 5 组 GSM、6 组 FFT/IFFT。R6A、R6B 仍由两台外部分工机器负责。R6D 解压后 Vivado 2022.2 XSim 功能短测 11/11，每方向 2 帧或 2 次。正式进度本轮 R6C 0/2、R6D 0/11。

GSM 编码 G0 为 391,039 周期/帧，G4 只改预测器后为 293,413.5，G2 改编码路径后为 244,085（相对论文 −6.12%，速率 +6.59%）。G3 解码进一步加快，偏差扩大。FFT 同时对比 3 种置换和 2 种遍历。正式规模 GSM 每方向 50 帧 × 8 轮，FFT 每方向 250 次，按同版本双向记录、未舍入周期和 16 MHz 折算速率判断 ±5%。[[P1.5_非位图统一架构/v1/P1.5N/11_R6D夜间复测/00_夜间运行与验收_v2|各组偏差、启动与验收记录]]"""
for path in [p/'各表优化策略.md',p/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
    raw=path.read_bytes()
    if heading.encode() in raw:
        continue
    pos=raw.index('## 2026-12-23 · R6 三机配对包'.encode())
    cp(path,out/'05_同步前备份'/path.name)
    add=(heading+'\n\n'+desc+'\n\n').replace('\n','\r\n' if b'\r\n' in raw else '\n').encode()
    tmp=path.with_suffix('.r6d_part')
    write(tmp,raw[:pos]+add+raw[pos:])
    assert path.read_bytes()==raw
    tmp.replace(path)
    assert path.read_bytes().replace(add,b'',1)==raw
    print('Updated',path.name)
