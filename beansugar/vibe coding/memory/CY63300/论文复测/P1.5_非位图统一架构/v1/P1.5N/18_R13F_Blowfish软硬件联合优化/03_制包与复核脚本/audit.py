from fractions import Fraction as F
from pathlib import Path
import re,struct
here=Path(__file__).resolve().parent
def check(ok,why):
    if not ok:raise ValueError(why)
def verify(k,diag,ram):
    n=1 if diag else 120
    exp=(here/'ref'/('cipher_'+str(n)+'.bin')).read_bytes()
    plain=struct.pack('<4096I',*[(0x13572468^(i*0x01020304))&0xffffffff for i in range(4096)])
    check(len(ram)==65536 and ram[0x1400:0x5400]==exp and ram[0x5400:0x9400]==plain,'full cipher/plain mismatch')
    m=struct.unpack_from('<16I',ram,0xf000)
    e=struct.unpack_from('<16I',ram,0xf100)
    check(m[2:5]==(16384,n,n) and e[0]>0 and e[1:3]==(1,n) and e[6]==n and e[14]==0,'scale/KAT')
    check(e[10:14]==struct.unpack('<4I',exp[:8]+exp[-8:]),'first/last block')
    check(m[6:9]==e[3:6] and e[3]<e[4]<e[7]<e[8] and e[4]-e[3]==e[5] and e[8]-e[7]==e[9],'timing')
    return e
def bench(r,t,txt,folder,diag):
    ram=struct.pack('<16384I',*(int(x,16) for x in (folder/'ram.txt').read_text().split()))
    check(txt.count('BENCH_END ')==1,'missing completion')
    for tag,off in [('M',0xf000),('E',0xf100)]:
        check(all(x==r['details']['vals'][tag+str(i)] for i,x in enumerate(struct.unpack_from('<16I',ram,off))),'mailbox')
    k=t['id'];n=1 if diag else 120
    e=verify(k,diag,ram)
    ops=n*2048*16*4*2 if t['idx'] else 0
    check(re.findall(r'^IDX4_OPS count=(\d+)',txt,re.M)==[str(ops)],'IDX4 instruction count')
    check(len(r['details']['items'])==2,'direction')
    flags=[]
    for it,idx,num,target,ref in zip(r['details']['items'],[5,9],[4,5],[40,42],[F(40,100),F(38,100)]):
        check(it['item']==num and it['units']==n*16384 and it['cycles']==e[idx],'wrong units or cycles')
        v=F(e[idx],16384*n);rate=16/v;dc=v/target-1;dr=rate/ref-1
        hit=None if diag else max(abs(dc),abs(dr))<=F(1,20)
        flags.append(hit)
        it.update(scope='DIAG' if diag else 'FULL',core='IDX4' if t['idx'] else 'RV32IM',
            direction='enc' if idx==5 else 'dec',start=e[idx-2],end=e[idx-1],key_setup=e[0],
            idx_ops_both=ops,rounds=n,blocks_per_pass=2048,cyc_per_unit=round(float(v),8),
            diff_pct=round(float(dc)*100,6),rate_diff_pct=round(float(dr)*100,6),perf_16mhz=round(float(rate),8),
            perf_unit='MB/s',within_5pct=None if diag else abs(dc)<=F(1,20),both_in5=hit)
    r.update(within_5pct=None if diag else all(flags),note='KAT + all cipher and plain words PASS')
    r['details']['pc_reference']='PASS'
