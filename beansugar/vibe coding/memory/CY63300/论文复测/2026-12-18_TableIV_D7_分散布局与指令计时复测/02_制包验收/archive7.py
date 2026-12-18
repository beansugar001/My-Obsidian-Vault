from pathlib import Path as P
import hashlib,zipfile,csv,shutil,json,re
out=P('2026-12-18_TableIV_D7_分散布局与指令计时复测')
pkg=out/'01_发给同学'
audit=out/'02_制包验收'
fail=out/'03_失败与负例'
for d in (pkg,audit,fail):d.mkdir(parents=True,exist_ok=True)
def copy(f,d):
 d.mkdir(parents=True,exist_ok=True)
 shutil.copy2(f,d)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
z=P('TIV_D7_release.zip')
copy(z,pkg)
with zipfile.ZipFile(z) as f:
 assert not f.testzip()
 assert not any('/results/' in x or '/RETURN/' in x for x in f.namelist())
 for p,h in json.loads(f.read('TIV_D7/seal.json')).items():assert hashlib.sha256(f.read('TIV_D7/'+p)).hexdigest()==h
for p in ['pilot7.txt','pilot7b.txt','xp7.txt','smoke7.txt','xp7.py','mk7.py','release7.py','report7.txt']:copy(p,fail)
for p in [*P('TIV_D7/RETURN').glob('*FAILED*.zip'),*P('.').glob('RETURN_IV_D7_xsim_FAILED*.zip')]:copy(p,fail)
for p in ['clean7.py','smoke7.py','long7.py','rom7.py','rom7check.csv','rom7.txt','smoke7b.txt','long7.txt','clean7.txt']:copy(p,audit)
for p in ['manifest.csv','docs/方法与口径.md','docs/零基础手动Vivado仿真.md']:copy(P('TIV_D7')/p,out)
def loc(name):return P(P(name).read_text().strip())
for k,folder in [('tested7','XSim_37'),('long7where','XSim_100000')]:
 root=loc(k)/'engine'
 for p in root.iterdir():
  if p.is_file() and p.suffix in ('.log','.elf','.hex','.dis','.bin','.f','.symbols','.c','.txt'):copy(p,audit/folder)
s=P('smoke7b.txt').read_text()
assert s.count(' PASS ')==14 and 'DONE' in s
print('smoke OK',flush=True)
i=loc('tested7i')/'results/icarus/AUDIT/audit'
assert len(rows(i/'rounds.csv'))==93
for p in i.glob('*.csv'):copy(p,audit/'Icarus_37')
ret=next((loc('tested7i')/'RETURN').glob('*AUDIT_ONLY*.zip'))
with zipfile.ZipFile(ret) as f:assert not f.testzip()
copy(ret,audit)
for l in s.splitlines():
 if ' PASS ' not in l:continue
 m,k,_,net,done,pool=l.split()
 row,=[v for v in rows(i/'rounds.csv') if v['mode']==m and k+'_01.log'==P(v['log']).name]
 assert (row['net'],row['done5'],row['pool5'])==(net,done,pool)
print('14 pairs matched')
for p in (audit/'XSim_100000').glob('SEHTAG*_solo.log'):
 print(p.name,[l for l in p.read_text(errors='replace').splitlines() if l.startswith('D3 ')])
print(sha(z))
copy('extra7.py',audit);copy('extra7.txt',audit)
vals={}
for file in ['long7.txt','extra7.txt']:
 for line in P(file).read_text().splitlines():
  k,lat,st,miss,hit=line.split()
  assert int(miss)+int(hit)==100000
  vals[k[6:-5]]=(lat,st,hit,miss)
assert len(vals)==6
copy('archive7.py',audit)
table='\n'.join('|'+k+'|'+'|'.join(vals[k])+'|' for k in ('LDMetahit','LDpaper','LWhit','SWhit','LWpaper','SWpaper'))
hat='\n'.join('|'+v['mode']+'|'+v['layout']+'|'+'|'.join('%.4f'%float(v[f]) for f in ('search','accept_to_pool','alloc_service','release_service'))+'|' for v in rows(i/'near.csv'))
(out/'验收与交接.md').write_text(f"""# Table IV D7 制包验收 · 2026-12-18

只发 [TIV_D7_release.zip](01_发给同学/TIV_D7_release.zip)，SHA-256 为 {sha(z)}。解压短英文路径，读 00_README，双击 01_START.cmd；手动参见 [[零基础手动Vivado仿真]]。成功交 RETURN 内 FULL_REVIEW，失败照交 FAILED。严禁以验收包替代。D6 原包已内嵌，不修改 R8、不上板。实验分母与十行处置见 [[方法与口径]]。

## 验收范围
- 最终包 CRC、封存哈希、93 个配置对应的 69 个不同正式程序重编译 HEX 全部一致，另有每模式 live253 单笔诊断。Windows XSim 2022.2 与 Icarus 分开运行。正式 93×20 轮尚未完成。
- 干净解压 Icarus 六组自检、93 组 N=37 和四个 live253 诊断通过。核对 AUDIT_ONLY 回传 CRC。另一次解压 XSim 14 组与 Icarus 核对净周期和分配两个累计事件。原始日志与命令见 02_制包验收。手动 GUI 未走完 1860 轮。空目录补收及封存篡改拒绝均已试验。
- 早期 Icarus PATH 冲突，改为优先 Icarus bin。分散组 BASE 的 ELF 将 head 放在 20008000，原来固定观察 20008004 触发两次失败，改用符号表与 HEAD 参数。第一次外部冒烟驱动工作目录有误，修复驱动后重验。03_失败与负例 的 FAILED_FORMAL 是主动篡改副本测试。初版日志不得混入正式统计。

## XSim · 寄存器展开对照 · 1000 次预热，100000 次有效操作，各一轮
|场景|扣同组空循环后 cyc/op|CSR 冻结/op|命中|未命中|
|---|---:|---:|---:|---:|
{table}

独立检查 02_制包验收/XSim_100000 中同名 SEHTAG 场景的 solo 日志。LDpaper 未命中 (544543−44448)/100000=5.00095，冻结 300000。展开方式将取余、逐项取指针和结果更新移出内循环，仍含固定准备开销。37 次时 C 为 1929/37，匹配控制为 1744/37，相减得 5。C 主结果继续保留。对照非作者最终 ELF，尚不评级。

## HAT 近满 · N=37 验收，各一轮，单位为拍
|模式|布局|扫描|接收到选块|分配服务|释放服务|
|---|---|---:|---:|---:|---:|
{hat}

原始分子查 Icarus_37/rounds.csv 中 slot5、pool5、done5、ftotal5。D7 分散组只使用预先固定的一组释放序列。串行到八路只改变分配扫描，释放成本仍高。分配服务、选块等待、成对 C 净值和 CSR freeze 各自独立，不能把 20.16 当作作者 18.5 的同口径复现。后续同学回传后审计每轮分母、样本数量与错误，保留全部宽度和两种布局，不按接近程度选结果。
""",encoding='utf8')
(out/'SHA256.txt').write_text('\n'.join(sha(p)+'  '+p.relative_to(out).as_posix() for p in sorted(out.rglob('*')) if p.is_file() and p.name!='SHA256.txt'),encoding='utf8')
