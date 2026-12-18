from pathlib import Path as P
import zipfile,shutil,csv,hashlib,json,sys,re
n='2026-12-18_TableIV_D6_作者设置与独立事件复测'
a=P(n);b=a/'01_发给同学';c=a/'02_制包验收';s=a/'03_制包脚本';one=c/'XSim读命中十万次单轮'
for p in (b,c,s,one):p.mkdir(exist_ok=True,parents=True)
def get(n):return P(P(n).read_text().strip())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def verify(p):
 with zipfile.ZipFile(p) as f:assert f.testzip()==None
z=b/'TIV_D6.zip';shutil.copy('TIV_D6.zip',z);verify(z)
with zipfile.ZipFile(z) as f,zipfile.ZipFile('TIV_D5_release.zip') as d:
 for p,h in json.loads(f.read('TIV_D6/seal.json')).items():assert hashlib.sha256(f.read('TIV_D6/'+p)).hexdigest()==h
 common=[p for p in d.namelist() if p.endswith('.hex')]
 assert len(common)==63
 for p in common:assert f.read(p.replace('TIV_D5/','TIV_D6/'))==d.read(p)
 for key in ['d6_icarus','d6_xsim','where_single6','where_step6']:
  assert f.read('TIV_D6/seal.json')==(get(key)/'seal.json').read_bytes()
for fn in ['mk6.py','d6docs.py','d6run.py','pack6.py','run6.py','checksD6.py','audit_history6.py','single6.py','interactive6.py','archive6.py','publish6.py']:shutil.copy(fn,s)
for folder,name in [('checksD6','交互及回收'),('d6history','异常历史原始日志')]:shutil.copytree(folder,c/name,dirs_exist_ok=True)
shutil.copy('probe6.txt',c)
shutil.copytree('base6trace',c/'BASE逐拍',dirs_exist_ok=True)
shutil.copy('trace6.py',s);shutil.copy('trace6.txt',c/'BASE逐拍')
for p in ['commands.txt','SEHTAG.build.log','SEHTAGLWhit_C.log','SEHTAGLWhit_C.hex','SEHTAGLWhit_C.dis']:shutil.copy(get('where_single6')/'engine'/p,one)
txt=(one/'SEHTAGLWhit_C.log').read_text(errors='replace')
q={u:int(v) for line in txt.splitlines() if line.startswith(('D6 ','D3 ','TB ','ATTR ')) for u,v in re.findall(r'(\w+)=(\d+)',line)}
assert q['n']==q['hits']==q['pidpass']==q['checked']==100000 and q['ok']==1 and q['faults']==q['stalls']==q['delta']==q['oidmiss']==0 and q['net']==q['gross']-q['empty_tb']
for m in ('icarus','xsim'):
 t=get('d6_'+m);dst=c/m;dst.mkdir(exist_ok=True)
 shutil.copy('d6_'+m+'.txt',dst)
 f=next((t/'RETURN').glob('*AUDIT_ONLY*.zip'));verify(f);shutil.copy(f,dst)
 base=t/'results'/m/'AUDIT'
 for p in list((base/'audit').glob('*.csv'))+[base/'historical_only.csv',base/'selftest/rounds.csv']:shutil.copy(p,dst/('selftest.csv' if p.parent.name=='selftest' else p.name))
 assert len(rows(dst/'selftest.csv'))==6 and len(rows(dst/'rounds.csv'))==72 and len(rows(dst/'table_IV_primary.csv'))==10
 assert len(rows(dst/'live253_diagnostic.csv'))==3
 for f in (base/'audit').glob('*/diagnostic253.log'):shutil.copy(f,dst/(f.parent.name+'_253.log'))
 if m=='xsim':
  for p in dst.glob('*.csv'):assert rows(p)==rows(c/'icarus'/p.name),p
  shutil.copy(base/'audit/SEHTAG/allocation.vcd',dst)
for p in c.rglob('*.zip'):verify(p)
t=rows(c/'xsim/table_IV_primary.csv')
def fmt(u):
 try:return f'{float(u):.4f}'
 except:return u
