from pathlib import Path
import docx,re,csv,json,sys,math,zipfile,hashlib,datetime,statistics as st
from docx.shared import Pt,Cm,RGBColor
from docx.oxml import OxmlElement as X
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.enum.table import WD_TABLE_ALIGNMENT as TA
from copy import deepcopy as cp
V=Path('D:/obsidianvaults/笔记/beansugar/vibe coding/memory/CY63300/论文复测')
A=V/'P1.5_非位图统一架构/v1/P1.5L'
W=Path('D:/CY_SIM/P15M')
K=W.parent/'P15k'
L=W.parent/'P15L'
O=Path(__file__).resolve().parent
src=next((A/'05_报告').glob('*.docx'))
def rows(p):return list(csv.DictReader(p.read_text(encoding='utf-8-sig').splitlines()))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def logs(p):
 s=p.read_text(encoding='utf-8',errors='replace')
 assert len(re.findall(r'^SIM_PASS ',s,re.M))==1 and not re.search(r'^(SIM_FAIL|SIM_TIMEOUT|ERROR:|FATAL:)',s,re.M),p
 return [dict(re.findall(r'(\w+)=([\w]+)',l)) for l in s.splitlines() if l.startswith('REGION_END ')]
mm=[]
for srcm in ['03_m2_traj/m2_trajectories.csv','04_m3_cand/m3_candidates.csv']:
 for r in rows(W/srcm):
  p=Path(r['log']);d=logs(p)[0];n=int(d['mbox2']);t=int(d['mbox0']);e=int(d['mbox1'])
  assert t==int(r['tot_cyc']) and e==int(r.get('emp_iso',r.get('emp_cyc'))) and n==int(r.get('ops_n',r.get('n')))
  assert abs((t-e)/n-float(r.get('net_iso_cyc_op',r.get('net_cyc_op'))))<.000051
  if 'traj' in r:
   assert int(r['traj_hash'],16)==int(d['mbox4']) and int(d['mbox5'])==0
   if r['alloc']=='SEHTAG':
    assert int(d['d_csr_7c3'])==int(d['d_alloc_sec'])+int(d['d_free_sec'])
    assert abs(int(d['d_alloc_first_ex'])/n-float(r['first_hit_ex']))<.000051
  mm.append([r.get('traj',r.get('row')),r.get('alloc',r.get('variant')),t,e,n,(t-e)/n,d.get('d_alloc_sec'),d.get('d_alloc_first_ex'),str(p),sha(p)])
assert len(mm)==28
with (O/'M同批复算.csv').open('w',encoding='utf-8-sig',newline='') as f:
 wr=csv.writer(f);wr.writerow(['场景','版本','总周期','对照','操作数','净周期','分配阻塞总拍','分配首次选中总拍','路径','SHA256']);wr.writerows(mm)
for r in rows(V/'VIII_离线审计证据/逐项核验.csv'):
 assert abs(int(r['实物总周期'])/int(r['单位数'])-float(r['实测周期']))<.00001
assert len(rows(V/'VIII_离线审计证据/逐项核验.csv'))==18
sm=rows(A/'08_独立验收/P15L_recalc.csv')
def ref(group):return [(float(r['paper']),float(r['value'])) for r in sm if r['group']==group]
def pc(b,a):return (a/b-1)*100
from decimal import Decimal,ROUND_HALF_UP
def val(x,n=2):return str(Decimal(str(x)).quantize(Decimal(1).scaleb(-n),rounding=ROUND_HALF_UP))
def mypct(x):
 if abs(x)<.005:return '0.00%'
 return f'{x:+.2f}%'.replace('-','−')
def dif(b,a,n=2):
 return f'{b:g} → {val(a,n)}（{mypct(pc(b,a))}）'
doc=docx.Document(src)
doc._element.set('{http://schemas.openxmlformats.org/markup-compatibility/2006}Ignorable','ns2')
orig=list(doc.paragraphs);tables=list(doc.tables);body=doc._element.body
heads=[0,7,15,23,31,36,43,50,57,63,70,77,83]
sec=doc.sections[0];sec.top_margin=Cm(1.28);sec.bottom_margin=Cm(1.46);sec.footer_distance=Cm(.61);sec.header_distance=Cm(.43)
black='181818';dark='1E4657';gray='465763';red='C00000'
def font(r,size=11,b=False,clr=black,east=None):
 r.font.name='Times New Roman'; r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),east or ('微软雅黑' if b else '宋体'))
 r.font.size=Pt(size);r.bold=b;r.font.color.rgb=RGBColor.from_string(clr)
 return r
def par(text='',size=11.5,bold=False,clr=black,before=3,after=1,breakp=False,align=Align.LEFT,label='',ls=1.13):
 p=doc.add_paragraph();p.alignment=align
 f=p.paragraph_format;f.space_before=Pt(before);f.space_after=Pt(after);f.line_spacing=ls;f.page_break_before=breakp;f.widow_control=False
 if label:font(p.add_run(label+'　'),size-.5,True,dark)
 font(p.add_run(text),size,bold,clr)
 return p
def h(title,new=False):par(title,18,True,dark,0 if new else 9,5,new)
def note(label,txt,size=11.5):par(txt,size+0.5,label=label,before=6,after=1)
def evidence(t):par(t,9.4,False,gray,6,1,label='依据',ls=1.04)
def foot():
 p=sec.footer.paragraphs[0];p.clear();p.alignment=Align.RIGHT
 font(p.add_run('CY63300  /  SEHTAG     论文实验复测      2026-12-22                         '),9,False,gray)
 for name,s in [('PAGE','第 '),('NUMPAGES',' 页    /    共 ')]:
  font(p.add_run(s),9,False,gray);field=X('w:fldSimple');field.set(qn('w:instr'),name);p._p.append(field)
 font(p.add_run(' 页'),9,False,gray)
foot()
def tx(c,text,color=black,size=None,b=None):
 p=c.paragraphs[0];rr=p.runs[0] if p.runs else p.add_run()
 for r in p.runs[1:]:r._r.getparent().remove(r._r)
 rr.text=text;rr.font.color.rgb=RGBColor.from_string(color)
 if size:rr.font.size=Pt(size)
 if b is not None:rr.bold=b
def pair(c,b,a,n=2,origval=None):
 p=c.paragraphs[0]
 tx(c,(origval or f'{b:g}')+' → ')
 r=cp(p.runs[0]._r);p._p.append(r)
 z=p.runs[-1];z.text=f'{val(a,n)}（{mypct(pc(b,a))}）'
 z.font.color.rgb=RGBColor.from_string(red if abs(pc(b,a))>5+1e-10 else black)
def cell(i,j,k):return tables[i].rows[j].cells[k]
def prettyt(t,size=10,pad=3,hdr=1):
 for j,row in enumerate(t.rows):
  pr=row._tr.get_or_add_trPr();pr.append(X('w:cantSplit'))
  if j<hdr:pr.append(X('w:tblHeader'))
  for c in row.cells:
   for p in c.paragraphs:
    fmt=p.paragraph_format;fmt.space_before=fmt.space_after=Pt(pad);fmt.line_spacing=1.04;fmt.keep_with_next=False;fmt.widow_control=False
    for r in p.runs:r.font.size=Pt(size)
