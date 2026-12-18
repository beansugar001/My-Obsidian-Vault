from pathlib import Path as P
import zipfile,hashlib,csv,shutil,json
out=P('2026-12-18_TableIV_D8_空闲队列与双回退复测')
pub=out/'01_发给同学'
proof=out/'02_验收'
def loc(k):return P(P(k).read_text().strip())
def copy(p,d):
 d.mkdir(exist_ok=True,parents=True)
 shutil.copy2(p,d)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def save(p,rows):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
z=P('TIV_D8.zip')
copy(z,pub)
with zipfile.ZipFile(z) as f:
 assert not f.testzip()
 for k,h in json.loads(f.read('TIV_D8/seal.json')).items():assert hashlib.sha256(f.read('TIV_D8/'+k)).hexdigest()==h
 for key in ('tested8i','tested8','pass8x','access8'):
  root=loc(key)
  discrepancies=[]
  for name in f.namelist():
   p=P(name).relative_to('TIV_D8')
   if p.as_posix() in ('seal.json','docs/零基础手动Vivado仿真.md','engine/wave.tcl','engine/dispatch.py','engine/burst8.v') or (key=='tested8' and p.parts[0]!='engine'):continue
   if p.parts[0]=='engine' and p.name.endswith('.log'):continue
   if (root/p).read_bytes()!=f.read(name):discrepancies.append(str(p))
  assert not discrepancies,discrepancies
  if key!='tested8':assert (root/'engine/dispatch.py').read_bytes()==f.read('TIV_D8/engine/dispatch.py')
for p in ('manifest.csv','docs/零基础手动Vivado仿真.md','docs/方法与口径.md','00_README.md'):copy(P('TIV_D8')/p,out)
for s in ('pass8x','clean8','access8','smoke8','ready8','verify8'):
 copy(s+'.py',proof/'scripts')
for s in ('pass8x','clean8','access8','pilot8','ready8','verify8'):
 copy(s+'.txt',proof)
for k in ('tested8i','pass8x','access8'):
 base=loc(k)
 ret=max((base/'RETURN').glob('*AUDIT_ONLY*.zip'),key=lambda p:p.stat().st_mtime_ns)
 with zipfile.ZipFile(ret) as f:assert not f.testzip()
 copy(ret,proof/k)
for f in (loc('final8x')/'results/xsim/AUDIT/selftest/SEHTAG').glob('*warmPair_C_01.log'):copy(f,proof/'旧波形脚本中断')
copy(loc('final8x')/'engine/wave.tcl',proof/'旧波形脚本中断')
for k in ['pass8x','access8']:
 for f in (loc(k)/'results').rglob('*.log'):
  if f.name.startswith(('long_','large_','verify_','burst8')):copy(f,proof/k/f.parent.name)
for f in (loc('tested8')/'engine').glob('*.log'):
 if f.name.startswith(('F1','F8','W4','W8','BASE','SEHTAG')):copy(f,proof/'初版XSim')
i=loc('tested8i')/'results/icarus/AUDIT/audit'
for p in i.glob('*.csv'):copy(p,proof/'Icarus')
x=read(loc('tested8')/'xcheck.csv')
rr=read(i/'rounds.csv')
assert len(rr)==171 and len(read(i/'Table_IV_D8.csv'))==56
for t in x:
 v,=[v for v in rr if all(v[k]==t[k] for k in ('mode','scenario','kind'))]
 for k in ['net','done5','pool5','stalls','hit8','miss8','push8','ba9','bf8','ftotal5','ordered']:assert v[k]==t[k],(v['mode'],v['scenario'],k)
