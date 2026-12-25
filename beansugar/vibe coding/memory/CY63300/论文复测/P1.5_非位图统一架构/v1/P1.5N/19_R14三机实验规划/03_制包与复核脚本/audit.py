"""Recompute metrics from simulator RAM, terminal evidence and frozen inputs."""
import json,struct,re
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
REF=ROOT/'ref'
def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def checksums(values):
    h=2166136261
    for v in values:
        h=((h^v)*16777619)&0xffffffff
    return h

def vector(seed,count):
    for _ in range(count):
        seed=(1664525*seed+1013904223)&0xffffffff
        yield seed

def check_search(key,n,ram,m):
    pattern=b'Sphinx of black quartz judge my '
    v,corpus=key.split('_')
    if corpus=='T2':
        original=json.loads((REF/'corpus.json').read_text('utf8'))['text'].encode('ascii')
        text=(original*36)[:32768]
    else:
        seed=0x13572468 if corpus=='T1' else 0x14c01225
        text=bytearray(32+(s>>24)%95 for s in vector(seed,32768))
        for pos in range(1024,32737,2048):
            text[pos:pos+32]=pattern
    require(ram[:32768]==text and bytes(struct.unpack_from('<32I',ram,0xe000))==pattern,'text/pattern')
    hits=[i for i in range(32737) if text.startswith(pattern,i)]
    padded=hits+([65535] if len(hits)%2 else [])
    expected=struct.pack('<%dH'%len(padded),*padded)*n
    actual=ram[32768:32768+len(expected)]
    require(actual==expected and checksums(x for x, in struct.iter_unpack('<I',actual))==m[2],'match offsets or digest')
    require(m[0]==0x52313108 and m[4:10]==(n,1,len(hits)*n,int(v[1:]),32768,32),'search scale')
    prev=m[10]
    counts=[]
    for i in range(n):
        a,b=struct.unpack_from('<II',ram,0xd000+i*8)
        require(prev<=a<b<=m[11],'per-round timing')
        counts.append(b-a)
        prev=b
    require(sum(counts)==m[3],'timing sum')
    return dict(positions=n*len(hits),minimum=min(counts),maximum=max(counts),outer=m[11]-m[10],outside=m[11]-m[10]-m[3])

def probe(task,ram):
    bf='R6_POP' in task['defs']
    idx='R13_IDX4' in task['defs']
    words=struct.unpack_from('<1028I',ram,4096)
    for i,actual in enumerate(words[:1024]):
        f,lane=divmod(i,8)
        expected=85
        if f==0 and lane==0 and bf:
            expected=0xfffffff1+bin(0x0123ff80).count('1')
        if f==1 and lane<4 and idx:
            expected=0xfffffff1+4*((0x0123ff80>>(lane*8))&255)
        require(actual==expected&0xffffffff,'decode combination '+str(i))
    val=(3 if bf else 1)*(5 if idx else 1)
    require(words[-4:]==(val,0,val,bin(val).count('1') if bf else val),'RAW/x0/flush/load')
    return 3*int(bf),6*int(idx),1028

