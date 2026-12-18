from pathlib import Path as P
import re,csv,statistics as st
out=P('2026-12-18_R7_R8_整核布线与关键路径复盘')
out.mkdir(exist_ok=True)
w=P('D:/Temp/CY_R78_review_1218')
dirs={'R7':P('V7/retry_route/SEHTAG_CORE-route'),'R8':P('D:/Temp/CY_R8_route_20261218B')}
def save(name,rows):
 with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
  c=csv.writer(f);c.writerows(rows)
def analyze():
 nets=[['rev','rank','seq','from','to','fanout','ns','net']]
 paths=[['rev','rank','source','destination','slack','data','logic','route','levels']]
 for m,d in dirs.items():
  for rank,s in enumerate((d/'paths.rpt').read_text().split('Slack (VIOLATED) :')[1:],1):
   head=s.split('Data Path Delay:')[1].splitlines()[0]
   data,logic,_,route,_=re.findall(r'\d+\.\d+',head)
   src,dst=[re.search(k+r':\s+(\S+)',s)[1] for k in ('Source','Destination')]
   paths.append([m,rank,src,dst,s.split('ns')[0].strip(),data,logic,route,re.search(r'Logic Levels:\s+(\d+)',s)[1]])
   lines=s.splitlines()
   seq=0;total=0
   for j,l in enumerate(lines):
    match=re.search(r'net \(fo=(\d+), routed\)\s+([\d.]+)\s+\S+\s+(\S+)',l)
    if not match:continue
    fo,ns,name=match.groups()
    seq+=1;total+=float(ns)
    nets.append([m,rank,seq,next((l.split()[0] for l in reversed(lines[:j]) if 'SLICE_X' in l),'NA'),next((l.split()[0] for l in lines[j+1:] if 'SLICE_X' in l),'NA'),fo,ns,name])
   if rank in [1,2,4]:print(m,rank,total,route,[(v[6],v[5],v[7].split('/')[-1]) for v in sorted(nets[-seq:],key=lambda v:-float(v[6]))[:5]])
 save('segments.csv',nets);save('paths.csv',paths)
if __name__=='__main__':analyze()

