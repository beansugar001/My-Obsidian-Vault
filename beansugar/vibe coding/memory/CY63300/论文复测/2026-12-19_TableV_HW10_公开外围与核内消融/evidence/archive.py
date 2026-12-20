from pathlib import Path as P
import os,shutil,hashlib,csv,re,time,sys
a=P(__file__).resolve().parent
os.chdir(a)
dest=P(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测')/'2026-12-19_TableV_HW10_公开外围与核内消融'
dest.mkdir(exist_ok=True)
def save(p):
 q=dest/'evidence'/p;q.parent.mkdir(exist_ok=True,parents=True)
 if not q.exists() or q.stat().st_size!=p.stat().st_size or q.stat().st_mtime_ns!=p.stat().st_mtime_ns:shutil.copy2(p,q)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for p in a.iterdir():
 if p.is_file():save(P(p.name))
for name in ['clean','cleancut','original','expand','cut','fixexpand','fixnodbg','fixlean','nodbg','lean']:
 for p in P(name).rglob('*'):
  if p.is_file() and p.suffix not in ['.vvp','.pyc']:save(p)
for p in [P('plan.md')]:shutil.copy2(p,dest/'01_提示词与审计.md')
jobs=['clean_BASE_SOC','clean_SEHTAG_SOC','cleancut_SEHTAG_SOC','original_BASE_CORE','original_SEHTAG_CORE','cut_SEHTAG_CORE','original_BASE_SOC','original_SEHTAG_SOC','expand_BASE_SOC','expand_SEHTAG_SOC','nodbg_BASE_SOC','nodbg_SEHTAG_SOC','lean_SEHTAG_SOC','fixexpand_BASE_SOC','fixexpand_SEHTAG_SOC','fixlean_SEHTAG_SOC','fixnodbg_BASE_SOC','fixnodbg_SEHTAG_SOC']
def read():
 vals={};hier=[];rows=[]
 for name in jobs:
  d=P(name)
  for x in ('console.txt','cmd.txt','synth.rpt','synth_h.rpt','vivado.log'):
   if (d/x).exists():save(d/x)
  log=(d/'console.txt').read_text(errors='replace') if (d/'console.txt').exists() else ''
  if 'SUCCESS ' not in log or 'BLACKBOX_COUNT 0' not in log:
   rows.append([name,'失败' if 'ERROR:' in log or 'out of memory' in log else ('综合中' if log else '排队')]+['—']*6);continue
  v=(d/'synth.rpt').read_text(errors='replace')
  counts=[float(re.search(r'^\| '+s+r'\s*\|\s*([\d.]+)',v,re.M)[1]) for s in ['Slice LUTs[*]','  Register as Flip Flop','Block RAM Tile','  Register as Latch']]
  for l in (d/'synth_h.rpt').read_text(errors='replace').splitlines():
   q=[s.strip() for s in l.split('|')]
   if len(q)>9 and q[1] in ['u_bnbcache','u_fnst','u_fnld','u_ldptr','u_tinyriscv','u_cpu','u_ram','u_rom','u_jtag_top','u_uart_debug','plm_0','timer_0','spi_0','gpio_0','uart_0','u_hat','u_mc_t4','(tinyriscv)','(u_tinyriscv)']:hier.append([name,q[1],q[3],q[7],q[5]])
  vals[name]=counts
  ref=([2660,974] if 'BASE' in name else [5004,3075]) if 'CORE' in name else ([13618,4291] if 'BASE' in name else [15930,6544])
  rows.append([name,'综合完成',*[f'{x:g}' for x in counts],*[f'{(x/y-1)*100:+.2f}%' for x,y in zip(counts,ref)]])
 head=['目录','阶段','LUT','FF','BRAM','Latch','LUT数值差','FF数值差']
 for fname,data in [('TableV.csv',[head]+rows),('层次.csv',[['目录','实例','LUT','寄存器总计含锁存器','LUTRAM']]+hier)]:
  with (dest/fname).open('w',newline='',encoding='utf-8-sig') as f:csv.writer(f).writerows(data)
 lines=['# Table V ｜ HW10 资源与功能核查','',f'当前有 {len(vals)} / {len(jobs)} 组通过综合并确认零黑盒。这里只报告 Vivado 2022.2 逻辑综合，未执行布局布线或实物测试。论文数据只作数值参照，不更新正式评级。','',
 '器件 xc7z020clg400-1，OOC，10 ns，4 线程。原 HW9 校验快照见 evidence/original。每组 console.txt 与 synth.rpt 在 evidence 下同名目录。核对完整层次用 synth_h.rpt。','',
 '|'+ '|'.join(head)+'|','|---|---|---:|---:|---:|---:|---:|']+['|'+'|'.join(row)+'|' for row in rows]
 lines+=['','## 同阶段成对差值（后者减前者）','']
 for x,y in [('clean_SEHTAG_SOC','cleancut_SEHTAG_SOC'),('original_BASE_SOC','clean_BASE_SOC'),('original_SEHTAG_SOC','clean_SEHTAG_SOC'),('original_SEHTAG_CORE','cut_SEHTAG_CORE'),('original_BASE_SOC','fixexpand_BASE_SOC'),('original_SEHTAG_SOC','fixexpand_SEHTAG_SOC'),('fixexpand_SEHTAG_SOC','fixlean_SEHTAG_SOC'),('fixnodbg_BASE_SOC','fixexpand_BASE_SOC'),('fixnodbg_SEHTAG_SOC','fixexpand_SEHTAG_SOC'),('nodbg_BASE_SOC','expand_BASE_SOC'),('nodbg_SEHTAG_SOC','expand_SEHTAG_SOC')]:
  if x in vals and y in vals:lines.append(f'- {x} → {y}，LUT {vals[y][0]-vals[x][0]:+g}，FF {vals[y][1]-vals[x][1]:+g}。')
 lines+=['','## 如何解释','',
 'original 是 HW9。原壳把 UART、SPI、GPIO、定时器集中到 s3，ROM/RAM 同步读，容量16/64 KiB。expand 使用公开顶层、作者 UART debug、JTAG、PLM、异步 ROM/RAM（各16 KiB，RAM 带标签），将原跨层观察寄存器改成故障输出。PLM 保留作者实现的4个字。存储深度、端口和读法同时改变，不能把系统增量全部归给外设。公开壳容量也不足以直接运行原64 KiB布局的软件。',
 'expand、nodbg、lean 用原地址，仅作诊断。堆在 0x20000000 与原定时器相撞。最初的写后读回会误通过，严格测试要求检查实际选中设备，复现 timer not routed to S2。fixexpand 为修正地址组，RIB 将 s1 RAM 映射至 0x2 段，s2 定时器至 0x1 段；fixnodbg 仅移除两个调试主设备。主组和关闭调试组均在 BASE 与 SEHTAG 执行了 CPU 指令读写 GPIO、UART、SPI、定时器、PLM、RAM。见各源目录的 *_strict.testlog。未验证调试协议全流程、全部存储深度或 CDC。',
 'cut 和 fixlean 是资源消融。将 bnbcache、fnld、fnst、ldptr 的实例输出置零，保留影子表。专用指令可能等待或丢失功能，禁止作为功能等价实现和正式面积结果。fixlean 仅核验普通外设和分配读写释放路径。不要从层次用量直接相减来估面积。','',
 '主组 clean 基于 fixexpand 补齐 RIB 的 s6 五个信号组合默认值，去除靠初始化保留旧状态的写法。cleancut 为核内消融对照。主表 FF 只取 Register as Flip Flop，锁存器另列。层次表的寄存器列含锁存器。首轮并发资源不足的记录见 first_*，失败不认定为零。','## 复核','源副本直接运行 python batch.py fixexpand:BASE_SOC 时应在新目录中操作，工作根目录需有 tmp，且不能有同名结果目录。Windows 路径与工具版本见 batch.py、strict.py。预先安装 Vivado、Icarus、xPack；离线模拟时按 strict.py 保留本地文件和目录布局。原始文件不可覆盖。']
 (dest/'00_结果与日志.md').write_text('\n'.join(lines),encoding='utf8')
 print(len(vals),flush=True)
 return len(vals)
for fail in a.glob('first_*'):
 for p in fail.glob('*.txt'):save(p.relative_to(a))
for i in range(241):
 n=read()
 if n==len(jobs) or 'watch' not in sys.argv:break
 time.sleep(30)
with (dest/'SHA256.txt').open('w',encoding='utf8') as f:
 for p in dest.rglob('*'):
  if p.is_file() and p.name!='SHA256.txt':print(sha(p),p.relative_to(dest),file=f)

