from pathlib import Path as P
import sys,math,json,csv,statistics as st
from PIL import Image,ImageDraw,ImageFont
import hashlib
def png(path,title,subtitle,head,body,foot):
 widths=[max(len(str(v[i])) for v in [head]+body) for i in range(len(head))]
 def font(sz,b=False):
  for filename in (['timesbd.ttf','DejaVuSerif-Bold.ttf'] if b else ['times.ttf','DejaVuSerif.ttf']):
   try:return ImageFont.truetype(filename,sz)
   except OSError:pass
  raise RuntimeError('font')
 def width(s,f):return f.getlength(str(s))
 F=font(41);B=font(39,True);T=font(48);N=font(31)
 widths=[max(width(head[i],B),max(width(row[i],F) for row in body))+58 for i in range(len(head))]
 w=int(max(sum(widths),width(subtitle,T),max(width(n,N) for n in foot),1440)+104)
 sc=(w-104)/sum(widths);widths=[x*sc for x in widths]
 im=Image.new('RGB',(w,252+len(body)*62+len(foot)*44),'#cdddbf');d=ImageDraw.Draw(im)
 def txt(x,y,s,f,a='mm'):d.text((x,y),str(s),fill='black',font=f,anchor=a)
 def rule(y):d.line((52,y,w-52,y),fill='black',width=3)
 txt(w/2,38,title,T);txt(w/2,99,subtitle,T);rule(146)
 for j,row in enumerate([head]+body):
  x=52
  for i,v in enumerate(row):
   txt(x+widths[i]/2 if i else x+10,180+62*j,v,B if j==0 else F,'mm' if i else 'lm')
   x+=widths[i]
 rule(211);rule(211+len(body)*62)
 for j,v in enumerate(foot):txt(52,246+len(body)*62+j*44,v,N,'lm')
 im.save(path,dpi=(300,300))
def main(root,out):
 out.mkdir(exist_ok=True);d=json.loads((root/'audit.json').read_text())
 comp=[]
 def diff(tab,case,col,p,x,unit,src):
  v=100*(x-p)/p if p else None
  comp.append([tab,case,col,p,round(x,7),unit,round(x-p,7),round(v,5) if p else '',src])
  return f'{v:+.2f}%' if p else f'{x-p:+.2f} pp'
 def make(t,sub,h,a,b,notes):
  for label,body in [('result',a),('difference',b)]:
   png(out/f'{t}_{label}.png','TABLE '+t+('  /  RELATIVE DIFFERENCE' if label=='difference' else ''),sub,h,body,notes if label=='result' else ['(XSim - paper) / paper.   pp = percentage points when the paper value is zero.','The functional columns in Table X are unchanged observations, not percentage differences.' if t=='X' else notes[0]])
 a=[];b=[]
 for j,(key,stage,paper) in enumerate([('A','Free A0-A7',[9.6,10,11]),('B','Free A8 (full)',[11.2,12,13]),('C','First halloc reuse',[8.4,9,10])]):
  data=d['X_fixed'][key];names=['avg','p99','maximum'];v=[data[k] for k in names]
  front=[stage,'8/8',['FIFO A0-A7','Release A0; A1-A8','Return A0; A1-A8'][j]]
  tail=[['8','1','1'][j],['8/8','1/1','1/1'][j],['UAF','UAF','GEN_MISMATCH'][j]]
  a.append(front+[f'{x:.2f}' for x in v]+tail);b.append(front+[diff('X',key,k,p,x,'cyc/op','03_TableX_D3/X_fixed/ops.csv') for k,p,x in zip(names,paper,v)]+tail)
 make('X','QUARANTINE SATURATION AND REUSE RESULTS',['Stage / Scenario','Queue','Policy / Result','Avg.','P99','Max','Attempts','Detected','Fault'],a,b,['V2 W4, 1,000 resets. CPU cycle counter from EX start through completion, inclusive.','Cycles per operation. Attempts and detections per round. No observed order or memory check failures.'])
 a=[];b=[]
 for cap,paper in [(64,[3.8,10,10.8,12.4,15.6]),(128,[4,10.1,11,13,17.8]),(256,[4.2,10.3,11.4,14,20.6]),(512,[4.5,10.7,12.2,15.8,24.9])]:
  names=['Lookup','50','75','90','99']
  v=[d[f'XII_lookup_{cap}']['service']]+[d[f'XII_random_{cap}'][n]['avg'] for n in names[1:]]
  a.append([cap]+[f'{x:.2f}' for x in v]);b.append([cap]+[diff('XII',cap,k,p,x,'cyc/op','04_TableXII/XII_'+('lookup' if k=='Lookup' else 'random')+f'_{cap}/ops.csv') for k,p,x in zip(names,paper,v)])
 make('XII','HAT LOOKUP AND ALLOCATION LATENCY',['HAT entries','Lookup','50%','75%','90%','99%'],a,b,['V2 W4. Lookup uses 64 objects. Allocation uses 1,000 random layout snapshots per cell.','EX service cycles. Reconstructed layouts, not the original author traces.'])
 a=[];b=[]
 for cap,paper in [(4,[(100,100),(0,72),(0,65),(0,60),(5.1,3.15)]),(8,[(100,100),(100,100),(0,84),(0,78),(5.1,2.58)]),(16,[(100,100),(100,100),(100,100),(0,89),(2.1,2.10)])]:
  aa=[cap];bb=[cap]
  for i,ws in enumerate([4,8,16,32,'cycles']):
   labels=[];err=[]
   for ix,pol in enumerate([3,4]):
    key=f'MC_{cap}_{pol}' if i<4 else f'WS_{cap}_{pol}'
    x=d[key][str(ws)]['hit'] if i<4 else d[key]['window']
    labels.append(f'{x:.2f}');err.append(diff('XIV',cap,str(ws)+'ab'[ix],paper[i][ix],x,'%' if i<4 else 'cyc/access','05_TableXIV/'+key+('/mc.csv' if i<4 else '/ws.csv')))
   aa.append(' / '.join(labels));bb.append(' / '.join(err))
  a.append(aa);b.append(bb)
 make('XIV','METACACHE HIT RATES AND ACCESS LATENCY',['MC entries','WS4','WS8','WS16','WS32','Cycles @ WS16'],a,b,['a / b = ordinary LRU + round robin / tag-aware LRU + deterministic hotspots.','Hit rate (%) from cache RTL. WS16 CPU window includes load, accumulation and loop control.','32 B per object. 10,000 warm-up accesses, then 1,000,000 measured accesses per case.'])
 with (out/'comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['table','case','metric','paper','measured','unit','difference','relative_pct','source']);w.writerows(comp)
 (out/'comparison.json').write_text(json.dumps(comp,indent=2))
 for t in ['X','XII','XIV']:
  print(t,sum(x[7]!='' and abs(x[7])<=15 for x in comp if x[0]==t),sum(x[7]!='' for x in comp if x[0]==t))
if __name__=='__main__':main(P.cwd(),P('plots'))

