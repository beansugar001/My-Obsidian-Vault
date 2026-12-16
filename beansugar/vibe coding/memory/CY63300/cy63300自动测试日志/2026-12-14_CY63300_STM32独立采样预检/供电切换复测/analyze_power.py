from pathlib import Path
import re,csv,statistics,json,itertools
folder=Path(__file__).resolve().parent
log=(folder/'power.log').read_text(encoding='utf-8-sig')
data=[(m[1],*map(int,m.groups()[1:])) for m in re.finditer(r'([\d:.]+) OBS,(\d+),([01]),([01]),([01])',log)]
assert data
intervals=[b[1]-a[1] for a,b in zip(data,data[1:])]
res=dict(samples=len(data),duration_ms=data[-1][1]-data[0][1],max_gap=max(intervals),median_gap=statistics.median(intervals),start=data[0],end=data[-1],complete='OBS_DONE='+str(len(data)) in log and 'CONFIG_UNCHANGED' in log)
segments=[]
for i,pin in enumerate(('PA0','PB8','PB9'),2):
    run=[]
    for level,p in itertools.groupby(data,key=lambda r:r[i]):
        g=list(p)
        run.append([pin,level,g[0][0],g[-1][0],g[-1][1]-g[0][1],len(g)])
    segments.extend(run)
    res[pin]=dict(transitions=len(run)-1,low=sum(1 for r in data if not r[i]),longest_low_ms=max([r[4] for r in run if not r[1]]+[0]))
print(res)
print(segments[:10])
if res['complete']:
    for name,header,rows in [('segments','pin,level,start,last,span_ms,n',segments),('samples','local,ms,PA0,PB8,PB9',data)]:
        with (folder/('power_'+name+'.csv')).open('w',newline='') as f:
            w=csv.writer(f);w.writerow(header.split(','));w.writerows(rows)
    (folder/'power_result.json').write_text(json.dumps(res,indent=2))
