from pathlib import Path
from fractions import Fraction as F
from review import replay,sha
import io,sys,json,zipfile,contextlib,struct,re
assert __debug__
z=Path(sys.argv[1])
root=z.parents[2]
here=Path(__file__).resolve().parent
out=z/'17_R12H_SHA1完整调用'
send=out/'01_发给同学'
proof=out/'02_解压验收'
scripts=out/'03_制包与复核脚本'
v=Path('D:/CY_SIM/R12H_QA/v2')
qa=v/'qa'
src=v/'R12H_SHA1.zip'
digest=sha(src.read_bytes())
def put(f,s):
 if isinstance(s,str):s=s.encode('utf8')
 f.parent.mkdir(exist_ok=True,parents=True)
 if f.exists():assert f.read_bytes()==s,f
 else:
  with f.open('xb') as fd:fd.write(s)
 assert f.read_bytes()==s
def cp(f,d):put(d/f.name,f.read_bytes())
assert 'recovery and scale PASS' in (qa/'R12H_verify.log').read_text()
assert (qa/'R12H_rebuild.log').read_text().count('identical ')==12
assert (qa/'R12H_02_SMOKE_repeat.log').read_text().count('checked, skipping')==6
assert not (qa/'R12H/work/R12H/formal').exists()
assert len(json.loads((v/'extra/check.json').read_bytes()))==15
off=json.loads((v/'offline/R12H.json').read_bytes())
assert len(off)==6
files=sorted((qa/'R12H/RETURN').glob('*.zip'))
assert len(files)==3
results=[]
for f in files:
 o=io.StringIO()
 with contextlib.redirect_stdout(o):
  items=replay(src,f,True)
  try:replay(src,f)
  except AssertionError:print('rejected as full: OK')
  else:raise ValueError('smoke improperly accepted')
 results.append(items)
 put(proof/'回传复核'/(f.stem+'.txt'),o.getvalue())
 cp(f,proof/'回传复核')
assert results[0]==results[1]==results[2]
rows=[]
close=[]
with zipfile.ZipFile(src) as a:
 for t in off:
  k=t['variant']
  assert t['sha256']==sha(a.read('R12H/engine/table08/images/'+k+'.bin'))
  spec,=[s for s in items if s['task']==k]
  info=a.read('R12H/engine/table08/sources/'+k+'/size.txt').decode()
  size=int(re.search(r'^\.text\s+(\d+)',info,re.M)[1])
  val=F(int(spec['cycles']),32768);rate=16/val
  dc=100*(val/48-1);dr=100*(rate/F(33,100)-1)
  if k!='H0' and max(abs(dc),abs(dr))<=5:close.append(k)
  parts=' / '.join(spec[field+'_cycles'] for field in ['init','update','final']) if k!='H0' else '批计时'
  rows.append(f'|{k}|{size}|{parts}|{float(val):.5f}|{float(dc):+.2f}%|{float(rate):.6f}|{float(dr):+.2f}%|')
  folder,=(qa/'R12H/manual').glob(k+'_full_*')
  prm=folder/'runs'/k
  assert '/'+k+'.hex ' in (prm/'go.f').read_text()
  for fn in ['x.f','e.f','go.f']:cp(prm/fn,proof/'手动正式参数'/k)
  run=qa/'R12H/work/R12H/smoke/runs'/k
  assert 'qtag' in (run/'elab.txt').read_text(encoding='utf8',errors='ignore')
label='、'.join(close) if close else '无'
print(*rows,sep='\n')
print(label)
for f in qa.glob('*.log'):cp(f,proof)
for f in here.iterdir():
 if f.is_file():cp(f,scripts)
for f in (v/'offline').iterdir():
 if f.suffix in ('.ram','.json'):cp(f,proof/'全量指令级功能')
cp(v/'extra/check.json',proof/'附加输入功能')
put(proof/'制包过程.md','首次构建 v1 在历史 H0 链接时缺少 park_entry，未生成可下发包。v2 已恢复 FW05 原有 park.S，H0 正式 BIN 与冻结版本相同。所有验收针对 v2。')
cp(src,send)
put(send/'SHA256SUMS.txt',digest+'  '+src.name+'\n')
(out/'04_正式回传').mkdir(exist_ok=True)
put(out/'给同学的转发说明.md',r'''请等 R10A 排序结束，保留并发回原 ZIP，然后运行 R12H_SHA1.zip。两包分开解压、分开回传。

Windows 解压至 D:\sim\R12H，确保其中直接能看到 01_START.cmd，双击一次即可。Linux 在包根目录加载 Vivado 环境后运行 bash 01_START.sh。需 Python 3.10 以上和 Vivado XSim，工作盘至少留 2 GiB。自动先诊断再全量，不要只点 02_SMOKE。无需上板或综合。

主窗口保持打开。另开 05_STATUS 看状态。确认进程已结束后才能用 03_RECOVER 续跑或 04_COLLECT 补收。最终发回 RETURN 下本次 RETURN_R12H_FULL_DONE 开头的完整 ZIP；失败也请把对应 ZIP 与报错发回，保留工作目录。'''.replace('；','。'))
def savings(i,j):
 return 100*(1-int(items[j]['cycles'])/int(items[i]['cycles']))
