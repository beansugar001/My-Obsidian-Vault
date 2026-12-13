from go import *
import csv
rows=[]
for out in map(Path,sys.argv[1:]):
 for kind in ['wrapper','direct']:
  f=out/kind
  for d in range(9):
   mode='depth'+str(d)
   run(f,mode,1)
   raw=(f/mode/'raw.log').read_text().splitlines()
   assert sum(k.startswith('ISSUE,') for k in raw)==19 and any(k.startswith('HALT,0,') and k.endswith('8,000001ff,0000007b') for k in raw)
   parts=[k.split(',') for k in raw]
   pc=next(s[3] for s in parts if s[0]=='ISSUE' and s[4:6]==['2','20000800'])
   a={s[0]:s for s in parts if len(s)>3 and s[3]==pc}
   assert a['RET'][4:6]==['0','0'] and int(a['END'][9])==min(d+1,8)
   ticks={k:int(s[2]) for k,s in a.items()}
   rows.append([out.name,kind,d,pc,ticks['HAT']-ticks['ISSUE']+1,ticks['END']-ticks['START'],ticks['END']-ticks['START']+1,a['END'][10]])
for r in rows[:18]:assert r[1:]==rows[18+rows.index(r)][1:]
with (Path(sys.argv[1])/'depth.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow('run path depth pc T1 EX WB bitmap'.split());w.writerows(rows)