def newtable(labels,data,widths,size=10.5,pad=3.6,center=None):
 t=doc.add_table(rows=len(data)+1,cols=len(labels));t.autofit=False;t.alignment=TA.CENTER
 for i,v in enumerate(widths):t.columns[i].width=Cm(v)
 borders=X('w:tblBorders')
 for k in ['top','bottom','insideH']:
  e=X('w:'+k);e.set(qn('w:val'),'single');e.set(qn('w:color'),dark if k!='insideH' else 'C2CED0');e.set(qn('w:sz'),'8' if k!='insideH' else '4');borders.append(e)
 t._tbl.tblPr.append(borders)
 for j,vals in enumerate([labels]+data):
  for i,(c,text) in enumerate(zip(t.rows[j].cells,vals)):
   c.width=Cm(widths[i]);p=c.paragraphs[0];p.alignment=Align.CENTER if i in (center or []) else Align.LEFT
   if j==0 or j%2==0:
    sh=X('w:shd');sh.set(qn('w:fill'),'DBE9ED' if j==0 else 'F4F7F8');c._tc.get_or_add_tcPr().append(sh)
   font(p.add_run(text),size,j==0 or i==0,dark if j==0 or i==0 else black)
 prettyt(t,size,pad)
 return t
def start(i):
 for j in ([heads[i],heads[i]+1] if i<11 else [heads[i]]):
  p=orig[j];body.insert(len(body)-1,p._p)
  p.paragraph_format.page_break_before=j==heads[i];p.paragraph_format.space_after=Pt(3 if j==heads[i] else 7);p.paragraph_format.space_before=Pt(0)
  for r in p.runs:r.font.size=Pt(15 if j==heads[i] else 13);r.font.color.rgb=RGBColor.from_string(dark if j==heads[i] else black)
 if i>=11:par('核心区运行开销，单位为 %。原图各柱按图像估读，差值以百分点计。' if i==11 else '静态指令数按最终 ELF 计数，膨胀率单位为 %。差值以百分点计。',10.5,False,gray,1,6)
 t=tables[i];body.insert(len(body)-1,t._tbl)
 prettyt(t,[10.6,12,10.5,10.5,10.5,10,10,12.5,11.5,12.5,10.5,10.5,10.5][i],[3.1,7,3.5,4,2.3,4,6,7,6,7,3.5,4.5,4.5][i],2 if i in [1,5,8,10] else 1)
def mainnote():
 par('论文值 → 本组值（相对偏差）。红色表示偏差绝对值超过 5%。',9.5,False,gray,4,0)
for e in list(body):
 if not e.tag.endswith('}sectPr'):body.remove(e)
for g,col,idx in [('IV_BASE',1,[1,2,3,4,8,9]),('IV_SEHTAG',2,range(1,11)),('IV_Extra',3,[1,2,3,4,8,9]),('IV_stall_monitor',4,range(1,11))]:
 for j,(b,v) in zip(idx,ref(g)):pair(cell(0,j,col),b,v)
for j,(b,v) in enumerate([(9.6,121/8),(11.2,10),(8.4,10)],1):
 pair(cell(6,j,3),b,v,3 if j==1 else 2)
 for col,base in [(4,[10,12,9]),(5,[11,13,10])]:tx(cell(6,j,col),str(base[j-1])+' → —')
for j,cnt in enumerate([8,1],1):
 tx(cell(6,j,6),f'{cnt} → 见注')
 tx(cell(6,j,7),f'{cnt}/{cnt} → 见注')
 tx(cell(6,j,8),'UAF → 合并验证')