note=f'''# Table VIII 第 6 项 SHA-1 · R12H 复测计划与验收

2026-12-24 · 已制包，建议同学二完成 R10A 后接手。未代发，未启动正式全量 XSim。交付包 [[01_发给同学/R12H_SHA1.zip]]，SHA-256 为 {digest}。[[给同学的转发说明]]。

{(here/'R12H.md').read_text(encoding='utf8')}

## 最终 ZIP 解压后实跑 Vivado 2022.2 XSim

下表每组只运行一条完整 32 KiB 消息。代码大小为 ELF 的 .text 字节数，不含固定地址空洞。三段分别是初始化、数据处理、收尾，单位为周期。

|版本|.text 字节|三段原始周期|周期/字节|周期偏差|折算 MB/s|速率偏差|
|---|---:|---|---:|---:|---:|---:|
{chr(10).join(rows)}

诊断两项在 ±5% 内的版本为 {label}。两项合并后允许区间约为 46.1760 至 50.4000 周期/字节。H2 比 H1 节约 {savings(1,2):.2f}% 周期，H3 比 H2 再节约 {savings(2,3):.2f}%。H4 与 H5 也完整保留，未按数值筛掉过快实现。H0 比论文快的原因可从预先整理输入和计时范围入手核查，但作者完整实验固件未确认，不能据此确定差值全部来源。

## 验收记录及后续处理

- H0 正式 BIN 与 FW05 逐字节相同。完成 6 版正式镜像各 70 次 RV32IM 功能模拟。H0 仅保留最后一次摘要，H1 至 H5 共 350 次摘要逐次通过。功能模拟的指令数不计为 XSim 周期。
- 在隔离副本中替换为全零、全一及按字递增乘常数的输入，五版共 15 组指令模拟均与标准库一致。
- 已验证 12 个 BIN 和 HEX 的重建、6 份手动全量参数、6 次断点跳过、补收、篡改拒绝、诊断回包拒作正式回包及正式调度。调度演练在正式启动前截停。三份短测 ZIP 是同一次运行的收集副本。Windows 实测，Linux 只核对入口语法。
- 保留 BASE_MODE 的 qtag 位宽警告，HAT 查询在此模式关闭，未改 RTL。首轮构建缺少 park.S 已修复。程序与日志见 02_解压验收、03_制包与复核脚本。回包后用 python -B review.py 下发ZIP 回传ZIP 审核，逐轮核对 20 字节摘要、时间戳、分母及判定，保留未通过的结果。
'''
put(out/'00_R12H复测计划与验收.md',note.replace('[[01_发给同学/R12H_SHA1.zip]]','[R12H_SHA1.zip](01_发给同学/R12H_SHA1.zip)'))
h='## 2026-12-24 · R12H 标准 SHA-1 完整调用待下发'
entry=h+f'''

- 同学二完成 R10A 后优先安排 R12H，暂不重复安排 R5B、R7C。尚未代发，尚未执行正式全量 XSim。[[P1.5_非位图统一架构/v1/P1.5N/17_R12H_SHA1完整调用/00_R12H复测计划与验收|六版方案、诊断数据和回传要求]]。
- 32 KiB × 70 轮。H0 单列历史批计时，H1 至 H5 完整调用。全规模指令级功能 6/6，附加输入 15/15，Windows 解压 XSim 诊断 6/6，诊断周期与 16 MHz 折算速率均在 ±5% 的版本为 {label}。正式统计与 Word 保持原值。

'''
for p in [root/'各表优化策略.md',root/'CY63300_SEHTAG_论文复测进度表.md',z/'04_执行看板.md',z/'04_任务管理/下发登记.md']:
 raw=p.read_bytes()
 if h.encode() not in raw:
  ix=raw.index('## 2026-12-24 · '.encode())
  put(out/'05_备份'/p.name,raw)
  tmp=p.with_suffix('.r12h_tmp')
  put(tmp,raw[:ix]+entry.encode()+raw[ix:])
  assert p.read_bytes()==raw
  tmp.replace(p)
 assert p.read_bytes().replace(entry.encode(),b'')==(out/'05_备份'/p.name).read_bytes()
print(digest,out)
