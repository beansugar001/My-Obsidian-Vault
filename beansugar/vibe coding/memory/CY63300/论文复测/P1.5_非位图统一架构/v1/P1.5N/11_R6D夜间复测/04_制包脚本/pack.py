from pathlib import Path
import sys,json,shutil,zipfile,hashlib
base=Path(__file__).resolve().parent
p=base/sys.argv[1]/'R6D'
prior=base.parent/'R6split/v1/R6C'
def put(f,s):f.write_bytes(s.encode())
def read(f):return f.read_text(encoding='utf8')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def cp(src,d):shutil.copyfile(src,d)
cp(base/'night.py',p/'night.py')
cp(base/'audit.py',p/'engine/common/audit.py')
cp(base/'plan.md',p/'实验计划.md')
cp(base/'build.py',p/'build_record.py.txt')
s=read(prior/'engine/common/dispatch.py')
put(p/'engine/common/guard.py','import os\nfrom contextlib import contextmanager\n'+s[s.index('@contextmanager'):s.index('def load(')])
for name,mode in [('00_NIGHT','after'),('01_START','start'),('02_SMOKE','smoke'),('03_RECOVER','recover'),('04_COLLECT','collect'),('05_STATUS','status')]:
    s=read(prior/'01_START.cmd').replace('engine\\common\\dispatch.py" --mode start','night.py" '+mode)
    s=s.replace('setlocal\n','setlocal\nif not exist "%~dp0work\\temp" mkdir "%~dp0work\\temp"\nset "TEMP=%~dp0work\\temp"\nset "TMP=%TEMP%"\nset "TMPDIR=%TEMP%"\n')
    put(p/(name+'.cmd'),s.replace('\n','\r\n'))
    if mode!='after':
        s=read(prior/'01_START.sh').replace('engine/common/dispatch.py" --mode start','night.py" '+mode)
        put(p/(name+'.sh'),s)
s=read(prior/'manual.py').replace("cfg=json.loads((root/'config/server.json').read_text(encoding='utf8'))","cfg={'min_free_gb':2.0,'task_timeout_sec':None}")
put(p/'manual.py',s)
put(p/'零基础手动Vivado仿真.md',read(prior/'零基础手动Vivado仿真.md').replace('R6C','R6D').replace('A1','G1').replace('原版 A0','G0、G2、G3、F0、F1、F2 或 F3'))
put(p/'00_先读我.md',"""# 本机夜间实验

**睡前只启动 00_NIGHT.cmd 一次。** 目录使用 D:\\sim\\R6D，与 D:\\sim\\R6C 并列。先自动调用 R6C 的 01_START.cmd，已完成的 ADPCM 会复核后跳过，然后启动 R6D。请保持供电、关闭自动睡眠并确保有足够磁盘空间。R6C 单路，R6D 最多两路。两个阶段分开保存。若 R6C 返回错误则记录退出码，继续独立的 R6D 实验，最后返回非零状态。按 8 小时安排，不强行截停。

R6D 单独执行用 01_START.cmd。自动检查冻结输入和 Vivado XSim，先跑 8 个短测，再对通过的候选逐个展开正式规模。GSM 诊断每方向 2 帧、正式 400 帧。FFT 正反诊断各 2 次、正式各 250 次。保留完整核验。只做诊断用 02_SMOKE.cmd。在原目录重跑 00_NIGHT.cmd 可分别核查两批记录，03_RECOVER.cmd 只续 R6D，跳过已通过的完整项目，未完成的单项从头重跑。运行中用 05_STATUS.cmd 查看 R6D，ADPCM 阶段使用 R6C 下的 05_STATUS.cmd。

XSim 没有墙钟超时，编译与展开各 600 秒，镜像上限 12 亿拍。运行时工作盘低于 2 GiB 则不再启动新镜像。常规环境是 Windows、Python 3.9+、Vivado 2022.2。临时文件随 work 写入当前盘，R6D 独立 Linux 入口为 bash 01_START.sh。本机联合入口只适用 Windows。使用预编译镜像即可。

本机运行保留 R6C 和 R6D 各自 RETURN 的最新 ZIP，并尝试自动同步到本机 Obsidian 的 11_R6D夜间复测/03_夜间回传。04_COLLECT.cmd 只补收所在包。R6D 回包内 status.csv 看运行状态，metrics.csv 只筛选 FULL 看正式数据，work/formal 下每项有原始日志、RAM 和逐笔 CSV。即使出现部分失败也保留结果。未达精度的测量照常记录。

表 VIII 均按 16 MHz 折算，双指标使用未舍入值判断。GSM 的 15、16 分别为编码、解码，FFT 的 11、12 分别为正反变换。对照见实验计划.md。G0、F0 全量镜像与 R5A 原版逐字节相同。新增变体依赖同一整核和相同输入。源码和构建命令位于 engine/table08/sources，FW10、FW12 保留原始输入，其余目录按实验编号存放。生成器副本用于追溯，重建需原 R5A、R6C、Obsidian 参考文件及交叉工具链。""")
doc=p/'00_先读我.md'
put(doc,read(doc).replace('8 个短测','11 个短测'))
doc=p/'零基础手动Vivado仿真.md'
put(doc,read(doc).replace('可换成G0、G2、G3、F0、F1、F2 或 F3','可换成 G0、G2、G3、G4、F0、F1、F2、F3、F4 或 F5'))
for f in p.rglob('*.py'):compile(read(f),str(f),'exec')
put(p/'SHA256SUMS.txt',''.join(sha(f)+'  '+f.relative_to(p).as_posix()+'\n' for f in sorted(p.rglob('*')) if f.is_file() and f!=p/'SHA256SUMS.txt'))
z=p.parent/'R6D.zip'
with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as a:
    for f in sorted(p.rglob('*')):
        if f.is_file():a.write(f,f.relative_to(p.parent))
print(sha(z),z.stat().st_size)
