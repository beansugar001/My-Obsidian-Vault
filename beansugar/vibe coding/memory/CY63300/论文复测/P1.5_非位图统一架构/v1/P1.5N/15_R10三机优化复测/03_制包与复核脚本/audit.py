"""Independent input reconstruction and functional/timing checks."""
import struct,math,functools
from fractions import Fraction as F
def check(test,msg):
    if not test:raise ValueError(msg)
def public_keys():
    keys=[]
    for r in range(4):
        off=256 if r else 0
        for b in [0xc0a80000+max(0,2*r-1)*256,0x0a010000+r*65536+off,0xac100000+r*65536+off,0x64010100+r*65536]:
            keys.extend([b+1,b+2])
            keys.extend([b+101,b+102] if r==0 and b in [0xc0a80000,0xac100000] else [b+259,b+260])
    return keys
@functools.lru_cache(None)
def inputs(k,diag):
    if k[0]=='Q':
        a=sorted(((i*0x9e3779b9)^(i*0x85ebca6b))&0xffffffff for i in range(4096))
        n=1 if diag else 5
        return n,[4096]*n,a*n,struct.pack('<4096I',*a)
    if k[0]=='D':
        # Independent Floyd-Warshall, not the firmware queue implementation.
        d=[[0 if i==j else 9999 if (i+j)%7==0 else (i*31+j*17)%50+1 for j in range(64)] for i in range(64)]
        for v in range(64):
            for i in range(64):
                if d[i][v]<9999:
                    for j in range(64):d[i][j]=min(d[i][j],d[i][v]+d[v][j])
        a=[d[i][i+32] for i in range(20)]
        n=1 if diag else 25
        return n,[20]*n,a*n,struct.pack('<'+'I'*20*n,*(a*n))
    # The 64 addresses from the public workload, grouped by network prefix.
    keys=public_keys()
    table={addr>>8:j+1 for j,addr in enumerate(keys)}
    a=[table[addr>>8] for addr in keys]
    n=64 if diag else 3200 if k=='P0' else 50000
    result=(a*math.ceil(n/64))[:n]
    return n,[min(64,n-i) for i in range(0,n,64)],result,bytes(result)
def verify(k,diag,ram):
    n,counts,a,expected=inputs(k,diag)
    check(len(ram)==65536 and ram[:len(expected)]==expected,'wrong output bytes')
    m=struct.unpack_from('<16I',ram,0xf000)
    check(m[4:8]==(len(counts),1,n,int(k[1])),'scale/self check')
    h=2166136261;idx=0;total=0
    if k[0]=='P':
        check(ram[0xe000:0xe100]==struct.pack('<64I',*public_keys()),'Patricia input mismatch')
        if k in ('P4','P5','P6','P7','P8','P9'):check(m[10]==64+len({x>>8 for x in public_keys()})-1,'wrong node count')
        for x in a:h=((h^x)*16777619)&0xffffffff
        start,end=m[8:10]
        check(end>start,'timer P')
        total=end-start
    else:
        prev=0
        for i,count in enumerate(counts):
            for x in a[idx:idx+count]:h=((h^x)*16777619)&0xffffffff
            idx+=count
            start,end,sig=struct.unpack_from('<3I',ram,0xe000+12*i)
            check(end>start>=prev and sig==h,'trace '+str(i))
            total+=end-start;prev=end
    check(h==m[2] and total==m[3],'checksum/timer')
    return total
def bench(r,t,txt,folder,diag):
    ram=b''.join(struct.pack('<I',int(s,16)) for s in (folder/'ram.txt').read_text().splitlines())
    check(txt.count('BENCH_END ')==1,'termination')
    for tag,off in [('M',0xf000),('E',0xf100)]:
        check(all(r['details']['vals'][tag+str(i)]==x for i,x in enumerate(struct.unpack_from('<16I',ram,off))),'mailbox')
    k=t['id'];total=verify(k,diag,ram)
    item=r['details']['items'][0]
    units=inputs(k,diag)[0]
    check(item['units']==units and item['cycles']==total,'invalid denominator')
    cyc=F(total,units);num=item['item']
    dc=cyc/{9:6400000,17:950000,18:600}[num]-1
    speed={9:cyc/16000000,17:cyc/16000,18:16000/cyc}[num]
    dr=speed/{9:F('0.40'),17:59,18:F('26.7')}[num]-1
    hit=None if diag or k in ('P0','P3') else max(abs(dc),abs(dr))<=F(1,20)
    item.update(scope='DIAG' if diag else 'FULL',diff_pct=round(float(dc)*100,6),rate_diff_pct=round(float(dr)*100,6),
                both_in5=hit,within_5pct=None if hit is None else abs(dc)<=F(1,20),perf_16mhz=round(float(speed),8),
                measurement='public_3200_control' if k=='P0' else 'lookup_only' if k=='P3' else 'batch20' if num==17 else 'kernel')
    r.update(within_5pct=hit,note='Verified '+k+' '+str(units)+' '+item['measurement'])
    r['details']['pc_reference']='PASS'