save(proof/'初版XSim交叉验证.csv',x)
print('cross',len(x))
import re
def logdata(f):
 q={}
 for l in f.read_text(errors='replace').splitlines():
  if l.split(' ')[0] in ['WIN','D3','TB','FIFO8','D6','ATTR']:q.update({k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',l)})
 assert q['ok']==1 and q['faults']==0 and q['stalls']==q['frozen'] and q['gross']-q['empty']==q['net']
 return q
large=[];results=[]
for k,pat in [('access8','long_*.log'),('pass8x','large_*.log')]:
 for p in (proof/k).rglob(pat):
  q=logdata(p);assert q['n']==100000
  large.append(dict(mode=p.parent.name,scenario=p.stem.split('_')[1].replace('SEHTAG','').replace('BASE',''),source=p.relative_to(out).as_posix(),**q))
assert len(large)==15,len(large)
save(proof/'单轮十万次原始计数.csv',large)
for s in ('LWhit','SWhit','LWpaper','SWpaper','warmPair'):
 g={t['mode']:t for t in large if t['scenario']==s}
 for m in ('F1','F8'):
  b=g['BASE'];t=g[m]
  results.append(dict(mode=m,scene=s,scope='cyc/pair C' if s=='warmPair' else 'cyc/op solo',BASE=b['net']/100000,SEHTAG=t['net']/100000,Extra=(t['net']-b['net'])/100000,CSR=t['stalls']/100000,alloc=t['done5']/100000 if s=='warmPair' else 'NA',wait_pool=t['pool5']/100000 if s=='warmPair' else 'NA'))
save(proof/'十万次同口径配对.csv',results)
print(results)
print(sha(z))
for s in ['resume8.py','ir8.txt','rpass8x.txt','raccess8.txt','check8.py','check8.txt','archive8.py']:
 copy(s,proof/'scripts')
for p in P('check8').iterdir():copy(p,proof/'负例与编译')
for p in (loc('pass8x')/'results').rglob('*interrupted*'):copy(p,proof/'会话中断')
flows=read(i/'FIFO8.csv')
def md(g,fields):
 def show(x):
  try:return f'{float(x):.5f}'.rstrip('0').rstrip('.')
  except ValueError:return x
 return '\n'.join('|'+'|'.join(show(t[k]) for k in fields.split())+'|' for t in g)
table=md([t for t in flows if t['scenario'] in ('warmPair','near245','scatter')],'mode scenario hits fallback service selection alloc_freeze release')
big=md(results,'mode scene BASE SEHTAG Extra CSR')
t=[t for t in read(i/'table_IV.csv') if t['layout']=='near245' and int(t['line'])<5]
small=md(t,'mode scenario N BASE SEHTAG Extra Sec_stalls freeze')
(out/'验收与交接.md').write_text(f"""# Table IV D8｜解压复测与交接

**仅发 [TIV_D8.zip](01_发给同学/TIV_D8.zip)**。SHA-256 为 {sha(z)}。解压短英文路径，双击 01_START.cmd，或按 [[零基础手动Vivado仿真]] 第一节。在 RETURN 交回 FULL_REVIEW 或 FAILED。D6、D7 在 control 封存。方法见 [[方法与口径]]。全程离线 RTL，未上板，不涉及频率结论。

## 验收边界

- 正式配置 171 组，各 20 轮共 3420 次，尚未执行完整矩阵。正式程序 69 种重编译核验；破坏副本源码的负例正确终止。验收为 19 次自检、37 次矩阵与部分十万次单轮。两种模拟器各验 F1、F8 的 burst8。32 次成功弹出，4 次满队列时跳过入队，验证回退可取、隔离保持、代际和绕回。
- 解压 Icarus 171 组及 6 个 live253，初版 XSim {len(x)} 项 N=37 与 Icarus 对照净周期、事件、队列计数一致。最终包独立解压 XSim 自检、F1/F8 近满及回退、十万次验证。Icarus 验收副本和最终包仅手册、波形脚本和对应 seal 不同，RTL、编译输入与派发程序一致。初版 XSim 用于交叉检查，不计独立轮数。
- 旧 XSim 30 微秒片段超过自检终点，第二次 run all 停住，已停止该临时验收，改成 8 微秒后重新解压通过。会话中断时 Icarus 按日志签名与工具哈希续跑，XSim 只复用已完成且重新解析合格的日志。中断片段另存。未完成 GUI 全矩阵。原始证据见 02_验收 中 tested8i、pass8x、access8 的审核 ZIP，十万次计数与命令见对应目录。旧 D3/D6 标记是日志兼容字段。

## 分配与释放分拆，单位为周期

Icarus N=37，warmPair 为队满稳态重用，near245 为连续，scatter 为固定分散。每笔都在释放后再次分配，F1/F8 两者稳态队列有货，不能由此推断实际程序命中率。命中只改分配，不加速释放。分配从请求到完成含端点，选块等待从接受到选定左闭右开。冻结另计。

|模式|场景|命中|回退|分配|选块等待|分配冻结|释放|
|---|---|---:|---:|---:|---:|---:|---:|
{table}

队空 253 活跃无隔离单笔，F1 为 261 拍、F8 为 39 拍。即使命中服务 8 拍，依然不能直接复现论文 18.5 拍。论文的空闲布局、回退比例和最终实现未确定；不按目标比例混合。受控实验仅支持额外 FIFO 优化的因果判断。后续建议跟踪真实程序的释放批量、队空概率、空闲索引分布和释放查找成本。

## BASE 诊断，Icarus 服务窗口

|模式|场景|样本|BASE|SEHTAG|差|事件等候|指令冻结|
|---|---|---:|---:|---:|---:|---:|---:|
{small}

BASE 取链表读头至写头，SEHTAG 取指令请求至完成，两者的差仅诊断。第 1、4 行各 9、8 个启动样本，不能宣称十万次独立结果。第 5、10 行仅核历史，见历史 CSV，未生成新结果。第 6、7 行没有对应 BASE；第 8、9 行看下表，读写分别保留。串行与八路配置在队列命中时都执行同一条选择路径。

## XSim 单轮 100000 次，预热 1000

|模式|场景|BASE|SEHTAG|Extra|CSR 冻结|
|---|---|---:|---:|---:|---:|
{big}

warmPair 为原 C 整对周期，其他为寄存器展开对照 cyc/op。差值等于双方扣空循环净周期之差除以 100000。不同范围不互相替换。详见 [配对](02_验收/十万次同口径配对.csv) 和 [原始计数](02_验收/单轮十万次原始计数.csv)。正式回传另核覆盖、失败、均值与样本标准差，未更新评级。
""",encoding='utf8')
(out/'SHA256.txt').write_text('\n'.join(sha(f)+'  '+f.relative_to(out).as_posix() for f in sorted(out.rglob('*')) if f.is_file() and f.name!='SHA256.txt'),encoding='utf8')

