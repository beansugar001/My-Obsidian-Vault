from pathlib import Path as P
import shutil,hashlib,zipfile,csv,json,re
def get(k):return P(P(k).read_text().strip())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
n='2026-12-18_TableIV_D4_三口径与安全停顿复核'
root=P(n)
send=root/'01_发给同学';ev=root/'02_制包验收';s=ev/'十万次单轮'
for p in [send,s]:p.mkdir(parents=True,exist_ok=True)
z=shutil.copy('TIV_D4.zip',send)
with zipfile.ZipFile(z) as f:assert f.testzip() is None
a=get('where_single4')
seal=json.loads((a/'seal.json').read_text())
for path,h in seal.items():
 assert sha(a/path)==h
 if path.startswith('engine/') or path.startswith('ROM_100k/'):
  for m in ['icarus','xsim']:assert sha(get('d4path_'+m)/path)==h
for f in ['one4.py','interactive4.py','gen4.py','d4variant.py','driver4.py','packd4.py','docs4.py','archiveD4.py']:shutil.copy(f,ev)
for m in ['icarus','xsim']:
 b=get('d4path_'+m)
 shutil.copy('test4_'+m+'.txt',ev)
 q=next((b/'RETURN').glob('*AUDIT_ONLY*.zip'))
 with zipfile.ZipFile(q) as f:assert f.testzip() is None
 shutil.copy(q,ev)
 d=b/'results'/m/'AUDIT'/'audit'
 for p in d.glob('*.csv'):shutil.copy(p,ev/(m+'_'+p.name))
 data=list(csv.DictReader((d/'rounds.csv').open(encoding='utf-8-sig')))
 assert len(data)==39
 if m=='icarus':ref=data
 else:assert ref==data
man=get('where_step4')
assert 'operator paused' in (man/'interactive.log').read_text() and sha(man/'seal.json')==sha(a/'seal.json')
shutil.copy(man/'interactive.log',ev/'STEP_主动暂停.log')
shutil.copy(next((man/'RETURN').glob('*FAILED*.zip')),ev)
shutil.copy(get('where_step4_old')/'interactive.log',ev/'初版提示文字旧_已更正.log')
vals=[]
for k in ['C','ctrl','solo']:
 p=a/'engine'/('SEHTAGLWhit_'+k+'.log')
 shutil.copy(p,s)
 t=p.read_text(errors='replace')
 q={u:int(v) for line in t.splitlines() if line.startswith(('ATTR ','D3 ','TB ','CHECK ')) for u,v in re.findall(r'(\w+)=(\d+)',line)}
 assert q['n']==100000 and q['ok']==1 and q['faults']==q['stalls']==q['frozen']==q['delta']==0 and q['net']==q['gross']-q['empty_tb'] and q['hits']==q['checked']==(0 if k=='ctrl' else 100000) and q['sink']==(1000 if k=='solo' else 101000)
 vals.append(q['net'])
for f in ['commands.txt','SEHTAG.build.log']:shutil.copy(a/'engine'/f,s)
v,w,l=vals
report=f"""# Table IV D4 制包与计量复核

[下发包](01_发给同学/TIV_D4.zip) · [XSim 原始轮次](02_制包验收/xsim_rounds.csv) · [三种口径](02_制包验收/xsim_three_metrics.csv)

## 为什么命中为零
作者公开 microbench/instruction_latency.c 与 common/perf_counter.h 先做场景准备和空循环，再用两次 perf_snapshot 的 0x7C3 差分除以目标次数。空循环校正作用于周期。计数器读取须启用。公开材料未确认作者硅上或 FPGA 的逐拍更新逻辑。D4 在 D3 上补充独立分类观察，未改动核心等待逻辑。采样区间为第一次读到第二次读之前。初始化及预热等待不进入正式分子，总线保持也不自动计入安全停顿。

XSim 与 Icarus 的缩规模 39 条原始记录逐字段一致。19次 LDMeta 无预热自检出现1次未命中和3拍等待。37次 C 循环，LW、SW、LDMeta 各自命中组均为0，各自未命中组均为111拍。串行配对共769拍，其中分配403、释放366。八路配对629拍，其中分配263、释放366。以上均是等待总拍数，不是操作延迟，短序列不能代表分配器稳态。没有证据支持把命中补成0.1。需原作者提供事件使能、命中组原始追踪及汇总脚本，才能区分偶发等待和统计范围。

## XSim 正式长度单轮，受检读命中
预热1000次，正式100000次。按净周期除以次数。

|C 循环|去目标对照|配对差分|精简循环|
|---:|---:|---:|---:|
|{v/1e5:.5f}|{w/1e5:.5f}|{(v-w)/1e5:.5f}|{l/1e5:.5f}|

原始净拍数 {v}、{w}、{l}，见 02_制包验收/十万次单轮。完整 C 保留 volatile 结果读改写。去目标对照保留累加，精简路径去除结果累加。独立路径用于检验辅助指令的影响，不能由此推出作者如何得到读写合并的2.1。配置固定，无按误差择优。SW 是补充测试。配对不拆成表前四行，第5、10行未测。

## 交付与边界
正式默认 39组×20轮，单镜像十万次，完整780轮待同学执行。双引擎审计在文档定稿前解压，已逐文件确认 engine 与 ROM_100k 同最终包一致。定稿包重新解压，XSim 单轮及 Tcl STEP 自检至正式首组提示，主动暂停测试回收，FAILED 包属预期，不计为全量。旧提示文字留档。不涉及上板或R8。完整说明、代码、D2/D3 对照均在下发包。SHA256 {sha(send/'TIV_D4.zip')}。
"""
(root/'00_制包记录与验收结论.md').write_text(report,encoding='utf8')
(root/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.relative_to(root).as_posix()+'\n' for p in root.rglob('*') if p.is_file() and p.name!='SHA256SUMS.txt'),encoding='utf8')
print(vals)

