from pathlib import Path as P
import os,shutil,zipfile,hashlib,tempfile,subprocess as sp,sys
out=P('deliveryD1');out.mkdir(exist_ok=True)
for role in sys.argv[1:]:
 k='T'+role
 t=out/k;t.mkdir()
 a=t/k;a.mkdir();docs=a/'docs';docs.mkdir()
 with zipfile.ZipFile(next(P('four9',role).glob('Table*.zip'))) as f:
  f.extractall(a/'engine')
  assert all((a/'engine'/p).read_bytes()==f.read(p) for p in f.namelist())
 shutil.copy('delivery.py',docs)
 (docs/'role.txt').write_text(role)
 for n in ['RETURN']+(['TRANSFER'] if role in ('V','VI') else []):
  (a/n).mkdir()
  (a/n/'说明.txt').write_text(('把本次生成的 RETURN_Table 开头的 ZIP 原样发给任务负责人。没有 ZIP 就发最新 console 日志或报错截图。' if n=='RETURN' else ('仅把 core_handoff.zip 发给表 VI 同学。' if role=='V' else '请把表 V 同学发来的 core_handoff.zip 原名放在这里，不要解压。')),encoding='utf-8-sig')
 for file,job in [('01_START','smoke'),('02_RUN','run'),('03_RECOVER','recover')]+([('PILOT','pilot')] if role=='VII' else []):
  (a/(file+'.cmd')).write_text("""@echo off
cd /d "%~dp0"
if not exist RETURN mkdir RETURN
python -V >RETURN\bootstrap.txt 2>&1
if errorlevel 1 goto err
python -B docs\delivery.py """ .replace(chr(8),'\\b').replace('docs'+chr(92)+'delivery','docs/delivery')+job+"""
set "rc=%errorlevel%"
if not "%rc%"=="0" echo See RETURN for FAILED zip or console log
goto end
:err
echo Python unavailable. Send RETURN/bootstrap.txt
set "rc=1"
:end
if not defined CY_BATCH pause
exit /b %rc%
""")
 title={'IV':'指令延迟与安全停顿','V':'CPU 和系统资源','VI':'整核时序、模块资源与功耗','VII':'正常中断周期与历史记录复核'}[role]
 special={'IV':'长测可能需要多天，固定布局和连续分配对不能混算。','V':'先做短测。两核成功后若系统仍在运行，可把 engine/out/run_数字/core_handoff.zip 单独复制给表 VI 同学，不移动原件。正常结束也会复制到 TRANSFER。只给表 VI 同学这个原名文件，给负责人仍发 RETURN 结果。','VI':'先短测。等表 V 发来 core_handoff.zip，原名放到 TRANSFER，别解压，再做 02。缺包会停止，避免重复综合。若负责人明确安排独立构建，只在全新目录完成 01 后在 cmd 输入 set CY_VI_LOCAL=1 再执行 02_RUN.cmd。','VII':'只跑正常中断 RTL，七类异常复核旧日志。01 后建议先双击 PILOT.cmd，回传 pilot 包。02 每核约100亿拍，按负责人排期执行，不要等长测再交短测。'}[role]
 env='Python 3.10+、Icarus Verilog 12、xPack riscv-none-embed GCC 8.3（含 objcopy、objdump、nm）' if role in ['IV','VII'] else 'Python 3.10+、Vivado 2022.2（Zynq-7000）。若找不到 Vivado，打开 cmd，执行 call D:\\Xilinx\\Vivado\\2022.2\\settings64.bat（按安装位置改），再 cd /d D:\\'+k+' 并输入对应 cmd 文件名'
 (a/'00_先读我.txt').write_text(f"""表 {role} · {title} · D1 · 离线，无需板卡
你只需要用顶层按钮。不要直接运行 engine 内的命令。不要改源码和参数。

第一步  完整解压到 D:\\{k}，避免中文、空格、长路径。安装 {env}，确保对应工具在 PATH。
第二步  双击 01_START.cmd，自动检查、短测和打包。窗口结束后打开 RETURN，立即把最新 RETURN_Table{role}_smoke_DONE_时间.zip 原样发给任务负责人。无需手动压缩。
第三步  {special}
第四步  确认短测已交且排期允许，再双击 02_RUN.cmd。结束后把 RETURN_Table{role}_run_DONE_时间.zip 原样发给同一负责人。DONE 只表示执行结束，不能表示达到论文指标。

出错怎么办
• 有 FAILED 包也立即发，说明卡在哪一步，不要覆盖重跑。没有 ZIP 就发 RETURN 内最新 console 日志、bootstrap.txt 和报错截图。
• 断电、关窗或忘了回传，先确认已经停下，再双击 03_RECOVER.cmd。它会按每个历史目录分别打包。发对应阶段、时间的包，INCOMPLETE 表示未完成。不要把 check 当正式结果。
• 同一目录同一时间只能开一个按钮。重新做正式实验请重新解压到空目录。保留原始文件直至负责人确认。
• 文件太大请用组内约定的文件传输方式原样发送，不删报告或只交截图。

随文件发一句话
表 {role}｜姓名｜短测或正式｜工具版本｜完成或失败｜耗时｜异常说明
手动学习看 docs/零基础手动Vivado仿真.md，详细原理看 engine/README.md。手动演示仅供学习，不替代自动交付。
""",encoding='utf-8-sig')
 p='零基础手动Vivado仿真.md'
 s=(a/'engine'/p).read_text(encoding='utf-8-sig').replace('cd /d D:\\'+k,'cd /d D:\\'+k+'\\engine')
 (docs/p).write_text('本教程只用于手动学习。正式执行和回传一律以顶层 00_先读我.txt 为准。先进入 engine 子目录。\n\n'+s,encoding='utf-8-sig')
 z=t/(k+'_D1.zip')
 with zipfile.ZipFile(z,'w',8) as f:
  for p in a.rglob('*'):
   if p.is_file():f.write(p,p.relative_to(t))
 d=P(tempfile.mkdtemp(prefix='d1'))
 with zipfile.ZipFile(z) as f:assert not f.testzip();f.extractall(d)
 (t/'path.txt').write_text(str(d/k))

