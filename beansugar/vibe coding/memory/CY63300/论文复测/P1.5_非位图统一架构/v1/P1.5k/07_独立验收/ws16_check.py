"""K06 WS16 trace replay. An independent software calculation, no hardware execution."""
import csv
from pathlib import Path
def replay(n,freeze):
    order=[]
    hits=0
    def access(x,refill=True):
        hit=x in order
        if hit:order.remove(x)
        elif len(order)==n:
            idx=next((i for i,o in enumerate(order) if o>=2),0)
            if x>=2 and freeze and refill:
                order[idx]=x
                return 0
            order.pop(idx)
        order.append(x)
        return int(hit)
    for i in range(16):
        access(i,False)
        access(i)
    for count in (2000,100000):
        hits=0
        for i in range(count):
            x=(i//2)%2 if not i%2 else 2+(i//2)%14
            hits+=access(x)
    return hits
results=[]
for c,h in [(4,53571),(8,67855),(16,100000)]:
    results.append(dict(mc=c,observed=h,keep_age=replay(c,True),update_age=replay(c,False)))
print(results)
with Path(__file__).with_name('ws16_replay.csv').open('w',newline='')as f:
    w=csv.DictWriter(f,fieldnames=results[0]);w.writeheader();w.writerows(results)
