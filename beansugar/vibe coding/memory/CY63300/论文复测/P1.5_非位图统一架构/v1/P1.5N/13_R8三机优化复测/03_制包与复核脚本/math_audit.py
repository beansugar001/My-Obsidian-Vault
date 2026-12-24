from fractions import Fraction
from reference_math import checkpoints

def bench(r,t,txt,folder,diag):
    def check(condition,reason):
        if not condition:
            raise ValueError(reason)
    m=r['details']['vals']
    ram=(folder/'ram.txt').read_text().splitlines()
    check(len(ram)==16384 and txt.count('BENCH_END ')==1,'RAM or end')
    for tag,off in [('M',15360),('E',15424)]:
        check(all(int(ram[off+i],16)==m[tag+str(i)] for i in range(16)),'RAM vs log')
    rounds,groups=(1,1000) if diag else (20,10000)
    trace=checkpoints(t['id'],groups,rounds)
    check(m['M2']==trace[-1] and m['M4']==rounds and m['M6']==groups,'scale')
    total=0
    for i,ref in enumerate(trace):
        base=0xd000//4+i*3
        start,end,h=[int(x,16) for x in ram[base:base+3]]
        check(h==ref and end>start,'round '+str(i+1))
        total+=end-start
    check(total==m['M3'],'cycle total')
    it=r['details']['items'][0]
    units=groups*10*rounds
    check(it['units']==units and it['cycles']==total,'wrong workload')
    dc=Fraction(total,units*120)-1
    dr=Fraction(16000*units,133*total)-1
    hit=max(abs(dc),abs(dr))*20<=1
    it.update(scope='DIAG' if diag else 'FULL',diff_pct=round(float(dc)*100,6),
              rate_diff_pct=round(float(dr)*100,6),both_in5=None if diag else hit)
    r.update(within_5pct=it['both_in5'],note='verified rounds '+str(rounds))
    r['details']['pc_reference']='PASS'