def validate(task,stage,ram,run=None,passes=''):
    key=task['id']
    n=task[stage]['rounds']
    require(len(ram)==65536,'RAM length')
    m=struct.unpack_from('<16I',ram,0xf000)
    e=struct.unpack_from('<16I',ram,0xf100)
    pop=idx=0
    rows=[]
    def score(item,cycles,units,target,rate,**extra):
        require(cycles>0,'empty cycle count')
        value=Fraction(cycles,units)
        speed=16/value
        dc=value/target-1
        dr=speed/Fraction(rate)-1
        hit=max(abs(dc),abs(dr))*20<=1
        rows.append(dict(stage=stage,task=key,item=item,rounds=n,cycles=cycles,units=units,
                         unit='word' if item==7 else 'byte',unit_cycles=float(value),paper_cycles=target,
                         pct_cycles=float(dc*100),rate16=float(speed),paper_rate=rate,pct_rate=float(dr*100),
                         both_in5=('YES' if hit else 'NO') if stage=='formal' else 'DIAG',**extra))
    if key.startswith('DECODE'):
        pop,idx,seen=probe(task,ram)
    elif key.startswith('A'):
        direction=key[-1]
        magic=0x41455332 if direction=='E' else 0x41444532
        require(m[0]==m[15]==magic and m[2:5]==(16384,n,n) and m[7]-m[6]==m[8],'AES window')
        ref=(REF/(direction+str(n)+'.bin')).read_bytes()
        require(ram[0x4000:0x8000]==ref and m[5]==struct.unpack_from('<I',ref)[0],'AES final output')
        if run is not None:
            trace=[line.split() for line in passes.splitlines() if line.strip()]
            expect=(REF/(direction+'.txt')).read_text().splitlines()[:n]
            require(len(trace)==n,'pass count')
            prev=0
            for j,(fields,h) in enumerate(zip(trace,expect)):
                require(len(fields)==5 and int(fields[0])==j+1 and int(fields[1])>prev and fields[2].lower()==h,'pass digest '+str(j+1))
                prev=int(fields[1])
        if key.startswith('A2'):idx=n*1024*160
        item,target,rate=(2,24,'0.67') if direction=='E' else (3,26,'0.62')
        score(item,m[8],n*16384,target,rate,start=m[6],end=m[7])
    elif key.startswith('POP'):
        seed=0x14b01225 if key.endswith('_NEW') else 0x12345678
        data=list(vector(seed,8192))
        data[:16]=[0,0xffffffff,1,0x80000000,65536,0x55555555,0xaaaaaaaa,0x33333333,0xcccccccc,0xf0f0f0f,0xf0f0f0f0,0xff00ff,0x1010101,0x11111111,0x7fffffff,0xdeadbeef]
        require(struct.unpack_from('<8192I',ram,0x4000)==tuple(data),'bitcount inputs')
        total=sum(bin(x).count('1') for x in data)*n
        require(m[0]==m[15]==0x42434e32 and m[2:5]==(8192,n,n) and e[9]==n,'bitcount scale')
        require(m[5]==e[0]==e[4]==total and e[8]==0,'bitcount oracle')
        require(m[7]-m[6]==m[8] and e[1:4]==m[6:9],'bitcount counter')
        if '_BF' in key:pop=n*8192
        score(7,m[8],8192*n,7,'2.29',start=m[6],end=m[7],sum_bits=total)
    elif key.startswith('F_'):
        seed=0x14b01225 if key.endswith('_NEW') else 0x13572468
        ref=(REF/f'{seed}_{n}.bin').read_bytes()
        require(ram[0x1400:0x5400]==ref,'Blowfish ciphertext')
        require(all(v==(seed^(i*0x01020304))&0xffffffff for i,(v,) in enumerate(struct.iter_unpack('<I',ram[0x5400:0x9400]))),'Blowfish plaintext')
        require(m[0]==m[15]==e[15]==0x42463234 and e[1]==1 and e[14]==0 and e[0]>0,'Blowfish KAT')
        require(m[2:5]==(16384,n,n) and e[2]==e[6]==n and m[6:9]==e[3:6] and e[4]<e[7],'Blowfish scale')
        if 'B3' in key:idx=n*262144
        for i,item,target,rate in [(5,4,40,'0.40'),(9,5,42,'0.38')]:
            require(e[i-1]-e[i-2]==e[i],'direction timing')
            score(item,e[i],16384*n,target,rate,start=e[i-2],end=e[i-1],setup=e[0])
    else:
        score(8,m[3],32768*n,10,'1.6',**check_search(key,n,ram,m))
    if run is not None:
        require(run.count('BENCH_END ')==1 and not re.search(r'^(ERROR:|Fatal:|FATAL:|SIM_FAIL|ABORT:)',run,re.M|re.I),'incomplete simulation')
        require('ROM='+task[stage]['img']+'.hex ' in run and 'PARK=%x'%task[stage]['park'] in run,'wrong firmware or PC')
        markers=re.findall(r'M(\d+)=([0-9a-fA-F]{8}) E\1=([0-9a-fA-F]{8})',run)
        require(len(markers)==16 and all(int(i)==j and m[j]==int(a,16) and e[j]==int(b,16) for j,(i,a,b) in enumerate(markers)),'mailbox')
        lx=n*1024*160 if key.startswith(('A4','A5')) else 0
        if key.startswith('A'):require('LX_COUNT '+str(lx)+'\n' in run.replace('\r',''),'LX count')
        if not key.startswith('DECODE'):seen=pop+idx+lx
        require(f'EXT pop={pop} idx={idx} seen={seen}' in run,'extension counts')
        for r in rows:r.update(pop_ops=pop,idx_ops=idx,lx_ops=lx)
    return rows
