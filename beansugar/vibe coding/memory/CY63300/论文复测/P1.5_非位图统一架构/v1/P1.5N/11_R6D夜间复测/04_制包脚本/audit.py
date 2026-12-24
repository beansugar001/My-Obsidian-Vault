import re,struct,csv,io
from fractions import Fraction
from pathlib import Path
ref=Path(__file__).resolve().parents[1]/'table08/reference'
def check(ok,why):
    if not ok:raise ValueError(why)
def fnv(buf):
    x=2166136261
    for v in buf:x=((x^v)*16777619)&0xffffffff
    return x
def bench(r,t,txt,folder,diag,replay=False):
    v=r['details']['vals']
    check(v['M12']==t['park'] and v['M9']==v['M10']==1 and v['M11']==3 and v['M8']==(v['M7']-v['M6'])%2**32 and txt.count("BENCH_END ")==1,'mailbox')
    lines=(folder/'ram.txt').read_text().splitlines()
    check(len(lines)==16384,'RAM size')
    for label,base in (('M',15360),('E',15424)):
        check(all(v[label+str(i)]==int(lines[base+i],16) for i in range(16)),'mailbox RAM')
    gsm=t['ref']=='FW12'
    if gsm:
        vec=[(ref/('lib22_50f_'+x+'.bin')).read_bytes() for x in ('enc_gsm','dec_pcm')]
        counts=(33,320)
        gold=[[fnv(a[i:i+k]) for i in range(0,len(a),k)] for a,k in zip(vec,counts)]
        stride=800; index=0x9000//4; frames=v['M2']
    else:
        raw=(ref/'fft.bin').read_bytes()
        vec=[raw[:4096],raw[4096:]]
        gold=[[(fnv(a[:2048])^(fnv(a[2048:])<<1))&0xffffffff] for a in vec]
        stride=500;index=0x6000//4;frames=1
    rows=[]
    for j,it in enumerate(r['details']['items']):
        raw=vec[j][:frames*counts[j]] if gsm else vec[j]
        start=4096+j*1024
        got=b''.join(struct.pack('<I',int(x,16)) for x in lines[start:start+(len(raw)+3)//4])
        check(raw==got[:len(raw)],'output bytes '+str(j))
        n=it['units']
        check(n==v['M3']*frames,'workload')
        total=0
        for k in range(n):
            off=index+j*stride+2*k
            dt,h=int(lines[off],16),int(lines[off+1],16)
            check(dt>0 and h==gold[j][k%frames],'trace '+str((j,k)))
            total+=dt
            rows.append([t['id'],it['item'],1+k//frames,1+k%frames,dt,hex(h)])
        check(total==it['cycles'],'timer total')
        d=Fraction(total,n)/Fraction(str(it['paper_cyc']))-1
        rate=Fraction(16000000*n,total)
        q=rate/Fraction(re.match(r'[\d.]+',it['paper_perf'])[0])-1
        it.update(scope='DIAG' if diag else 'FULL',cycle_diff_pct=round(float(d*100),6),rate_diff_pct=round(float(q*100),6),both_in5=None if diag else max(abs(d),abs(q))*20<=1)
    buf=io.StringIO(newline='')
    w=csv.writer(buf)
    w.writerow(['variant','item','round','frame','cycles','fnv'])
    w.writerows(rows)
    trace=folder/'per_call.csv'
    if replay:
        check(trace.read_bytes()==buf.getvalue().encode(),'per-call CSV')
    else:
        trace.write_bytes(buf.getvalue().encode())
    r['within_5pct']=None if diag else all(i['both_in5'] for i in r['details']['items'])
    r['note']=str([(i['item'],i['cyc_per_unit'],i['perf_16mhz']) for i in r['details']['items']])
