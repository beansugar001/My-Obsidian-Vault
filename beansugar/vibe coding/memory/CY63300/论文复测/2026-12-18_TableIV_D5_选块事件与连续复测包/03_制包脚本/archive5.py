from pathlib import Path as P
import zipfile,shutil,hashlib,csv,json,re
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def temp(n):return P(P(n).read_text().strip())
def verify(p):
 with zipfile.ZipFile(p) as z:assert not z.testzip()
def table(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
name='2026-12-18_TableIV_D5_选块事件与连续复测包'
a=P(name);b=a/'01_发给同学';c=a/'02_制包验收';e=a/'03_制包脚本';f=c/'原始失败与改动';s=c/'XSim十万次单轮'
for p in [b,c,e,f,s]:p.mkdir(exist_ok=True,parents=True)
z=b/'TIV_D5.zip';shutil.copy('TIV_D5_release.zip',z);verify(z)
with zipfile.ZipFile(z) as w:
 seal=json.loads(w.read('TIV_D5/seal.json'))
 for p,h in seal.items():assert hashlib.sha256(w.read('TIV_D5/'+p)).hexdigest()==h
assert len(table(temp('where_step5')/'manifest.csv'))==72
for v in ['where_single5','where_step5','final5_icarus']:
 assert sha(temp(v)/'seal.json')==sha(P('TIV_D5/seal.json'))
for fn in ['checksD5.py','interactive5.py','single5.py','run5.py','finalrun5.py','obs5.v','mon5.v','make5.py','drv5.py','docs5.py','finish5.py','replay5.py','archive5.py']:shutil.copy(fn,e)
shutil.copytree('checksD5',c/'入口与波形',dirs_exist_ok=True)
for mode in ['icarus','xsim']:
 d=temp('d5_'+mode)
 shutil.copy('d5_'+mode+'.txt',f)
 q=next((d/'RETURN').glob('*FAILED_AUDIT*.zip'));verify(q);shutil.copy(q,f)
 errors=table(d/'results'/mode/'AUDIT/audit/errors.csv')
 assert len(errors)==1 and 'BASEnear245_C' in errors[0]['label'],errors[0]['label']
shutil.copytree('replay_xsim',c/'XSim重解析',dirs_exist_ok=True)
shutil.copy('final5_icarus.txt',c)
d=temp('final5_icarus')
q=next((d/'RETURN').glob('*AUDIT_ONLY*.zip'));verify(q);shutil.copy(q,c)
t=c/'Icarus定稿';t.mkdir(exist_ok=True)
for p in (d/'results/icarus/AUDIT/audit').glob('*.csv'):
 shutil.copy(p,t)
 if p.name not in ('events.csv',):
  assert table(p)==table(c/'XSim重解析'/p.name),p
assert len(table(t/'rounds.csv'))==72 and len(table(t/'table_IV.csv'))==30
assert len(table(t/'events.csv'))==len(table(c/'XSim重解析/events.csv'))
for p in ['SEHTAGLWhit_C.log','SEHTAG.build.log','commands.txt','SEHTAGLWhit_C.dis','SEHTAGLWhit_C.hex']:shutil.copy(temp('where_single5')/'engine'/p,s)
txt=(s/'SEHTAGLWhit_C.log').read_text()
assert 'n=100000' in txt and 'checked=100000' in txt and 'hits=100000' in txt and 'ok=1 faults=0' in txt and 'stalls=0' in txt and 'net=600076' in txt
for p in c.rglob('*.zip'):verify(p)
(a/'00_制包验收与实验边界.md').write_text(f"""# Table IV D5｜发包验收

[发给同学的唯一 ZIP](01_发给同学/TIV_D5.zip) · [逐轮核对](02_制包验收/Icarus定稿/rounds.csv) · [各窗口](02_制包验收/Icarus定稿/stall_windows.csv) · [分配与释放](02_制包验收/Icarus定稿/lifecycle.csv)

## 状态
定稿包共63个正式固件，D4原有36个HEX逐字节核对，W8复用防护固件。72组×20轮=1440轮是待执行任务，并非已测完。双击01_START.cmd，自动启动正式全量；手动按docs教程。回传RETURN中的FULL_REVIEW包，失败也交原包。近满串行每对约需数百拍，十万对为数千万拍，建议预留多天，单轮耗时不能按读命中直接等比例套用。未实际验证1440轮耗时或完整续跑。
 
## 验收证据
- 两套仿真器各执行72组×37次及5组独立自检。初版BASE近满预留245块后，校验仍用第0块，奇数次异或应为0x20000000+245×64=536886592，旧解析器报错。保留两份FAILED原包。仅修正期望值，不修改实测记录。定稿另增加事件摘录、波形导出、清单和说明。
- 定稿包独立解压后重新跑 Icarus 全部72组小规模矩阵。XSim 使用原始72组日志按定稿解析器重算；核对 RTL、TB、程序生成器、固件一致。逐轮数据与汇总均一致。不是定稿重复跑完两轮XSim矩阵。原回包以 FAILED 标识保留，重解析只记 AUDIT。
- 定稿 XSim 手动 Tcl STEP 使用随 Vivado 安装的 tclsh 执行，完成5组自检，到正式第一组提示主动暂停，回传 FAILED 属预期。空目录补收、错误D4清单拒收、暂停补收、ZIP解压校验通过。首5微秒为预热波形，独立读VCD校验7次请求、接受、选块和完成事件。未实际操作GUI。另在定稿解压副本跑XSim读命中单轮十万次，预热1000，净600076拍，安全停顿0。独立结果不并入正式20轮。
 
## 数据解释（缩规模，仅诊断）
- 从 HAT 接受到选块，采用半开区间。第一个请求321拍，324拍接受，325拍锁定表项，326拍选块，328拍完成。接受至选块2拍，从CPU请求起则5拍。这个边界有物理意义，但作者没有确认起点和首尾包含方式。
- 无预热配对37次中只有9次首次使用，其余28次为出队重用。首次使用9个样本平均等待6拍、服务12拍。不能将9条当作十万次，更不能按与论文距离选择窗口。串行依次选槽0至8，等待2至10拍，均值6。与论文3尚有差距。
- 预热12对后37次重用，串行与八路平均选块等待5.973、2.108拍。245存活加8隔离的重建近满组分别为250.973、32.676拍。八路只改分配，释放扫描仍在。32块参考函数只作旁路检查，不是运行作者全套RTL。第1行仅诊断，第2–4行为单独事件窗口，未取得可比的逐指令BASE；第5、10行暂无合格独立记录。详见包内方法。未调整评级。
 
SHA-256  {sha(z)}
""",encoding='utf8')
(a/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.relative_to(a).as_posix()+'\n' for p in a.rglob('*') if p.is_file() and p.name!='SHA256SUMS.txt'),encoding='utf8')
print(name,sha(z))

