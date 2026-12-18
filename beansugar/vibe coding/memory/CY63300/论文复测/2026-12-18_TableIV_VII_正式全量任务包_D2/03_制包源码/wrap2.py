for p in a.glob('*/零*.md'):
 p.write_text(p.read_text(encoding='utf8').replace('先读我.txt','先读我.md'),encoding='utf8')
(a/'docs/delivery.py').write_text(P('gate2.py').read_text().replace('ROLE2',k))
for title,action in [('01_START','start %*'),('03_RECOVER','recover')]+[('02_RESUME','resume')]:
 (a/(title+'.cmd')).write_text('@echo off\ncd /d "%~dp0"\nif not exist RETURN mkdir RETURN\npython -V > RETURN\\bootstrap.txt 2>&1\nif errorlevel 1 goto fail\npython -X utf8 -B docs\\delivery.py '+action+'\nif errorlevel 1 goto fail\necho Send the indicated ZIP in RETURN\nif not defined CY_BATCH pause\nexit /b 0\n:fail\necho FAILED - send latest FAILED ZIP or bootstrap.txt and screenshot\nif not defined CY_BATCH pause\nexit /b 1\n')
spec=('IV9。LDMeta、受检读写命中与未命中共10组流，每组预热1000圈，未命中每圈9次，正式10万操作 × 20轮。另有BASE、串行、八路各两档连续分配释放，每档预热1000对、10万对 × 20轮。前四行固定状态每轮8/1/1/1次，仅诊断。第5、10行按原任务限制未验证。核对 rounds.csv 440行、continuous.csv 120行。重复确定性输入仅检查重复性。' if iv else 'VII V7tag。正常BASE、正常防护、BND/UAF/DF/PROV/ILLOP/FLOW/GEN共9组，各10万中断，固定间隔10万拍，合计约900亿拍。每个异常场景在第5次中断后触发一次，非10万次异常。核对 all_IRQ.csv、9份逐事件CSV、7份异常JSON。历史复算单列，须复核告警和硬件码，不能据此直接判定检测通过。')
(a/'00_先读我.md').write_text('# '+k+''' D2 正式任务
1. Windows 64位，解压至本地短英文路径，如 D:\\D2。安装 Python 3.10+、Icarus 12、xPack riscv-none-embed GCC 8.3，python、iverilog、vvp、riscv-none-embed-gcc/objcopy/objdump/nm 均在 PATH。离线 RTL，无需板卡或100 MHz时序收敛。
2. 双击 01_START.cmd 一次。检查 → 独立自检 → 全量 → 核查 → 自动打包。保持供电，关闭自动睡眠。按多天以上安排，尤其VII，未标定完工时间。看 RETURN 下时间目录 trace.txt 和 engine/out/run_*/commands.txt、CSV。禁止并开。docs 内零基础 Vivado 教程仅用于手动观察，详见 engine/README.md。
3. 仅将 RETURN/RETURN_'''+k+'''_D2_FULL_REVIEW_时间.zip 原样传给发包负责人，附姓名、版本、耗时、异常。FULL_REVIEW 仅表示任务跑完待复核。自检、audit 及历史数据不得纳入正式值。
4. 失败发 FAILED 包。中断后确认进程已退出，双击 03_RECOVER.cmd 补收所有输出，发 RECOVER_NOT_VERIFIED 包。无包发 bootstrap.txt 和截图。保留现场，重新解压新目录重跑，不跨任务复用。
## 规模与边界
'''+spec+('''
中断先补收。02_RESUME.cmd 重新自检，在同一解压目录按独立 vvp 轮次核对工具、输入、参数与输出，重解析命中的记录。无匹配、未完成或带波形的轮次重跑。不可从轮内继续。''' if iv else '''
## 长任务
正常运行无需参数。02_RESUME.cmd 重新自检，复查本目录相同程序、工具版本及哈希的已完成场景，当前未完成场景从头跑。不复用历史对照。先补收旧记录。
负责人分机时，另开独立解压目录，在地址栏输入 cmd 回车，执行 python -X utf8 -B docs/delivery.py split BND（最后一个参数换成 BASE SEHTAG BND UAF DF PROV ILLOP FLOW GEN 中的一项）。发 PART 包，九项逐一核对后才算齐。不能拼接一个场景的时间线。每机每次先跑所有自检。
本机制每场景100亿拍，即使每秒1万拍也需约11.6天，九项串行约104天。此为预算示例，非承诺工期。每场景结束查看 all_IRQ.csv。自检10次只查流程，历史和自检不计入正式。
'''),encoding='utf8')
(a/'seal.json').write_text(json.dumps({p.relative_to(a).as_posix():sha(p) for p in a.rglob('*') if p.is_file() and p.name!='seal.json'}))
with zipfile.ZipFile(k+'_D2.zip','w',8) as z:
 for p in a.rglob('*'):
  if p.is_file():z.write(p,p.relative_to(a.parent))

