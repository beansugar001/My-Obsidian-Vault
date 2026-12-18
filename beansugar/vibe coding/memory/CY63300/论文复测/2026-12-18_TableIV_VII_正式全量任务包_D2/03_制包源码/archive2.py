from pathlib import Path as P
import zipfile,hashlib,shutil,csv,json
d=P(P('validatedPath').read_text().strip())
o=P('2026-12-18_TableIV_VII_正式全量任务包_D2')
zdir=o/'01_发给同学'; v=o/'02_制包验收';code=o/'03_制包源码'
for p in [zdir,v,code,o/'04_正式回传',o/'05_原始证据',o/'06_分析与报告']:p.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for p in 'build2.py gate2.py wrap2.py ivcache2.py scene2.py neg2.py validate2.py reuse2.py archive2.py probe2.py'.split():shutil.copy(p,code)
for k in ['TIV','TVII']:
 a=d/k
 zipname=k+'_D2.zip'
 with zipfile.ZipFile(zipname) as z:
  assert not z.testzip() and all(z.read(x)==(d/x).read_bytes() for x in z.namelist())
  assert "launch('audit' if audit else 'run')" in z.read(k+'/docs/delivery.py').decode()
  assert b'--audit' not in z.read(k+'/01_START.cmd')
 b=v/k;shutil.copytree(P('evidence2')/k,b,dirs_exist_ok=True)
 assert (b/'reuse.txt').exists()
 shutil.copy(d/(k+'.log'),b/'launcher.log')
 shutil.copy(next((a/'RETURN').glob('*RECOVER*.zip')),b/'recovered_after_audit.zip')
 with zipfile.ZipFile(next(b.glob('*AUDIT_ONLY*.zip'))) as z:
  assert not z.testzip()
  for x in z.namelist():
   if x.endswith('/audit.json'):
    for y,h in json.loads(z.read(x)).items():
     assert sha(next((a/'engine/out').glob('audit_*'))/y)==h
 out=next((a/'engine/out').glob('audit_*'))
 for f in (['rounds','continuous','coverage','table_IV','table_IV_W8'] if k=='TIV' else ['all_IRQ','historical_review']):
  shutil.copy(out/(f+'.csv'),b)
 shutil.copy(zipname,zdir)
with zipfile.ZipFile(o/'IV_VII_D2_统一分发.zip','w',8) as z:
 for p in zdir.glob('*.zip'):z.write(p,p.name)
with zipfile.ZipFile(o/'IV_VII_D2_统一分发.zip') as z:
 assert len(z.namelist())==2 and not z.testzip()
 for x in z.namelist():assert z.read(x)==(zdir/x).read_bytes()
(o/'回收登记.csv').write_text('任务,发包SHA256,执行人,机器,场景,状态,回包哈希,复核\n'+''.join(p.name+','+sha(p)+',待登记,待登记,全量,待回传,,\n' for p in zdir.glob('*.zip')),encoding='utf-8-sig')
(o/'00_负责人先读.md').write_text('''# Table IV、VII 正式全量任务包 D2 · 2026-12-18
[[CY63300_SEHTAG_论文复测实验规划与执行规范]] · [[CY63300_SEHTAG_论文复测进度表]]

## 下发
将 01_发给同学 内两个 ZIP 分别发给执行人。统一分发 ZIP 为相同两包的外层封装，先拆一层。请不要覆盖正在执行的 D1。解压短英文路径，双击 01_START.cmd，不加参数。Windows + Python 3.10+、Icarus Verilog 12、xPack riscv-none-embed GCC 8.3。正式仿真不走 XSim，手动学习见 docs。无板卡、无需 R8 收敛。
- 返回 RETURN 下 FULL_REVIEW 包，登记执行人、环境、时间及哈希。发生故障保留 FAILED，03_RECOVER 补收，02_RESUME 自检后续跑。部分、历史、自检、验收、失败不得算正式全量结果。
- 检查环境 → 独立自检 → 新建目录执行正式任务 → 核对覆盖 → 自动收包。长测完成后另行核对日志，审查超过10%的偏差，±15%为目标，禁止选优代替主设计。

## 表 IV
沿用 IV9 的作者参考文件、测量边界和 RTL。串行作主对照，八路单列。BASE 采用 256 个 64 B 块的空闲链表，防护分配请求 32 B、标签15。连续分配释放以对为单位，扣同轮空循环，严禁平分当单操作耗时。安全停顿按 x31 标记 3 到 4 的 CSR 快照与测试台交叉核查。计数实现为重建，未证实与原作者逐拍一致。
10组访存流和6组连续分配释放各20轮，每轮10万操作或对。固定布局4类 × 3模式 × 20轮另列。原任务 IV_指令延迟.md 限定异常只复核历史，表内第5、10行仍未验证，无权拿 VII 延迟填补。正式核对 rounds 440行、continuous 120行、完整性和波形。不能称10行全复现。

## 表 VII
依据旧 D1 的 sensor_control.c 对照记录、V7tag、12月16日 t7_joint_fw.S 现有七个条件分支与 D1 正常固件。保留正常版四块轮转及工作寄存器修正。重建背景均值仍取前8字。t0 中断请求至 t4 入口，另列 t5 主体、t6 恢复。异常从出错指令执行至陷阱入口、恢复标记分开报告。故障情景核对 f_alarm、hat_cnt、tcu_cnt、mcause、重入、fault_handled。部分 TCU 路径 alarm_cycles 可为0，不能仅凭这一项判定漏检，也不能只看固件 PASS。
9场景各100000中断，间隔100000拍，每个异常场景仅一次注入。合计约900亿拍。若要在48小时内单机跑完，平均须超过52万仿真拍/秒，不应承诺周日前完成。按说明分机可把单机工作降到100亿拍，仍需先核算速度。分机每人交 PART，按同版哈希和9个不同场景核齐，不能把一项分段重置。未测 FPGA 实时时间。

## 验收证据与限制
02_制包验收 按包分开。最终内包实际解压，用同一 01_START.cmd 加制包专用 --audit 执行真实 GCC、Icarus、vvp。IV 自检19、验收37操作两轮，VII 自检10次间隔512、验收14次间隔640，均非正式结果。核过回传CRC、篡改与错包拦截、补收及独立单元缓存损坏重算。续跑在验收模式测试，同学端未执行正式全程。汇报前仍需复核正式环境、长时稳定性、分类及差值。分机正式入口未跑全程。未修改已有论文指标、Word或历史包。
正式参数另用 probe2.py 检查首次编译及调度，主动在仿真前中止，记录 formal_dispatch_probe.txt。首次探针未能及时截住 IV 首个 vvp，已单独结束临时探针进程，未取数。TIV/pre_fix 另留此前 vvp -V 被误识别为仿真导致的失败包，已修正为仅匹配带 ROM 的命令并重新验收。旧包不可下发。
03_制包源码 为制包与验收脚本快照，输入为解压至 d2src 的 D1 两包，另放入 12 月16日联合补测的 t7_joint_fw.S 到 TVII/engine/fault.S。运行 build2.py。执行同学只需要各自下发包。
''',encoding='utf8')
(o/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.relative_to(o).as_posix()+'\n' for p in sorted(o.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt'),encoding='utf8')
print(o)

