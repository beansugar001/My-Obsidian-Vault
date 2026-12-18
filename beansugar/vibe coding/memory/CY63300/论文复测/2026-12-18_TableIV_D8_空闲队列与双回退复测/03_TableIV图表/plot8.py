from PIL import Image,ImageDraw,ImageFont
from pathlib import Path as P
import csv,re,zipfile,statistics,os
os.chdir(P(__file__).parent)
a=P('../02_验收')
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
t=read(a/'Icarus/D7_control_primary.csv')
q=[v for v in read(a/'Icarus/Table_IV_D8.csv') if v['mode']=='F8' and v['layout']=='near245' and v['scope']!='C']
with zipfile.ZipFile(next(a.glob('tested8i/*.zip'))) as z:h=list(csv.DictReader(z.read('results/icarus/AUDIT/historical_only.csv').decode('utf-8-sig').splitlines()))
b=read(a/'十万次同口径配对.csv')
assert len(q)==10 and len(h)==5
for mix in (True,False):
 name='Table_IV_D8' if mix else 'Table_IV_D8_37'
 im=Image.new('RGB',(2374,2020),'#ccddc0');g=ImageDraw.Draw(im)
 def txt(x,y,s,size=78,font='times.ttf',ink='black'):
  ft=ImageFont.truetype('C:/Windows/Fonts/'+font,size)
  g.text((x,y),s,font=ft,fill=ink,anchor='lm' if x==93 else 'mm')
 txt(1187,78,'TABLE IV',81)
 txt(1187,175,'INSTRUCTION-LEVEL LATENCY UNDER DIFFERENT METADATA',69)
 txt(1187,269,'CONDITIONS',69)
 txt(1187,356,'D8-F8   /   Free FIFO + 8-way fallback   /   '+('Cross-version summary' if mix else 'Icarus audit, N = 37'),47,'timesi.ttf')
 for y in (402,612,1638):g.line((93,y,2340,y),fill='black',width=5)
 txt(93,451,'Operation / Scenario')
 cols=['BASE','SEHTAG','Extra','Sec. stalls']
 xs=[1145,1485,1820,2164]
 for x,k in zip(xs,cols):txt(x,451,k);txt(x,552,'(cyc/op)',76)
 with open(name+'.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['场景','来源','指标','观测','论文','数值差%'])
  for i,v in enumerate(q,1):
   assert int(v['line'])==i
   r=[v[k] for k in ['BASE','SEHTAG','Extra','Sec_stalls']]
   source='D8 F8 Icarus '+v['scope']+' N='+v['N']
   mark=''
   if i in (5,10):
    a1=[u for u in h if u['bench'].startswith('exp05' if i==5 else 'exp10')]
    assert len(set((u['t5_cyc_per_op'],u['t6_sec_per_op']) for u in a1))==1
    r=['N/A',a1[0]['t5_cyc_per_op'],'N/A',a1[0]['t6_sec_per_op']];mark=' *';source='历史 '+','.join(u['bench'] for u in a1)
   elif mix and i in (6,7):
    p=next(P('../..').glob('*TableIV_D7_分散*/02_制包验收/XSim_100000/SEHTAG'+('LDMetahit' if i==6 else 'LDpaper')+'_solo.log'))
    u=dict(re.findall(r'(\w+)=(\d+)',next(l for l in p.read_text(errors='ignore').splitlines() if l.startswith('D3 '))))
    assert int(u['n'])==100000 and u['ok']=='1'
    r=['N/A',int(u['net'])/100000,'N/A',int(u['stalls'])/100000];mark=' †';source='D7 XSim '+p.name
   elif mix and i in (8,9):
    ab=[u for u in b if u['mode']=='F8' and u['scene'] in (['LWhit','SWhit'] if i==8 else ['LWpaper','SWpaper'])]
    assert len(ab)==2
    r=[statistics.mean(float(u[k]) for u in ab) for k in ['BASE','SEHTAG','Extra','CSR']];source='D8 F8 XSim solo 100000 each'
   y=658+102*(i-1)
   txt(93,y,v['scenario']+mark,77)
   for x,k,u in zip(xs,cols,r):
    ref=t[i-1]['paper_'+k]
    if u=='N/A':txt(x,y,u);w.writerow([v['scenario'],source,k,u,ref,'']);continue
    err=100*(float(u)/float(ref)-1)
    txt(x,y,f'{float(u):.2f}',77,ink='#912e20' if abs(err)>15 else 'black')
    w.writerow([v['scenario'],source,k,u,ref,err])
 lines=['* 第 5、10 行为历史回归。'+('† 第 6、7 行为 D7。其余为 D8-F8。' if mix else '其余为 D8-F8 验收数据。')+'红字表示与论文数值相差超过 15%。','第 1–4 行为服务窗口对照，样本依次为 9、37、37、8。Extra 仅供诊断，Sec. stalls 为事件等待。','第 3 行为近满连续布局，空闲队列命中 37/37。队空且 253 项活跃时，八路回退单次为 39 拍。','第 6–9 行为'+(' XSim 展开指令对照，每项 10 万次。' if mix else ' Icarus 展开指令对照，每项 37 次。')+'读写等权平均，Sec. stalls 为冻结周期。','所有新测均为单轮。N/A 表示不适用。按未舍入数据计算偏差，跨口径差异不作为复现评级。']
 for j,l in enumerate(lines):txt(93,1694+j*68,l,41,'msyh.ttc')
 im.save(name+'.png',dpi=(300,300))
 if mix:im.resize((712,606)).save('preview.png')
