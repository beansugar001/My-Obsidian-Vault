from pathlib import Path as P
import re,csv,hashlib
from PIL import Image,ImageDraw,ImageFont
src=P(__file__).resolve().parent
if not (src/'audit9').exists():src=src.parent
out=P(__file__).resolve().parent
D={};audit=[]
for m in ['BASE','W8']:
 for s in 'LWhit SWhit LWpaper SWpaper LDMetahit LDpaper pair warmPair near245 scatter'.split():
  if m=='BASE' and s.startswith('LD'):continue
  p=src/'audit9'/m/(s+'.log');t=p.read_text(errors='replace')
  assert '$finish called' in t and not re.search('^ERROR|^Fatal|^FATAL',t,re.M)
  runs=t.split('$finish called')[:-1]
  def parse(a):return {k:int(v) for l in a.splitlines() if l.startswith(('D3 ','TB ','WIN ','D6 ')) for k,v in re.findall(r'(\w+)=(\d+)',l)}
  q=parse(runs[0]);assert all(parse(x)==q for x in runs)
  assert q['ok']==1 and q['faults']==0 and q['n']==100000 and q['empty']==q['empty_tb'] and q['net']==q['gross']-q['empty'] and q['delta']==q['stalls']==q['frozen']
  if m=='W8':
   if s in ['pair','warmPair','scatter','near245']:assert q['req5']==q['free5']==100000
   else: assert q['checked']+q['meta']==100000 and q['hits']+q['misses']==100000 and q['misses']==q['fills']
  D[m,s]=q;audit.append([m,s,len(runs),q['gross'],q['empty'],q['net'],q['stalls'],str(p.relative_to(src)),hashlib.sha256(p.read_bytes()).hexdigest()])
def save(name,rows):
 with (out/name).open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
save('audit.csv',[['mode','scene','completed_logs','gross','empty','net','CSR','path','sha256']]+audit)
names=['halloc / free-pool','halloc / quarantine reuse','halloc / HAT near-full','hfree / normal','hfree / double-free','LDMeta / hit','LDMeta / miss','Checked load/store / hit','Checked load/store / miss','Bounds/UAF detection']
paper=[[7,11.2,4.2,3],[6.5,9.3,2.8,2],[7.1,18.5,11.4,10.2],[5.4,9.8,4.4,3.2],[None,7.5,None,2.5],[None,2,None,.1],[None,5.2,None,3.2],[2,2.1,.1,.1],[2,5.1,3.1,3],[None,9.6,None,3.7]]
def C(s):
 w=D['W8',s];b=D.get(('BASE',s));return [b['net']/1e5 if b else None,w['net']/1e5,(w['net']-b['net'])/1e5 if b else None,w['stalls']/1e5]
cols=['BASE','SEHTAG','Extra','Sec. stalls']
scenes=[[],[],[],[],[],['LDMetahit'],['LDpaper'],['LWhit','SWhit'],['LWpaper','SWpaper'],[]]
rows=[['Operation / Scenario']+cols];comp=[['场景','口径','配置','指标','论文','D9','数值差%','绝对偏差超15%']]
def compare(i,method,s,values):
 for k,p,v in zip(cols,paper[i],values):
  delta=(v/p-1)*100 if p and v!=None else None
  comp.append([names[i],method,s,k,p,v,round(delta,4) if delta!=None else '',('是' if abs(delta)>15 else '否') if delta!=None else '不评'])
for i,ss in enumerate(scenes):
 vals=[C(s) for s in ss]
 for s,v in zip(ss or [''],vals or [[None]*4]):compare(i,'C循环净值与CSR，仅数值对照',s,v)
 rows.append([names[i]]+['N/A' if p==None else ' / '.join(f'{v[j]:.5f}' for v in vals) or '—' for j,p in enumerate(paper[i])])
def render(file,rows,foot,widths,unit):
 W=sum(widths)+140;H=530+100*(len(rows)-1)+210
 im=Image.new('RGB',(W,H),'#cdddc1');d=ImageDraw.Draw(im)
 def txt(x,y,t,sz,align='mm',mx=9999):
  while True:
   ft=ImageFont.truetype('C:/Windows/Fonts/times.ttf',sz)
   if ft.getlength(t)<mx:break
   sz-=1
  d.text((x,y),t,fill='black',font=ft,anchor=align)
 txt(W/2,65,'TABLE IV',79);txt(W/2,163,'INSTRUCTION-LEVEL LATENCY UNDER DIFFERENT METADATA',66,mx=W-160);txt(W/2,249,'CONDITIONS',66)
 for y in [330,515,520+100*(len(rows)-1)]:d.line((70,y,W-70,y),fill='black',width=4)
 for i,row in enumerate(rows):
  x=70
  for j,(s,w) in enumerate(zip(row,widths)):
   txt(x+w/2 if j else x,382 if not i else 465+i*100,s,70 if i else 68,'mm' if j else 'lm',w-24)
   if not i and j:txt(x+w/2,467,unit[j-1],54,mx=w-20)
   x+=w
 for k,line in enumerate(foot):txt(72,H-145+65*k,line,44,'lm',W-145)
 im.save(out/(file+'.png'),dpi=(300,300));im.thumbnail((760,650));im.save(out/(file+'_preview.png'))
render('Table_IV_D9',rows,['D9   |   Vivado XSim 2022.2   |   W8   |   100,000 C iterations per test, one round.   Paired values show LW / SW.','One op = one C iteration. Sec. stalls = CSR delta / N.   —  No separate measurement.   N/A  Not applicable.'],[800,475,475,475,475],['(cyc/op)']*4)
w=D['W8','pair']
logs=(src/'audit9/W8/pair.log').read_text()
f=[int(b)-int(a) for a,b in re.findall(r'^F5 tick=(\d+).*?match_enqueue_edge=(\d+)',logs,re.M)][:8]
assert len(f)==8
ev=[['Operation / Scenario','N','Service','Sec. stalls','Paper','Paper stalls']]
for i,s,label in [(0,'pair',names[0]),(1,'warmPair',names[1]),(2,'near245','HAT near-full / contiguous'),(2,'scatter','HAT near-full / scattered'),(3,'pair',names[3])]:
 q=D['W8',s]
 if i==0:n=q['first5'];v=q['firstsvc5']/n;u=q['firstsum5']/n+q['acc5']/q['req5']
 elif i==3:n=q['norm6'];v=q['normsvc']/n;u=sum(f)/n
 else:n=q['req5'];v=q['done5']/n;u=q['before5']/n
 compare(i,'硬件事件诊断，非C净耗时',s,[None,v,None,u]);ev.append([label,str(n),f'{v:.5f}',f'{u:.5f}',str(paper[i][1]),str(paper[i][3])])
render('D9_events',ev,['D9   |   W8   |   Event diagnostics only. Service includes both request and finish edges.','Sec. stalls = request to pool selection or free match, excluding the end edge. Paper columns are references.'],[850,250,360,360,330,380],['(ops)']+['(cyc/op)']*4)
save('compare.csv',comp);save('pairs.csv',[['case','BASE','W8','Extra','CSR']]+[[s]+C(s) for s in ['pair','warmPair','near245','scatter']])
print(len(audit),ev)