tx(cell(6,3,8),'GEN → GEN (12)')
for j,(b,v) in enumerate(ref('XII_A')):pair(cell(8,2+j//5,1+j%5),b,v)
def duo(c,bb,aa,n=2):
 tx(c,f'{bb[0]:g}/{bb[1]:g} → ')
 p=c.paragraphs[0]
 for i,(b,a) in enumerate(zip(bb,aa)):
  if i:font(p.add_run(' / '),10)
  err=pc(b,a) if b else None
  x=f'{val(a,n)}（{mypct(err)}）' if b else (f'{val(a,n)}（{a:+.2f} pp）' if a else '0.00（0 pp）')
  font(p.add_run(x),10,False,red if b and abs(err)>5+1e-9 else black)
model=rows(A/'03_结果/l06_aligned_model.csv')
raw14=[]
for j,mc in enumerate([4,8,16]):
 for i,ws in enumerate([4,8,16,32]):
  rr=[next(float(r['hits'])/1000 for r in model if r['keep_age']=='True' and r['scenario']==s and int(r['ws'])==ws and int(r['mc'])==mc) for s in 'ab']
  bb=(100,100) if ws<=mc else (0,[[0,72,65,60],[0,0,84,78],[0,0,0,89]][j][i])
  duo(cell(10,j+2,i+1),bb,rr)
 raw=[]
 for s in range(2):
  d=logs(K/f'06_k06_table14/sim_mc{mc}_s{s}/run.txt')[-1]
  raw.append(int(d['mbox0'])/int(d['mbox2']))
 raw14.append(raw)
 duo(cell(10,j+2,5),[(5.1,3.15),(5.1,2.58),(2.1,2.1)][j],raw)
print('raw14',raw14)
for j in range(2,7):
 for col in range(1,7):
  pp=cell(5,j,col).paragraphs[0]
  for r in pp.runs:
   if '（' in r.text:r.text=r.text.replace('（','\n（')
for j in range(2,5):
 for col in range(1,6):
  pp=cell(10,j,col).paragraphs[0]
  for r in pp.runs:
   if r.text==' / ':r.text='\n'
   if '→' in r.text:r.text=r.text.split('→')[0].strip()+' →\n'
for j in range(1,10):
 for col in [2,5]:
  for rr in cell(11,j,col).paragraphs[0].runs:rr.text=rr.text.replace('（','\n（')
 for rr in cell(12,j,7).paragraphs[0].runs:rr.text=rr.text.replace('（','\n（')
tx(cell(10,1,0),'MC entries',b=True)
for j,grp in enumerate(rows(V/'VIII_离线审计证据/逐项核验.csv'),1):
 if j==9:pair(cell(4,j,3),.40,float(grp['16MHz折算']),4,'0.40 s')
for i,rr in enumerate(rows(V/'TableIX_代码体积与动态退休指令复现/comparison.csv'),2):
 for col,ck,fk in [(3,'paper_text_pct','text_pct'),(6,'paper_inst_pct','inst_pct')]:
  pair(cell(5,i,col),float(rr[ck]),float(rr[fk]),4)
  for run in cell(5,i,col).paragraphs[0].runs:run.text=run.text.replace('（','\n（')
for j in range(1,10):
 for i,cols in [(11,[2,5]),(12,[7])]:
  for col in cols:
   cc=cell(i,j,col)
   for run in cc.paragraphs[0].runs:run.font.color.rgb=RGBColor.from_string(red)

stamp=datetime.datetime.now().strftime('%H:%M')
m4=[]
for kind,dirname in [('base','03_m2_traj/sim_BASE'),('seh','04_m3_cand/sim_M3_HAT_G0')]:
 for ri in range(1,11):
  path=W/dirname/f'run_m4_{kind}_r{ri}.txt'
  if not path.exists() or 'SIM_PASS ' not in path.read_text(errors='replace'):continue
  regs=logs(path)
  m4.append((kind,ri,sum(int(r['mbox2']) for r in regs),st.mean((int(r['mbox0'])-int(r['mbox1']))/int(r['mbox2']) for r in regs),sha(path)))
print('M4',stamp,[(e[0],e[1],e[2],round(e[3],4)) for e in m4])
(O/'snapshot.json').write_text(json.dumps({'stamp':stamp,'M4':m4,'source':str(src),'hash':sha(src),'XIV_raw':raw14},ensure_ascii=False,indent=2),encoding='utf8')
import ast
paper=ast.literal_eval(next(n.value for n in ast.parse((W/'05_m4_table4/run_m4_table4.py').read_text(encoding='utf-8-sig')).body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='PAPER'))
base={i:v for g,i,n,v,h0 in m4 if g=='base'}
seh={i:v for g,i,n,v,h0 in m4 if g=='seh'}
assert len(base)==6
diag4=[]; totals=[0]*4
for i in range(1,11):
 pp=paper[i]
 stval=None
 if i in seh:
  regs=logs(W/f'04_m3_cand/sim_M3_HAT_G0/run_m4_seh_r{i}.txt')
  assert len(regs)==1+(i>=8)
  assert all(int(r['mbox4'])==0 for r in regs)
  if i<=4:
   kind='alloc' if i<=3 else 'free'
   r=regs[0]; n=int(r['d_'+kind+'_hit'])
   assert n==int(r['mbox2'])
   stval=int(r['d_'+kind+'_first_ex'])/n
  else:
   stval=st.mean(int(r['d_csr_7c3'])/int(r['mbox2']) for r in regs)
  if i==10:print('R10',[(r['d_fault'],r['d_trap']) for r in regs])
 vv=[base.get(i),seh.get(i),seh[i]-base[i] if i in base and i in seh else None,stval]
 diag4.append([i,pp['name'],*vv])
 for j,key in enumerate(['base','sehtag','extra','stall']):
  b=pp[key];num=vv[j];c=cell(0,i,j+1)
  if b is None:tx(c,'N/A')
  elif num is None:tx(c,f'{b:g} → 待完成')
  else:
   totals[j]+=int(abs(pc(b,num))<=5+1e-10)
   pair(c,b,num,5 if abs(num)<.001 and num!=0 else 3)
print('results',diag4,totals)
with (O/'表IV主表复算.csv').open('w',encoding='utf-8-sig',newline='') as f:
 wr=csv.writer(f);wr.writerow(['序号','场景','BASE','SEHTAG','Extra','Sec.stalls估计']);wr.writerows(diag4)
for z in [0,8,10,2,4]:
 vers={0:'M4  ·  P1.5M',6:'P1.5M  ·  分阶段验证',3:'历史实测与 M5 进度',8:'K05  ·  首笔分配',10:'WS16  ·  未扣控制循环',2:'V3  ·  实现后估算',4:'样片周期  ·  16 MHz 折算'}[z]
 font(orig[heads[z]].add_run('     /     '+vers),11,True,dark)

par('CY63300 / SEHTAG     2026 年 12 月 23 日汇报材料',12,True,dark,1,5)
par('论文实验复测进展与偏差分析',24,True,black,1,5)
par('数据截至 12 月 22 日 '+stamp+'。P1.5M 完成版。表 IV、X 用本轮实测，表 XII、XIV 在同页列出本轮补测。周期越低表示执行越快，复现评价仍按双向 ±5% 判断。',11,False,gray,1,8)
note('主要结论','防护系统的资源占用已降低，隔离队列的错误类型得到逐笔确认。指令延迟的最新改动改善了两项软件基线，但尚未证明防护后的整表性能接近论文。100 MHz 时序目标仍未达到。',12)
newtable(['范围','本次可以报告的结果','比较时要保留的条件'],[
['表 IV　指令延迟',f'M4 主表中 BASE 达标从 2/6 增至 4/6。防护达标 {totals[1]}/10，增量达标 {totals[2]}/6。','M 版防护空闲池 11.745 拍（+4.87%），隔离重用 5.625 拍（−39.52%）。'],
['表 V、VI　资源和时序','防护系统从 34,258 降至 14,858 LUT，FF 从 18,980 降至 6,771。','HW12.1 为综合结果。独立 R8 布线估算 26.35 MHz，不能与 V3 的 52.27 MHz 串成一条趋势。'],
['表 VII、X　响应与重用','表 X 分阶段触发 8、1、1 次异常，全部检测，延迟 15.125、8、9 拍。','表 VII 服务器包完成流程验证，长测待执行。表 X 没有足够样本计算尾部延迟。'],
['表 VIII　18 项实物','ADPCM 解码的实物周期与折算性能均在 ±5% 内。CRC32 离线优化节省 37.49% 周期。','18 项沿用既有样片记录。离线优化不覆盖样片数据，16 MHz 为统一折算条件。'],
['表 XI–XIV　容量和缓存','HAT 扩容的 LUT 增量与论文仅差 2.24%。WS16 六组 3,072 笔访问的已记录字段逐笔吻合。','表 XII 复核五个点。表 XIV 扣对照后 4/6 达标，软件原窗 0/6。'],
['表 IX、图 6、图 7','已量化代码规模、执行指令及缓存粒度的影响。','使用精简程序。图 7 严格版能静态计数，九个程序未完整执行。']
],[6.0,12.3,13.6],11,4.8)
note('如何阅读','每格按“论文值 → 本组值（相对偏差）”排列。偏差＝（本组值－论文值）÷ 论文值。按原始精度判定，超过 ±5% 的本组值标红。原值为零时用百分点差，不算相对偏差。破折号表示缺同口径数据，N/A 表示该配置不适用。')
note('表 I–III','表 I 为文献方案比较，未独立部署全部外部方案。表 II 按指令语义核对分配、释放、元数据访问和异常。表 III 核对默认配置，主要对照为单核 RV32IM、4 位标签、256 项 HAT、8 项 MetaCache、8 项隔离队列及 4 项最近释放记录。三表不计算性能达标率。')
evidence('作者实验设置第 56、60、64、70、114、125、132 段。各表下方列原始记录。归档根目录为 Obsidian 的 CY63300 / 论文复测，仿真根目录为 D:/CY_SIM。')
start(0)
note('方法','P1.5M 的 M4 批次，Vivado XSim 2022.2。BASE 用直接地址链表，防护用非位图分组搜索，首组找到空槽即可提交。每笔净周期＝（总周期−配对空窗）÷实际操作数，增量取同批防护减基线。读写与两种异常分别计时后等权平均。',11)
note('如何读停顿','按本轮脚本，前四行为执行开始至首次选中，后六行取硬件计数器 0x7C3 每笔均值。二者是不同的观测量，均为近似指标。前四行若改用完整阻塞为 10.760、5.000、20.000、7.531 拍，未用于主列。',11)
note('与 K 版对比',f'BASE 达标从 2/6 增至 {totals[0]}/6，防护达标仍为 {totals[1]}/10，增量 {totals[2]}/6，停顿近似值 {totals[3]}/10。空闲池防护由 13.835 降至 11.745 拍，隔离重用从 8.875 降至 5.625 拍。前两行预热后均为旧块重用。',11)
note('分配与释放','近满每批三笔都搜到最后一组。基线每批多三条校验指令，仍仅 6 拍，防护 20 拍，增量 14 拍。正常释放的基线要查地址范围与对齐、回写链表，防护组由专用指令完成。第 2、4 行负增量说明硬件路径比本组软件快，不表示检查本身零成本。',11)
note('访问与异常','命中时检查与访问重叠，未观察到额外等待。9 个对象轮换超过 8 项缓存容量，未命中阻塞约 3.44 拍。重复释放有 10 万次判错，未进入陷阱。末行越界与释放后使用各 10 万次。含返回的软件净值为 8.000 拍，检测至入口为 3 拍。0x7C3 记 3 拍，同期流水线冻结为零。',11)
ds=json.loads((W/'05_m4_table4/m4_table4_summary.json').read_text(encoding='utf-8-sig'))['diag']
fr=ds['R1_FRESH_SEH'][0];fb=ds['R1_FRESH_BASE'][0];q1,q2=ds['R4_SPLIT_SEH']
assert len(seh)==10
note('独立短测',f"去掉预热，首批 {fr['n']} 笔分配的 BASE 为 {fb['net']:.3f} 拍、防护为 {fr['net']:.3f} 拍，其中新块 {fr['fresh_blk']} 笔。释放前 8 笔仅入队为 {q1['net']:.3f} 拍，随后 120 笔满队逐出为 {q2['net']:.3f} 拍。均为独立对照。",10.5)
evidence('D:/CY_SIM/P15M 下 03_m2_traj/sim_BASE、04_m3_cand/sim_M3_HAT_G0 的 run_m4_*.txt。每个子场景约十万笔、单轮，短测见第 15 页，负增量的反汇编和计算见第 17 页。')
start(1)
note('方法','HW12.1 在 Vivado 2025.1、xc7z020clg400-1 上分别综合 RISC-V 核与整套系统。基线取 ref.BASE_CORE 和 full.BASE_SOC，防护取 both 版。同步 HAT 存储使用一个 BRAM，另改写影子表存储。这里比较综合资源，时序另见表 VI。')
note('改进幅度','同一工程的防护系统依次使用原存储、同步 BRAM、同步 BRAM 加影子表优化。LUT 为 34,258 → 15,636 → 14,858，FF 为 18,980 → 9,125 → 6,771。相对起点分别减少 56.63% 和 64.33%。防护核也从 26,127 LUT、16,667 FF 降到 7,423 LUT、4,344 FF。')
note('为什么核偏大','防护核比论文多 2,419 LUT、1,269 FF。该版本仍保留 bnbcache、fnld、fnst 和 ldptr 等逻辑，状态存储也未完全移入 BRAM。资源下降主要出现在存储映射改变时，各模块对剩余差额的贡献尚未逐项分离。')
note('为什么系统偏小','防护系统减去防护核，本组为 7,435 LUT，论文为 10,926，差 3,491，抵消了核的 2,419 个增量。两次独立综合存在跨层优化，差额只能描述系统边界。基线系统关闭调试后少 2,319 LUT、1,899 FF，增加 RAM 深度后多 6,500 LUT，其中 LUTRAM 增加 6,144。')
note('结论','防护系统 FF 偏差 +3.47%，已进入目标。系统 LUT 仍低 6.73%。在 RAM 深度、调试与外围清单完全一致之前，不能把系统总量接近推断为每个模块都已复现。')
evidence('2026-12-21_TableV_HW12.1回传验收/results.csv、delta.csv 和 synth.rpt。系统工程有三态转换警告，尚未据此验证板级 I/O。')
start(2)
note('方法','历史 V3 适配工程。整核在 Zynq-7020 上按 10 ns 约束布局布线，估算频率＝1000 ÷（10 − WNS）。功耗取 100 MHz 活动假设下的估算。中间各行取独立模块综合，不能相加还原整核。尚未按作者至少三个实现种子完成统一复测。',11)
note('资源差异','TCU、SIEU 用独立组合模块统计，SIEU 以 SEU 参照，接口寄存器不在该层。HAT 表项映射到 BRAM，部分 FF 转为存储资源。MetaCache 单独为 912/780 LUT/FF，放回 V3 层级为 543/428。MetaIndex 单独保留 2,400 FF，隔离模块保留队列状态，需按同一模块边界核实剩余差值。',11)
note('时序与功耗','基线、整核的最差路径分别含 22、25 级逻辑，均从译码执行寄存器到寄存器堆。负裕量表示 10 ns 未满足，不能按 100 MHz 声称有效吞吐。两版估算静态功耗均为 103 mW，整体增量 27 mW，论文为 32 mW。缺少同一活动向量，不能把功耗偏低归因于节能。',11)
note('独立工程对照','R7、R8 与上表 V3 工程不同。R8 最差路径中布线占 32.875 / 37.898 ns，约 86.75%。',11)
newtable(['整核版本','查询位扇出','布线后估算频率','相对 R7 的资源变化'],[['R7','800','14.50 MHz','对照'],['R8','48','26.35 MHz','+969 LUT，+23 FF']],[7,6,8,10.7],10.5,2,[1,2,3])
evidence('Vivado_Zynq7020_同平台硬件综合频率与功耗复现，table_vi_timing_all、table_vi_modules、table_vi_power。另见 2026-12-18_R7_R8_整核布线与关键路径复盘/compare.csv。')
start(3)
note('方法','IRQ 取历史 V7 加速仿真，每场景一万次。异常入口和响应取独立 H_DIAG 数据。论文正常 IRQ 取 FPGA，原设置为每 100,000 拍一次、每场景 100,000 次。当前两批 RTL 数据不代表同一轮板级测试。',11)
note('中断为什么偏高','正常防护 P99 为 38 拍，论文 27。独立的 70 次短测中，从请求到第一条 ISR 指令只需 14 拍，若等到主体则为 37 拍。BASE 同样从 9 增至 28 拍。入口与主体之间包含保存和准备工作，足以改变偏差方向，但不能把这段时间从历史 P99 直接扣除。',11)
note('异常为什么偏低','七类入口均比论文短，当前采用硬件判定至处理入口的时间戳。简化路径与判定沿位置可能同时影响读数。最小、诊断和全现场处理程序的响应分别为 14–19、18–23、36–41 拍，说明恢复工作量显著影响响应，尚不能独立解释每个入口差额。',11)
note('场景差异','越界响应为 18 拍，和论文一致。UAF、重复释放及旧指针响应分别少 3、2、4 拍。来源转换多 2 拍，非法运算与信任流控制均为 23 拍，分别多 9、3 拍。检测列为论文类别，本地部分共用告警，不能据此断言七种独立错误码均已确认。',11)
note('M5 进度','服务器任务包已核对 36 个文件，断点恢复及 99 个回传文件通过校验。传感器负载按每十万拍一次，各完成 5 次中断，仅验证运行流程。按当前速度估算，十万次需 BASE 约 90.5 小时、防护约 174 小时。上表沿用历史数据。',10.5)
evidence('P15M/07_m5_table7/m5_t7_verify_report.json。TableX_XII_VII 联合补测 faults_3handlers_summary.json。2026-12-18_TableVII_中断复测与四包手动教程/复测日志.md。D2 每场景 14 次仅作流程验证。')
start(4)
note('方法','18 项取历史 CY63300 样片周期。右列按 16 MHz 折算，吞吐＝频率÷单位周期，耗时＝周期÷频率。qsort 的单位成本也按 16 MHz 折为秒。Patricia 实测 500×100，论文 50,000×1。',10.5)
note('结果与超差','只有 ADPCM 解码双指标在 ±5% 内。周期主要受每轮实际工作量和访存路径影响，速率还受论文显示精度影响。CRC32 和 ADPCM 编码离线分别提速，未改变样片记录。逐项原因及证据见后附“18 项实物偏差解析”。',10.5)
evidence('VIII_离线审计证据/逐项核验.csv，包含原始总周期、输入分母、固件和采样记录。')
start(5)
note('方法','五项精简程序对照 BASE 和可运行的范围检查模型。Text 取最终 .text 字节数。Instret 列用 RV32IM 解释器计数，与 Icarus RTL 逐条核对 PC 和机器码，以百万条表示，未直接读取硬件 minstret。两种开销均为本组增量除以本组 BASE。表中括号比较两组开销的相对偏差，不能直接视为百分点。')
note('代码为什么偏小','五个本组 BASE 仅 824–2,828 B，论文为 6,144–28,810 B。本组仅保留精简算法与最小运行环境。新增量分别为 80、80、112、136、80 B。CRC32 的 80 B 除以 824 B 为 9.71%，而论文 64 B 除以 6,144 B 仅为 1.04%。小分母放大了固定代码的影响。')
note('动态开销为什么反而低','五项全程仅增加 20、20、28、34、20 条，核心区计数均未变。CRC32 固定代码对照把输入从 256 增至 1,024，BASE 从 22,335 增到 45,405 条，仍只增加 20 条。新增工作集中在固定路径，未随每次内存访问增长。')
note('与之前相比','严格插桩版五项均在栈写入处停止，表内仅列可运行模型。沿用历史模型，能解释本组的增幅方向，不能将精简计数按倍数换算为完整程序。作者要求同库、同链接、同输入并至少重复 20 次，该条件尚未满足。')
evidence('TableIX_代码体积与动态退休指令复现/comparison.csv、TableIX_固定代码工作量补测。作者实验设置第 70 段。')

cross=json.loads((W/'06_m4_cross/m4_cross_summary.json').read_text())
s10=cross['table10']
for j,(b,v) in enumerate(zip([9.6,11.2,8.4],[s10[k] for k in ('stage1_fill_sw_cyc_op','stage2_evict_sw_cyc_op','stage3_reuse_sw_cyc_op')]),1):
 pair(cell(6,j,3),b,v,3)
 n=[8,1,1][j-1]
 tx(cell(6,j,6),f'{n} → {n}')
 tx(cell(6,j,7),f'{n}/{n} → {n}/{n}')
 tx(cell(6,j,8),'UAF → UAF (9)' if j<3 else 'GEN → GEN (12)')
start(6)
note('方法','P1.5M，9 个 16 B 对象、8 项隔离队列。先释放 A0–A7 并逐一检查旧引用。再释放 A8，使 A0 退出隔离，检查 A8 旧引用。最后重新分配并确认返回 A0，检查上一代 A0。主表采用软件计时总拍数除以操作数。',11)
newtable(['计时范围','释放 A0–A7','满队释放 A8','首次重用 A0','说明'],[['L0 软件窗','15.125','10.000','10.000','旧版九次 UAF 集中检查'],['M4 软件窗','15.125','8.000','9.000','分阶段检查，三段共 10 笔操作'],['M4 执行段','7.000','7.000','6.000','独立观察执行起止，未替换软件窗']],[5.7,5.4,5.2,5.4,10.2],10.5,2.5,[1,2,3])
note('偏差原因','第一段 121 ÷ 8 计入索引、取指针及循环，后两段各用单笔窗口。首次重用可在第一组提交。相对 L0，满队释放少 2 拍，但与论文的距离反而扩大。时点与负载都改变了，不能把全部变化归于 HAT。',11)
note('检测证据','十次均进入处理程序并返回，故障沿 mem_we 为 0，写回 x30 的数值与异常 PC 一致。固件核对目标寄存器哨兵未变。A0 同址重用代际从 1 变为 2，新引用读写成功，旧引用触发代际不符。',11)
note('统计范围','第一段只有整批计时，后两段各一笔。未取得同口径单笔延迟分布，P99 和 Max 留空。未记录论文错误顺序字段的独立统计，不补填 0/0。',11)
evidence('P15M/04_m3_cand/sim_M3_HAT_G0/run_m4_table10.txt、ops_m4_table10.csv 及 06_m4_cross/fw_m4_table10.c。')
start(7)
note('方法','历史 V3 整核，Vivado 实现后读取资源与功耗报告。固定标签 4 位、MetaCache 8 项、隔离 8 项，HAT 从 64 扩到 512 项。各档均为 1 个 BRAM。固定 100 MHz 目标估算功耗，不能据此推断实际工作频率。')
note('变化趋势','HAT 从 64 增至 512 项，LUT 增加 1,092，论文增加 1,117，增量仅低 2.24%。这表明总 LUT 偏高的主要表现是共有逻辑的起点不同。64 项时已经多 2,973 个，512 项时多 2,948 个。')
note('FF 为什么仍偏高','64 项时多 2,927 FF，512 项时多 2,555 FF。本组扩容仅增加 662 FF，论文增加 1,034。表项部分映射到 BRAM，固定的索引与缓存寄存器仍保留。现有层级统计不足以证明这几部分各自贡献了多少差额。')
note('功耗差异','四档估算只从 0.147 W 变至 0.150 W，论文从 0.164 W 升至 0.194 W。各档 WNS 约 −9 ns，表项存储资源没有随容量增加而跨越新的 BRAM 数量档位。缺相同切换活动，暂不能单独归因于容量。')
note('版本范围','本轮沿用同批容量扫描。表 V 的 HW12.1 只有独立综合结果，不能将其 256 项锚点填入这一组实现后数据。')
evidence('Vivado_Zynq7020_同平台硬件综合频率与功耗复现/table_xi_hat_vivado_vs_paper.csv。256 项锚点为 c03_v3_xil_h256_m8。')
start(8)
note('方法','K05 完整桥接，16 路非位图分组搜索。分配从空隔离队列开始，按容量×目标比例向下取整，顺序预填后计首笔，扣除空读。每格只有一次首笔，和作者的平均值只做数值对照。查询为 64 个对象、步长 7 的十万次访问。')
note('M4 新补测','四个分配点与上表软件值一致。每组并行看 16 项，空槽越靠后，跨组越多。下表偏差以软件窗计算。',10.5)
t12=newtable(['容量与场景','存活 / 隔离 / 空闲','扫描组数','EX 拍','论文 → 软件拍（偏差）'],[[label,f"{e['live_before']} / 0 / {e['free_before']}",str(e.get('groups','—')),str(e['ours_ex']) if 'groups' in e else '未独立测量',''] for label,e in zip(['64 · 99%','256 · 90%','256 · 查询','512 · 50%','512 · 99%'],cross['table12'])],[5.9,6.6,4.5,5.6,9.2],10,1.3,[1,2,3,4])
for j,e in enumerate(cross['table12'],1):pair(t12.rows[j].cells[4],e['paper'],e['ours_sw'])
note('查询边界','M4 顺序访问 64 个对象，共 2,048 次未命中，扣空循环后 (30,721 − 8,193) ÷ 2,048 = 11 拍，仍含取指针与异或。脚本将 11 同填为 EX，未独立计时。K05 步长 7、十万次、扣配对控制循环为 5 拍。',10.5)
note('256 项、标称 90% 的三种负载','论文原值为 14 拍。连续组先释放再申请，申请前少一个存活项。下表分别列示，保留上表同条件的首笔值。')
nt=newtable(['负载','申请前存活数','隔离队列','样本数','分配周期','相对 14 拍'],[['顺序预填，首次申请','230','空','1','21.00000','+50.00%'],['空槽分散，独立布局','230','满','16','8.18750','−41.52%'],['连续释放、再申请','229','满','100,000','14.00988','+0.07%']],[7.2,5.2,4.4,4.3,5.2,5.5],10.6,3,[1,2,3,4,5])
for j in [1,2]:
 for col in [4,5]:nt.rows[j].cells[col].paragraphs[0].runs[0].font.color.rgb=RGBColor.from_string(red)
evidence('P15M/06_m4_cross/fw_m4_table12.c、run_m4_cross.py，P15k/05_k05_table12，P15L/05_l05_table12/l05_groupB_results.csv。')
start(9)
note('方法','历史 V3 同一整核固定 HAT 256 项、隔离队列 8 项，仅改变 MetaCache 容量。读取布局布线后整核 LUT、FF 及 100 MHz 目标下的估算功耗。8 项与表 VI、XI 共用同一实现。')
note('扩容的代价','从 4 到 8 项，LUT 增加 324，论文增加 179。从 8 到 16 项，本组增加 929，论文增加 362。折算每个新增缓存项，LUT 从 81.0 升到 116.1，论文约为 44.8 和 45.3。')
note('为什么增量不同','本组 FF 同期增加 201、378，论文增加 202、383，寄存器增长接近。差距主要表现为组合逻辑扩展，更多并行比较与选择路径是待验证因素。只有同层级增量报告才能分辨比较器、替换控制和综合重构各自的贡献。')
note('绝对值和功耗','4 项时已有 2,853 LUT、2,814 FF 的起点差。容量扩大至 16 项，估算频率从 53.34 降至 50.32 MHz，估算功耗只增加 5 mW，论文增加 17 mW。当前没有等吞吐、等活动向量的复测，不能将低估算解释为节能。')
note('与之前相比','资源数据沿用同批 V3。表 XIV 的缓存策略核验属于运行时实验，不会自动改变已归档的综合结果。')
evidence('Vivado_Zynq7020_同平台硬件综合频率与功耗复现/table_xiii_mc_vivado_vs_paper.csv，t13_v3_mc4、c03_v3_xil_h256_m8、t13_v3_mc16。')
start(10)
note('方法','每格顺序／热点。顺序采用普通 LRU 循环访问。热点采用标签感知 LRU，两个高等级对象合计占一半，其他对象轮转。WS16 从六组整核日志复算，每组十万次。WS4、8、32 为 L06 模型，尚缺同版 RTL 对照。')
note('为什么周期列变大','按作者第 132 段，以 WS16 的 Δmcycle 除以访问数，主列包含索引与循环控制。以 8 项热点为例，总数 1,753,589 拍，原窗 17.53589 拍/次。扣去 1,457,154 拍配对空窗后才是 2.96435。改变的是统计窗口，硬件没有因此变慢。')
note('扣除循环的对照','上表软件原窗 0/6 达标。下表是同批日志扣除控制循环后的净值，4/6 达标。作者是否使用相同循环仍需确认。',10.5)
nt=newtable(['MC 项数','顺序原窗','顺序净值与论文对比','热点原窗','热点净值与论文对比'],[[str(mc),val(raw14[j][0],5),'',val(raw14[j][1],5),''] for j,mc in enumerate([4,8,16])],[4,5.1,8.7,5.1,8.8],10,1.7,[0,1,2,3,4])
for j,(b,v) in enumerate(ref('XIV_net')):pair(nt.rows[1+j//2].cells[2+2*(j%2)],b,v,5)
note('热点为何偏低','低等级对象在满表时轮换。WS16 热点在 4、8 项下命中 53.571%、67.855%，低于论文 11.429、16.145 个百分点。回填年龄更新与热点访问次序还需对齐。',10.5)
note('M4 逐笔核验','WS16 每组 512 次，表中顺序／热点并列。3,072 笔的命中、查询对象、槽号、逐出及前四个年龄字段均与模型一致。初始化和访问序列不同，不替换上表十万次数据。',10)
newtable(['容量','命中次数（各 512 笔）','命中率（%）','原窗拍 / 次','逐笔分歧'],[[str(x['cap']),f"{x['rtl_hits']} / {y['rtl_hits']}",f"{x['rtl_hits']/5.12:.2f} / {y['rtl_hits']/5.12:.2f}",f"{x['raw_cyc_per_acc']:.3f} / {y['raw_cyc_per_acc']:.3f}",'0 / 0'] for x,y in zip(cross['table14'][::2],cross['table14'][1::2])],[4,7.6,7.3,7.5,5.3],9.8,1,[1,2,3,4])
evidence('P15M/06_m4_cross/sim_mc*_p*/mc_*.csv，P15k/06_k06_table14，P15L/06_l06_table14/l06_aligned_model.csv。')
start(11)
note('方法','九项精简程序，按核心区计数。并行组以对象为单位，8 项缓存；串行组在同一负载上关闭并行检查。单柱为原图估读，平均用耗时比的几何平均。ASan--、PTAuth、PACMem 未独立部署。',11)
note('与论文相比','并行组几何平均 0.0178%，论文 9.21%，差 −9.1922 个百分点。串行为 13.0750%，原图 37.12%。四个对照组均通过精简程序校验，但原版完整检查候选 0/9 运行完成，以上数字只覆盖静态区域登记模型。',11)
note('逐项超差','libquantum、sjeng、milc 没有失效。其余六项各仅 1–8 次。对象覆盖把同一区域的重复访问合并为命中，等待很少。关闭并行后每次检查都会增加可见延迟，各程序的访存占比不同，串行开销也随之变化。',11)
note('容量对照','固定 64 B 分段，容量 4、8、16 项的开销分别为 8.1753%、3.4508%、2.1292%。4 项的平均最接近，但去掉 hmmer 仅 4.8432%。不能以平均接近替代九项逐项复现。',11)
evidence('Fig6_九项基准程序运行开销复现/fig6.csv、means.csv，Fig6_分段缓存容量对照/summary.csv。')
start(12)
note('方法','使用精简程序，固定 -O2 和严格插桩版，按最终 ELF 的全程序可执行机器指令计数。每项增量除以本组 BASE，再按九项指令数比值求几何平均。表内 WRTAG 与 WRPLM 只列两类标记。',11)
note('进展与边界','完整严格版静态增加 11.4346%，论文 1.16%，相差 10.2746 个百分点。仅登记为 7.6150%，加打标为 11.2067%。九个严格版均在栈写入处停止，能复核静态计数，尚未取得有效全程运行开销。',11)
note('逐项超差','bzip2、astar、hmmer 和 gobmk 各新增 53–96 条，其 BASE 仅 268–433 条。其他五项新增 12–29 条，仍占 2.21%–7.16%。登记、地址准备和开关包含固定成本，bzip2 单是 32 条 WRTAG 与 18 条 WRPLM 已占基线的 16.13%。',11)
note('归因范围','编译后分母与插桩密度可以解释本组程序间的差异。缺少原工具的完整插桩位置和同规模二进制，尚不能量化两项因素各占论文差距多少。代码字节、静态指令和动态退休数分开报告。',11)
evidence('Fig7_平均静态指令膨胀率复现/pairs.csv，筛选 O2、strict、full，核对 variant_pass 与 stop。')

h('表 IV　方法对照与近满负载分析',True)
par('下表为 M3 短测，用于比较链表与首组提交策略。正式 M4 十行结果见第 2 页。绿色通道、模拟延时或频率折算均未用于周期计算。'.replace('绿色通道、模拟延时或频率折算均未用于周期计算。','分配与释放分窗统计，所有数值均为每次操作的周期数。'),11,False,gray)
d3=rows(W/'04_m3_cand/m3_candidates.csv')
newtable(['同批筛查','每组笔数','索引链表','地址链表','论文 BASE','地址版偏差','防护 L0 → G0'],[
 [name,str(d3[4*j]['n']),*[f"{float(d3[4*j+r]['net_cyc_op']):.3f}" for r in [0,1]],str(b),mypct(pc(b,float(d3[4*j+1]['net_cyc_op']))),f"{float(d3[4*j+2]['net_cyc_op']):.3f} → {float(d3[4*j+3]['net_cyc_op']):.3f}"] for j,(name,b) in enumerate([('空闲池循环',7.0),('隔离重用',6.5),('固定高位近满',7.1),('正常释放',5.4)])],[5,3.4,4.2,4.2,4,4.7,6.3],10.6,1.2,[1,2,3,4,5,6])
for j in [3,4]:
 for r in doc.tables[-1].rows[j].cells[5].paragraphs[0].runs:r.font.color.rgb=RGBColor.from_string(red)
note('实现改动','原 BASE 从索引表取槽号，再转成块地址。新链表直接在空闲块中保存下一块地址，前两项各节省 5 拍。G0 在首组就找到空槽时提前提交，隔离重用由 6.625 降到 5.625 拍，离论文 9.3 更远。固定高位需继续搜索，未受益。',11)
assert len([r for r in m4 if r[0]=='base'])==6
note('正式基线','M4 全规模 BASE 的空闲池、隔离重用、近满、正常释放、读写命中及未命中分别为 6.985、6.625、6.000、9.992、2.000、2.000 拍，4/6 达标。前两项各 10 万笔。近满 99,999 笔，比论文低 15.49%。正常释放 99,968 笔，高 85.04%。读、写按子场景等权。',11)
note('首行配对','M4 空闲池的防护组为 (1,976,500 − 802,000) / 100,000 = 11.745 拍，较 11.2 高 4.87%。减同轮基线后为 4.760 拍，较 4.2 高 13.33%。十万笔均为旧块重用。EX 至选中为 8.76 拍，HAT 受理至选中为 5.76 拍，都高于论文的 3 拍。',11)
note('隔离重用','M4 防护组十万笔为 5.625 拍，比论文 9.3 低 39.52%。增量为 −1.000 拍。首组命中后直接提交，省去后续搜索。这里变快却扩大了复现偏差。',11)
note('为何有两组数','短测近满为 5 拍，正式为 6 拍。反汇编显示，正式版每批三笔在两次 rdcycle 间多出三条 XOR 校验指令，空窗未包含校验。净值为 (899,991 − 299,997) / 99,999。',11)
h('近满分配　同样的存活数为何产生不同结果')
d2=rows(W/'03_m2_traj/m2_trajectories.csv')
newtable(['分配位置','软件净周期','EX 至选中','HAT 至选中','分配阻塞','EX 含首尾'],[[name,*[f'{float(r[key]):.4f}' for key in ['net_iso_cyc_op','first_hit_ex','first_hit_hat','alloc_sec_stall','ex_incl']]] for name,r in zip(['固定高位','低位循环','混合，种子 17','混合，留出种子 20261222'],d2[::3])],[7.3,5.1,5.0,5.1,4.5,4.7],10.5,1.2,[1,2,3,4,5])
note('时点差异','各轨迹 2,046 笔，三笔申请前依次有 245、246、247 个存活对象，隔离 8 项。EX 比 HAT 受理早 3 拍。留出轨迹从 EX 至选中为 10.2014 拍，接近论文停顿 10.2，实际整段分配阻塞为 12.2674 拍。该轨迹净值也为 12.2674，低于论文 18.5，不能与高位的 20 拍合并。',11)
evidence('P15M/03_m2_traj、04_m3_cand 中 m2_trajectories.csv、m3_candidates.csv 和 run_m4_*.txt。近满校验见两版 fw_build 下的反汇编。')
h('表 VIII　18 项实物偏差解析',True)
par('同一程序的吞吐随单位周期反向变化，按耗时报告的 qsort 与 Dijkstra 则同向变化。以下区分已验证的影响与仍需原输入才能判明的因素。',11,False,gray)
newtable(['程序','相对论文的周期或耗时差','可核实的影响与未解决部分'],[
['CRC32','+9.38%','同一固件在默认、易失修调和恢复默认三组均为 71,680,749 拍。离线改为整字取数和展开，14.005 → 8.755 拍/B，接近当前样片 8.7501。原输入与展开方式仍需核对。'],
['AES 加密、解密','+223.18%、+198.32%','两方向均约 1,241 拍/块，论文为 384、416。离线解密改为 -Os 后仍约 68.73 拍/B。查表访存是候选因素，单改优化级别不足以消除差额。需分拆轮密钥准备和块处理。'],
['Blowfish 加密、解密','+53.44%、+46.13%','两方向均为 61.3754 拍/B。计入密钥初始化后只增加约 0.14 拍/B，无法覆盖 19–21 拍/B 差距。需核查轮函数展开与 S 盒访问。'],
['SHA-1','−11.12%','每字节少 5.338 拍。当前为 32 KiB 批处理的均摊值。分块、末块填充和初始化是否同窗尚未确定，缺少独立差额分解。'],
['bitcount','+142.86%','只加载约 7.04 拍/字，完整路径 17.00。作者公开程序每个输入调用五种计数算法，需核实按字还是按算法调用计数，不能任意除以五。'],
['stringsearch','−87.93%','采用 BMH 跳步。全文均摊 1.2073 拍/B，实际比较约 23.35 拍/次。每百字节约五次比较，文本和模式改变可显著改变访问数。'],
['qsort','−88.25%（折算耗时）','本组为有符号输入和迭代快排，公开程序用无符号输入及库回调。752,231.2 拍按默认计数率约 0.6943 秒，按 16 MHz 为 0.0470 秒。时基足以改变偏差方向。'],
['basicmath','−5.46%','每次少 6.55 拍。该均值取十万次运算、20 轮。尚缺各数学函数的调用次数和输入分布，组合权重的贡献未定。'],
['FFT、IFFT','−15.21%、−12.49%','512 点 Q31，计时排除复制与校验。移植版单轮 RTL 只少 3 拍，远小于 16,736、14,992 拍差额。需逐级比对定点缩放和逆变换归一化。'],
['ADPCM 编码、解码','+11.93%、+4.65%','编码离线短测由 56.581 降至 49.718 拍/样本，码流相同。解码短测 45.690，仅核对末状态。1,000 样本短测与样片的 8,000×80 分列。解码实物双指标达标。'],
['GSM 编码、解码','+49.76%、−26.36%','移植 libgsm、-Os，每轮 50 帧，不计输入复制。公开样例 20 帧、-O2，编码含输入生成。全字访存使两方向指令数都增加，不能单独解释相反偏差。'],
['Dijkstra','−88.09%','本组每轮一项单源最短路，公开版一次计时含多次路径计算。两套 RTL 与实物均为 2,829,321 拍。原图、起点与松弛次数未对齐。'],
['Patricia','−82.15%','本组 20 条路由建树后计查询，公开窗口另含建树与插入。总查询次数相同，重建频率与遍历深度仍可能不同。']
],[5.0,5.7,21.2],10.3,2.7)
for j,row in enumerate(doc.tables[-1].rows[1:],1):
 c=row.cells[1];p=c.paragraphs[0];v=p.text;p.clear()
 for part in re.split('([+−][0-9.]+%)',v):
  font(p.add_run(part),10.3,False,red if part.endswith('%') and abs(float(part[:-1].replace('−','-')))>5 else black)
evidence('VIII_离线审计证据/逐项核验.csv、CY63300_OSC16MHz修调与实物验证/06_20261216、P15L/08_l08_table8。默认计数率取 1.083511 MHz，仅用于时间换算。')
h('表 IV　为何隔离重用与正常释放比软件基线快',True)
note('结论','两行负增量在扣空窗前就存在。这里比较的是软件分配器与带防护的硬件指令两条执行路径。要单独测出安全检查的代价，还需要同一硬件分配器开关检查的配对实验。')
newtable(['正式实验','操作数','BASE 总拍','防护总拍','双方各扣空窗','BASE 净拍','防护净拍','每笔差值'],[['R2 隔离重用','100,000','1,512,500','1,412,500','850,000','6.625','5.625','−1.000'],['R4 正常释放','99,968','1,800,986','1,653,373','802,087','9.992','8.516','−1.477']],[5.2,3.4,4.1,3.9,4.6,3.5,3.6,3.5],10.5,3.4,[1,2,3,4,5,6,7])
note('计算检查','每笔差值用未舍入的总拍之差除以操作数。R4 为 −147,613 ÷ 99,968。若用显示的三位小数直接相减，尾数可能相差 0.001 拍。',10.5)
h('HAT 如何选择和回收表项')
note('分配','默认 HAT 256 项，按低索引优先，每组同时比较 16 项。空闲块地址由硬件链表提供，查找可用表项不使用位图。第一组可用时在接收请求的同一拍提交，后续组逐组查找。写入地址、大小、标签、代际及校验信息。',11)
note('释放与查询','释放每组匹配 32 项，校验后将块与对应槽号送入 8 项隔离队列。满队先腾出最旧一项，只有退出隔离的块才能重新使用。查询另走 MetaCache 和 HAT 查询端口，有对象编号可选对应项，无编号按地址范围匹配。',11)
h('同一批次只改首组提交时机')
newtable(['诊断实验','笔数','软件地址链表','L0 常规提交','G0 提前提交','G0 减 L0'],[['隔离重用','4,000','6.625','6.625','5.625','−1.000'],['正常释放','3,968','9.9922','8.5146','8.5146','0.0000']],[6.2,4.1,5.9,5.3,5.4,4.9],10.5,2.3,[1,2,3,4,5])
note('R2','每批 8 笔只计申请，释放在窗外。BASE 读链表头、判空、读下一地址、回写表头。防护组每笔在第一组找到可用项，省去单独的提交拍。短测精确缩短 1 拍，正式组相差同样的 1 拍。该结果不代表刚释放的块可立即重用。',10.5)
note('R4','每批 128 笔只计释放。BASE 内层正常路径含范围与 64 B 对齐判断、读表头和两次写回。防护组以 hfree 指令交给硬件处理。首组分配优化在本对照中没有缩短释放。各项检查分别耗费多少拍尚未单独测量。',10.5)
evidence('P15M/04_m3_cand/m3_candidates.csv、m3_hat_g0.patch.diff、rtl_m3/hat_core_param.v，05_m4_table4/fw_build 下 m4_base 与 m4_seh 的 r2、r4 反汇编及对应 XSim 日志。')
doc.core_properties.title='CY63300 / SEHTAG 论文实验复测进展与偏差分析'
doc.core_properties.author='CY63300 复测组'
doc.core_properties.comments=''
doc.save(O/'复测汇报.docx')
print(len(doc.tables),len(doc.paragraphs))