body='\n'.join('| '+' | '.join(fmt(v[k]) for k in ['Operation / Scenario','BASE','SEHTAG','Extra','Sec. stalls','events'])+' |' for v in t)
report=f"""# Table IV D6｜发包验收记录
[唯一发给同学的 ZIP](01_发给同学/TIV_D6.zip) · [XSim缩规模十行索引](02_制包验收/xsim/table_IV_primary.csv) · [实际事件样例](02_制包验收/xsim/events.csv) · [独立近满](02_制包验收/xsim/live253_diagnostic.csv) · [历史复核](02_制包验收/异常历史原始日志/核对.json)
 
## 验收范围
基于D5冻结包。原63个正式HEX一致；新增BASE和防护live253单次诊断，W8复用。定稿ZIP独立解压，Vivado XSim 2022.2、Icarus各完成6个自检、72组×37次审计及3次253存活诊断，核对全部导出表一致。独立XSim正式长度单轮读命中，预热1000、100000次，净{q['net']}拍，即{q['net']/100000:.5f}周期/次，未命中0、安全停顿0、通过PID核对100000次。正式1440轮尚未执行。无Verilator、FPGA或样片结果，不改变评级。
 
手动入口用Vivado自带Tcl解释器和实际XSim执行STEP，首个正式组前主动暂停。故意替换D5清单测试拒错，保留FAILED；补收和空目录检查通过。独立解析前5微秒VCD，7笔分配边界与日志匹配。未实操图形界面、未验证完整长程续跑。禁止把主动暂停的FAILED包或AUDIT回包标为完整运行。
 
## 缩规模诊断，不能代替论文表
|项目|BASE|防护|差值|安全停顿|目标样本数|
|---|---:|---:|---:|---:|---:|
{body}
 
前四行用独立硬件事件代理。BASE链表头读至写含首尾，防护执行请求至完成含首尾，差值不可归为纯防护代价。安全停顿主候选为HAT接受至选块或释放匹配，不含终点。第1行仅9条新建，第4行仅8条非满释放；对照BASE用对应整轮，非逐笔配对。第2行只有单一合规待复用块。第3行连续为245存活+8隔离；253真实存活另列。作者未指定布局、搜索宽度或计数首拍。第6–9行是C净循环，读写等权。精简和配对差分在three_metrics.csv。程序周期不能充当指令服务时间。超过10%保留原值，近满连续扫描、辅助指令及窗口差异需继续做单变量实验。
 
第5行历史1000/1000，第10行四项各10000/10000，原始日志逐字段核过，提交计数为0，均有ROM未填满的readmemh提示。未确认第5行不入队及第10行detect→handler时间，历史净值不能写成D6实测。遵循原IV任务书只复核历史记录。
 
## BASE 8拍和5拍的差值核查
在独立副本只增加逐拍输出，重放缩规模 BASEpair、near245 和 live253。见 BASE逐拍/trace6.txt 和同目录反汇编。普通连续组4126–4133拍、近满连续组7502–7509拍均为8拍。独立253存活组7266–7270拍为5拍。三条轨迹均完成读head、读块、写head三次数据请求。连续组多1条循环计数addi，非空时bnez跳转后多2个空拍，单次组beqz不跳转。差距与该段指令调度吻合，不能解释为存活对象越多BASE越快。只限这三份镜像，不对正式值作手工扣减。

## 下发
接收者完整解压后双击01_START.cmd，结束发 RETURN 下的 FULL_REVIEW 压缩包；失败包同样交回。包内中文操作、计数定义、限制、自动回传和D5对照齐全。检查近满长任务的预算，默认串行运行可能持续数天。主组RV32IM、O2、256项HAT、8项缓存、8项隔离、4项recent-free。地址范围与版本化PID同时检查，分配预填。保留原age策略，不声称与作者最终所有硬件完全等价。
 
SHA256 {sha(z)}
"""
(a/'00_验收记录与边界.md').write_text(report,encoding='utf8')
(a/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.relative_to(a).as_posix()+'\n' for p in a.rglob('*') if p.is_file() and p.name!='SHA256SUMS.txt'),encoding='utf8')
print(sha(z),q['net'],body)

