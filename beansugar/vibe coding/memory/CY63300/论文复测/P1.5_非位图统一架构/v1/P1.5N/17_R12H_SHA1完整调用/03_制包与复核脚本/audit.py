from fractions import Fraction as F
import struct,hashlib
def reference():
    data=b''.join(struct.pack('>I',((0x12345678+i*0x01020304)&0xffffffff)^0x55aa33cc) for i in range(1,8193))
    return data,hashlib.sha1(data).digest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def verify(k,diag,ram):
    msg,digest=reference()
    n=1 if diag else 70
    m=struct.unpack_from('<16I',ram,0xf000)
    need(m[2:5]==(32768,n,n),'scale')
    need(struct.unpack_from('<5I',ram,0xf100)==struct.unpack('>5I',digest),'digest mismatch')
    if k=='H0':
        expected=msg+b'\x80'+bytes(55)+struct.pack('>Q',len(msg)*8)
        need(ram[0x4000:0xc040]==b''.join(expected[j:j+4][::-1] for j in range(0,len(expected),4)),'historical message and tail')
        need(m[7]>m[6] and m[7]-m[6]==m[8],'batch counter')
        return (m[8],None,None,None)
    need(m[5]==int(k[1:]) and ram[0x4000:0xc000]==msg,'input or variant')
    prev=0
    init=update=final=0
    for r in range(n):
        a,b,c,d,raw=struct.unpack_from('<4I20s',ram,r*36)
        need(prev<=a<b<c<d and raw==digest,'round '+str(r)+' digest/counters')
        init+=b-a;update+=c-b;final+=d-c;prev=d
    need(m[8]==init+update+final,'total')
    return (m[8],init,update,final)
def bench(r,t,txt,folder,diag):
    ram=struct.pack('<16384I',*(int(x,16) for x in (folder/'ram.txt').read_text().splitlines()))
    need(txt.count('BENCH_END ')==1,'completion')
    for tag,off in [('M',0xf000),('E',0xf100)]:
        need(all(x==r['details']['vals'][tag+str(i)] for i,x in enumerate(struct.unpack_from('<16I',ram,off))),'mailbox')
    k=t['id']
    total,a,b,c=verify(k,diag,ram)
    it=r['details']['items'][0]
    n=1 if diag else 70
    need(it['cycles']==total and it['units']==32768*n,'denominator')
    val=F(total,32768*n)
    rate=16/val
    dc=val/48-1;dr=rate/F(33,100)-1
    hit=None if diag or k=='H0' else max(abs(dc),abs(dr))*20<=1
    it.update(scope='DIAG' if diag else 'FULL',measurement='historical_batch' if k=='H0' else 'full_call',
      unit='cycles/byte',rounds=n,init_cycles=a,update_cycles=b,final_cycles=c,digests_verified=1 if k=='H0' else n,
      cyc_per_unit=round(float(val),8),diff_pct=round(float(dc)*100,6),rate_diff_pct=round(float(dr)*100,6),
      within_5pct=None if diag or k=='H0' else abs(dc)*20<=1,both_in5=hit,
      perf_16mhz=round(float(rate),8),perf_unit='MB/s')
    r.update(within_5pct=hit,note='PASS '+it['measurement']+' SHA-1',metric_name=it['unit'],paper=48,diff_pct=it['diff_pct'])
    r['details']['pc_reference']='PASS'
