from pathlib import Path
import json,struct
from fractions import Fraction as F
doc=json.loads(Path(__file__).with_name('corpus.json').read_text(encoding='utf8'))
src=doc['text'].encode('ascii')
word=doc['exact32'].encode('ascii')
text=(src*36)[:32768]
def require(test,why):
    if not test:raise ValueError(why)
def ref(key):
    if key=='S4':return [src.find(p.encode('ascii'))&65535 for p in doc['patterns']]
    if key=='S5':return [text.index(word)]
    return [i for i in range(len(text)-31) if text.startswith(word,i)]
def scale(key,diag):
    return 1 if diag else (200 if key=='S4' else 250)
def verify(k,diag,ram):
    require(len(ram)==65536 and ram[:32768]==text,'text mismatch')
    require(bytes(struct.unpack_from('<32I',ram,0xe000))==word,'word mismatch')
    row=ref(k)
    count=scale(k,diag)
    n=len(row)
    padded=row+([65535] if n&1 else [])
    raw=struct.pack('<%dH'%len(padded),*padded)*count
    require(ram[0x8000:0x8000+len(raw)]==raw,'offsets mismatch')
    sig=2166136261
    for x, in struct.iter_unpack('<I',raw):sig=((sig^x)*16777619)&0xffffffff
    m=struct.unpack_from('<16I',ram,0xf000)
    require(m[2]==sig and m[4:10]==(count,1,n*count,int(k[1:]),939,32),'status/scale')
    total=prev=0
    for j in range(count):
        a,b=struct.unpack_from('<II',ram,0xd000+j*8)
        require(prev<=a<b,'bad timestamps')
        total+=b-a;prev=b
    require(total==m[3],'round sum')
    return total
def bench(r,t,txt,folder,diag):
    ram=struct.pack('<16384I',*(int(x,16) for x in (folder/'ram.txt').read_text().splitlines()))
    require(txt.count('BENCH_END ')==1,'incomplete run')
    for tag,off in [('M',0xf000),('E',0xf100)]:
        require(all(x==r['details']['vals'][tag+str(i)] for i,x in enumerate(struct.unpack_from('<16I',ram,off))),'mailbox')
    k=t['id']
    total=verify(k,diag,ram)
    it=r['details']['items'][0]
    rounds=scale(k,diag)
    ctrl=k in ('S4','S5')
    units=rounds*(20 if k=='S4' else 1 if k=='S5' else 32768)
    require(it['cycles']==total and it['units']==units,'invalid units')
    cycles=F(total,units)
    dc=cycles/10-1;dr=10/cycles-1
    hit=None if ctrl or diag else max(abs(dc),abs(dr))*20<=1
    it.update(scope='DIAG' if diag else 'FULL',measurement='public_first' if k=='S4' else 'scaled_first' if ctrl else 'full_text',
      unit='cycles/search' if ctrl else 'cycles/byte',rounds=rounds,positions_checked=rounds*len(ref(k)),cyc_per_unit=round(float(cycles),8),
      diff_pct=None if ctrl else round(float(dc)*100,6),rate_diff_pct=None if ctrl else round(float(dr)*100,6),
      within_5pct=None if ctrl or diag else abs(dc)*20<=1,both_in5=hit,
      perf_16mhz=None if ctrl else round(float(16/cycles),8),perf_unit='' if ctrl else 'MB/s')
    if ctrl:it.update(paper_cyc=None,paper_perf='')
    r.update(within_5pct=hit,note='All '+str(rounds)+' rounds verified '+it['measurement'],metric_name=it['unit'],paper=it['paper_cyc'],diff_pct=it['diff_pct'])
    r['details']['pc_reference']='PASS'
