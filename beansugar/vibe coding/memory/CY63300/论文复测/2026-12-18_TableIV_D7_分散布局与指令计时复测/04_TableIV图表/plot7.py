import os;os.chdir(__import__("pathlib").Path(__file__).resolve().parent)
from PIL import Image,ImageFont,ImageDraw
from pathlib import Path as P
import csv,re
from statistics import mean
d=next(P('.').glob('2026-12-18_TableIV_D7_*复测')) if not P('../02_制包验收').exists() else P('..')
a=d/'02_制包验收'
o=d/'04_TableIV图表';o.mkdir(exist_ok=True)
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
t=read(a/'Icarus_37/table_IV_primary.csv')
near=read(a/'Icarus_37/near.csv')
w=next(v for v in near if v['mode']=='W8' and v['layout']=='scatter')
h=read(a/'Icarus_37/../Icarus_37/rounds.csv')
hist=read(o/'history.csv')
def val(k):
 s=(a/f'XSim_100000/SEHTAG{k}_solo.log').read_text(errors='ignore')
 q=dict(re.findall(r'(\w+)=(\d+)',next(l for l in s.splitlines() if l.startswith('D3 '))))
 assert q['ok']=='1' and q['n']=='100000'
 return [int(q[x])/100000 for x in ['net','stalls']]
def avg(g):return list(map(mean,zip(*g)))
names=['BASE','SEHTAG','Extra','Sec. stalls']
with (o/'comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
 c=csv.writer(f);c.writerow(['版本','场景','来源','指标','论文','观测','差值','数值差%','绝对差超过15%'])
 for opt in [False,True]:
  im=Image.new('RGB',(2374,1960),'#ccddc0');b=ImageDraw.Draw(im)
  def txt(x,y,s,n=80,face='times.ttf',color='black'):
   font=ImageFont.truetype('C:/Windows/Fonts/'+face,n)
   b.text((x,y),s,font=font,fill=color,anchor='lm' if x==93 else 'mm')
  txt(1187,78,'TABLE IV',81)
  txt(1187,175,'INSTRUCTION-LEVEL LATENCY UNDER DIFFERENT METADATA',69)
  txt(1187,269,'CONDITIONS',69)
  txt(1187,356,'D7   /   W8 scattered layout + unrolled instructions' if opt else 'D7   /   Serial search + C loop',48,'timesi.ttf')
  for y in [402,612,1638]:b.line((93,y,2340,y),fill='black',width=5)
  txt(93,451,'Operation / Scenario')
  xs=[1145,1485,1820,2164]
  for x,k in zip(xs,names):txt(x,451,k);txt(x,552,'(cyc/op)',76)
  for j,v in enumerate(t):
   src='D7 C N=37';r=[v[k] for k in names]
   if j<4:
    src='D7 event N='+v['events']
    r=['—',v['service_cycles'],'—',v['event_wait']]
    if opt and j==2:r=['—',w['alloc_service'],'—',w['accept_to_pool']];src='D7 W8 scatter N=37'
   elif j in [4,9]:
    rows=[u for u in hist if (u['bench']=='exp05_hfree_df_n1000' if j==4 else u['bench'].endswith('_trap_n10000'))]
    assert len(rows)==(1 if j==4 else 4)
    r=['N/A',rows[0]['t5_cyc_per_op'],'N/A',rows[0]['t6_sec_per_op']];src='Historical '+rows[0]['n_ops']
   elif opt:
    p,s=avg(map(val,[['LDMetahit'],['LDpaper'],['LWhit','SWhit'],['LWpaper','SWpaper']][j-5]))
    m='N/A' if j<7 else '—'
    r=[m,p,m,s];src='D7 XSim solo N=100000'
   y=658+j*102
   txt(93,y,v['Operation / Scenario']+(' *' if j in (4,9) else ''),77)
   for x,k,u in zip(xs,names,r):
    ref=v['paper_'+k]
    if u in ['N/A','—']:txt(x,y,u,76);c.writerow(['诊断' if opt else '主组',v['Operation / Scenario'],src,k,ref,u]);continue
    u=float(u);delta=u-float(ref);err=100*delta/float(ref)
    txt(x,y,f'{u:.2f}',77,color='#912e20' if abs(err)>15 else 'black')
    c.writerow(['诊断' if opt else '主组',v['Operation / Scenario'],src,k,ref,u,delta,err,abs(err)>15])
  lines=['* 第 5、10 行取自历史回归。其余为 D7 实测。红色表示与论文数值相差超过 15%，仅供排查。','第 1–4 行为服务时间与事件等待，样本数依次为 9、37、37、8。第 3 行为'+('八路分散布局。' if opt else '串行连续布局。'),('第 6–9 行为 XSim 展开指令对照，每项 10 万次、1 轮。读写等权平均。' if opt else '第 6–9 行为 Icarus 的 C 循环净值，每项 37 次、1 轮。读写等权平均。'),'— 表示缺少同口径配对值，N/A 表示不适用。各列计时边界见验收记录，未完成 20 轮。']
  for n,line in enumerate(lines):txt(93,1695+n*69,line,42,'msyh.ttc')
  im.save(o/('D7_diagnostic.png' if opt else 'D7_primary.png'))
  if opt:im.resize((712,588)).save('preview7.png')


