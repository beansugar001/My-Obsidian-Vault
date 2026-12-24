"""Fixed input and independent exhaustive reference for full-text matches."""
from fractions import Fraction
import struct
PATTERN=b'Sphinx of black quartz judge my '
def reference():
    x=0x13572468
    buf=bytearray()
    for _ in range(32768):
        x=(1664525*x+1013904223)&0xffffffff
        buf.append(32+(x>>24)%95)
    for i in range(1024,len(buf)-31,2048):buf[i:i+32]=PATTERN
    pos=[i for i in range(len(buf)-31) if buf.startswith(PATTERN,i)]
    assert len(pos)==16
    h=0
    for a in pos:h=((h<<5)^(h>>27)^(a+1))&0xffffffff
    return buf,pos,h

def comparisons(text,skip):
    steps={v:31-i for i,v in enumerate(PATTERN[:-1])}
    pos=cost=0
    while pos<=len(text)-32:
        for i in range(31,-1,-1):
            cost+=1
            if text[pos+i]!=PATTERN[i]:
                pos+=steps.get(text[pos+31],32) if skip else 1
                break
        else:pos+=1
    return cost

def bench(r,t,txt,folder,diag):
    def need(ok,why):
        if not ok:raise ValueError(why)
    m=r['details']['vals']
    ram=[int(line,16) for line in (folder/'ram.txt').read_text().splitlines()]
    need(len(ram)==16384 and txt.count('BENCH_END ')==1,'completion')
    for tag,offset in [('M',15360),('E',15424)]:
        need(all(ram[offset+j]==m[tag+str(j)] for j in range(16)),'mailboxes')
    data,positions,h=reference()
    repeat=1 if diag else 250
    need(bytes(ram[320:352])==PATTERN and struct.pack('<8192I',*ram[1024:9216])==data,'text')
    expected=positions*repeat
    need(ram[9216:9216+len(expected)]==expected,'match sequence')
    need(m['E3']==comparisons(data,t['id']=='S0') and m['E1']==len(expected) and m['M5']==h,'comparisons or results')
    need(m['M7']-m['M6']==m['M8']==m['E6']>0 and m['M4']==repeat and m['M12']==t['park'],'timer')
    item=r['details']['items'][0]
    need(item['units']==32768*repeat and item['cycles']==m['M8'],'scale')
    cycles=Fraction(m['M8'],item['units'])
    dc=cycles/10-1
    dr=10/cycles-1
    item.update(scope='DIAG' if diag else 'FULL',diff_pct=round(float(dc)*100,6),
        rate_diff_pct=round(float(dr)*100,6),both_in5=None if diag else max(abs(dc),abs(dr))*20<=1,
        comparisons_per_round=m['E3'],positions_checked=len(expected))
    r['within_5pct']=item['both_in5']
    r['note']='exact text, pattern and all '+str(len(expected))+' match positions verified'
    r['details']['pc_reference']='PASS'
