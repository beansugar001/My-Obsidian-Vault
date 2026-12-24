from pathlib import Path
import hashlib,sys,zipfile,json,shutil,struct
base=Path(__file__).resolve().parent
orig=Path(sys.argv[1])
def read(f):return f.read_text(encoding='utf8')
def write(f,s):
    f.parent.mkdir(exist_ok=True,parents=True)
    f.write_bytes(s.encode())
def hashfile(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def js(f,obj):write(f,json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
assert hashfile(orig)=='1ab51be4bd0ca4d16d675ada127c79abba8312dd13cb711993a282a45cef0fe2'
build=base/sys.argv[2]
build.mkdir()
with zipfile.ZipFile(orig) as z:
    assert z.testzip() is None
    z.extractall(build)
src=build/'R6'
for line in read(src/'SHA256SUMS.txt').splitlines():
    h,n=line.split('  ',1)
    assert hashfile(src/n)==h
old=src/'engine/common'
master=json.loads(read(src/'config/tasks.json'))['tasks']
for pkg,who,exper,ctrl,cand,scale,why,workers in [
 ('R6A','服务器同学','Bitcount','B2','BF','8192 个 32 位字 × 1200 轮，每版主算法和 LUT8 都跑完整 9830400 字','原版每轮循环用移位、掩码及乘法统计两个字。候选新增组合计数树，自定义指令将一个字的计数和累加合并。每笔与逐位计数核对，再由 LUT8 交叉校验。候选需 R6_POP 宏，原版关闭。两版的硬件架构分开报告，资源增量与主频留待综合和实现验证。',2),
 ('R6B','同学二','CRC32','C0','C2','每段 32768 字节 × 250 轮，保留全部三段','原版每次处理一个字，候选展开成四个字，减少循环判断。镜像含填充由 1024 增至 2048 字节。主列预先选第一段 M8，其余两段 E8、E13 同步保留在日志，校验三段结果及计时端点。',2),
 ('R6C','本机夜间','ADPCM','A0','A1','8000 个样本 × 80 轮，编码及解码各 640000 样本','候选把编码常用分支放在顺序路径上，并直接计算索引更新。镜像含填充由 2048 增至 4096 字节。编码 E3 是优化目标，解码 E9 同步回归，预期保持稳定。逐字核对 4000 字输入、1000 字压缩数据和 4000 字解码数据。已有历史全量，本包用于同一环境配对复核。',1)]:
    out=build/pkg
    c=out/'engine/common'
    c.mkdir(parents=True)
    b=out/'engine/table08'
    (b/'images').mkdir(parents=True)
    shutil.copytree(src/'engine/rtl',out/'engine/rtl',ignore=shutil.ignore_patterns('*.diff'))
    shutil.copy(src/'engine/table08/tb_bench.v',b)
    ts=[]
    for name in [ctrl,cand]:
        task=next(t.copy() for t in master if t['id']==name)
        task.update(group=pkg,queue=pkg)
        ts.append(task)
        for tag in [name,name+'_diag']:
            shutil.copytree(src/'engine/table08/sources'/tag,b/'sources'/tag)
            for ext in ['bin','hex']:shutil.copy(src/'engine/table08/images'/(tag+'.'+ext),b/'images')
            raw=(b/'images'/(tag+'.bin')).read_bytes()
            assert raw==b''.join(struct.pack('<I',int(x,16)) for x in read(b/'images'/(tag+'.hex')).splitlines())
            assert raw[task['park']:task['park']+4]==b'\x6f\0\0\0'
    js(out/'config/tasks.json',dict(total_tasks=2,tasks=ts))
    js(out/'config/server.json',dict(package_version=pkg,groups={pkg:exper},max_workers=workers,min_free_gb=2.0,task_timeout_sec=None,source_sha256=hashfile(orig)))
    for name in ['env_check.py','reference.py']:shutil.copy(old/name,c)
    s=read(old/'runner.py').replace('import model_mc','')
    s=s[:s.index('        if mode == "offline_t9"')]+s[s.index('        if mode == "bench"'):]
    s=s[:s.index('        elif mode == "irq"')]+s[s.index('        manual=srv_cfg'):]
    s=s[:s.index('        elif mode == "irq"')]+s[s.index('        res["wall_sec"]'):]
    write(c/'runner.py',s)
    s=read(old/'validators.py')
    s=s[s.index('import csv,'):s.index('def parse_regions_raw')]+s[s.index('def validate_bench'):s.index('def validate_fifo')]
    write(c/'validators.py',s)
    write(c/'audit.py',read(old/'audit.py').split('def timing(')[0])
    shutil.copy(base/'collect.py',c/'collector.py')
    s=read(old/'dispatch.py').split('def run_group(')[0]
    s=s.replace('    collector.build_return_zip("SMOKE" if smoke else "FULL", f"{group}/{stage}")','')
    s=s.replace('            if last and last["status"] == "PASS":','''            if last and last["status"]=="PASS":
                try:
                    collector.replay(task,folder,smoke,last)
                except Exception as error:
                    last=dict(last,status="FAIL",note=str(error))
            if last and last["status"] == "PASS":''')
    write(c/'dispatch.py',s+read(base/'dispatch_tail.py'))
    for f in src.glob('0[1-5]_*'):
        s=read(f)
        if f.suffix=='.cmd':s=s.replace('\n','\r\n')
        write(out/f.name,s)
    man=read(src/'manual.py')
    man=man[:man.index('tasks=')]+"""tasks={t['id']:t for t in json.loads((root/'config/tasks.json').read_text(encoding='utf8'))['tasks']}
if len(sys.argv)!=3 or sys.argv[1] not in tasks or sys.argv[2] not in ['diag','full']:
    sys.exit('Use an ID '+str(list(tasks))+' and diag or full')
if not env_check.verify_sha256sums()['ok']:sys.exit('input hash mismatch')
group=sys.argv[1]
diag=sys.argv[2]=='diag'
task=tasks[group]
"""+man[man.index('env=env_check'):].replace("group!='ALT'",'True')
    write(out/'manual.py',man)
    guide=read(src/'零基础手动Vivado仿真.md').split('\n6.')[0].replace('R6',pkg).replace('BF',cand).replace('可换成先读我里的任意组','可换成原版 '+ctrl).replace('若报错请保留这个目录。','若报错请保留这个目录。').replace('中断等待 T7_SUMMARY 和 irq.csv。','').replace('、IRQ 规模','').replace('RUN_'+cand,'01_START')
    write(out/'零基础手动Vivado仿真.md',guide)
    write(out/'00_先读我.md',f"""# {pkg} ｜ {who} ｜ {exper}

**Windows 双击 01_START.cmd，Linux 执行 bash 01_START.sh。跑完只发回 RETURN 文件夹中这次生成的一个 ZIP。** 正式完成文件名含 FULL_DONE。若有失败，照样发回最新 FAILED 或 INCOMPLETE 包和报错截图。多次运行按文件名末尾时间选最新，保留旧文件。

## 正式运行

1. 把整个压缩包解压到短英文路径，如 D:\\sim\\{pkg} 或 /data/{pkg}。不要从压缩包中直接打开。保持路径无空格。请提前安装 Python 3.9 以上和 Vivado XSim。Windows 可设置 VIVADO_BIN 指向 Vivado 的 bin，Linux 加载本机的 settings64.sh。已带预编译镜像，不依赖交叉编译器。
2. 运行 01_START。输入文件先核对 SHA-256，再对 {ctrl}、{cand} 各跑一次诊断。两个通过后自动进入两项正式实验。默认同时运行上限 {workers}，工作盘至少留 2 GiB，临时目录在 work 内。关闭自动睡眠。仿真不限制实际运行时间，编译和展开各限 600 秒，单镜像有 12 亿拍保护上限。
3. 运行时可开 05_STATUS 看进度。中断后在原目录运行 03_RECOVER。已通过的实验会复核原始记录并跳过，未完成的单项从头重跑，历史文件放在 history。程序停止后可运行 04_COLLECT 重新生成一个回传包。Linux 入口同名，使用 bash 加 .sh 文件。02_SMOKE 只验收诊断，结果标 SMOKE_ONLY。
4. 两个版本都通过功能校验时，先读回传中的 comparison.csv。区分 smoke 与 formal，只有 formal 行用于正式对照。周期减少百分比以原版为分母，另两列偏差以论文为分母。summary.json、metrics.csv、work 下的命令、输入配置、RAM、原始日志、校验清单都一起回传。FULL_DONE 只表示全量功能通过。单位周期与 16 MHz 折算速率对论文的偏差都不超过 ±5% 才记达标。仿真时钟不代表物理主频。

## 对照内容

原版 {ctrl} 与候选 {cand}。每版正式工作量为{scale}。诊断保留输入，仅执行 {ts[0]['diagnostic']['check']['M3']} 轮。{why}

原始工程来自冻结的 R6。表 VIII 采用基础整核 BASE_MODE。保留原 rdcycle 起止及工作量。所有候选按前期诊断筛选，性能以本机全量结果为准。无上板、综合或布局布线。

## 源码和重建

engine/table08/sources 每个目录附带汇编、链接脚本和反汇编。原始工具链为 xPack riscv-none-embed GCC 8.3.0。参数 -march=rv32im -mabi=ilp32 -nostdlib -nostartfiles -Wl,-T,link.ld，A0 与 A0_diag 额外使用 -Wl,--no-relax。输入 main.S 和同目录存在的 park.S。objcopy -O binary 后使用小端序每四字节转为一行八位十六进制，与 images 中冻结的 BIN 和 HEX 逐字节核对。日常运行无需重建。
""")
    for f in out.rglob('*.py'):compile(read(f),f.name,'exec')
    write(out/'SHA256SUMS.txt',''.join(hashfile(f)+'  '+f.relative_to(out).as_posix()+'\n' for f in sorted(out.rglob('*')) if f.is_file()))
    arc=build/(pkg+'_'+exper+'.zip')
    with zipfile.ZipFile(arc,'w',zipfile.ZIP_DEFLATED) as w:
        for f in sorted(out.rglob('*')):
            if f.is_file():w.write(f,f.relative_to(build))
    print(arc.name,hashfile(arc))
