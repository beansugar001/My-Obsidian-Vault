import csv,re
from fractions import Fraction
from validators import p99_exact

def require(cond,msg):
    if not cond:
        raise ValueError(msg)

def diff(value,ref):
    d=Fraction(value)/Fraction(str(ref))-1
    return round(float(100*d),6),abs(d)*20<=1

def bench(res,t,txt,folder,diag):
    v=res['details']['vals']
    require(v['M12']==t['park'] and v['M11']==4 and v['M9']==v['M10']==1,'boot or park')
    require(txt.count('BENCH_END ')==1,'multiple completions')
    ram=(folder/'ram.txt').read_text().splitlines()
    require(len(ram)==16384,'RAM size')
    for prefix,base in [('M',15360),('E',15424)]:
        for k in range(16):
            require(int(ram[base+k],16)==v[prefix+str(k)],'RAM vs log')
    units=v['M2']*v['M3']
    from reference import verify_crc32_ref,verify_adpcm_ref
    def compare(offset,values):
        require([int(z,16) for z in ram[offset:offset+len(values)]]==values,'RAM reference mismatch at word '+str(offset))
    if t['ref']=='FW11':
        for offset,buf in zip([256,4352,5376],verify_adpcm_ref()):
            compare(offset,buf)
    if t['ref']=='FW01':
        compare(1024,[((i*0x04030201)&0xffffffff)^0xa55a1234 for i in range(8192)])
        require(verify_crc32_ref(v['M3'])['final_crc_u32']==v['M5'],'reference CRC')
    if t['ref']=='FW06':
        data=[]
        x=t.get("seed",0x12345678)
        for i in range(8192):
            x=(x*1664525+1013904223)&0xffffffff
            data.append(x)
        data[:16]=[0,0xffffffff,1,0x80000000,0x10000,0x55555555,0xaaaaaaaa,0x33333333,0xcccccccc,0x0f0f0f0f,0xf0f0f0f0,0x00ff00ff,0x01010101,0x11111111,0x7fffffff,0xdeadbeef]
        compare(4096,data)
        require(sum(bin(x).count('1') for x in data)*v['M3']==v['M5'],'reference sum')
    res['details']['pc_reference']='PASS'
    ops=re.findall(r'^R6_OPS count=(\d+)',txt,re.M)
    require(ops==[str(units if t['pop'] else 0)],'custom op count '+str(ops))
    res['details']['ops']=int(ops[0])
    fields={'FW01':[3,8,13],'FW06':[3,7],'FW11':[3,9]}[t['ref']]
    for k in fields:
        require(v['E'+str(k)]==(v['E'+str(k-1)]-v['E'+str(k-2)])%2**32>0,'cycle endpoints')
    require(v['M8']==v['E3'] and v['M6']==v['E1'] and v['M7']==v['E2'],'primary timer')
    for it in res['details']['items']:
        require(units==it['units'],'workload')
        rate=Fraction((16000 if it['item'] in (13,14) else 16)*units,it['cycles'])
        pc=Fraction(re.match(r'[\d.]+',it['paper_perf'])[0])
        pd,ok=diff(rate,pc)
        cd,cok=diff(Fraction(it['cycles'],units),it['paper_cyc'])
        it.update(scope='DIAG' if diag else 'FULL',diff_pct=cd,rate_diff_pct=pd,rate_in5=ok,cycle_in5=cok,both_in5=cok and ok,ops=int(ops[0]))
    res['within_5pct']=None if diag else all(x['both_in5'] for x in res['details']['items'])
    res['note']=('diagnostic only' if diag else 'full')+' '+str([(i['item'],i['cyc_per_unit'],i['perf_16mhz']) for i in res['details']['items']])

def timing(res,t,txt,folder,n,diag):
    columns={k:[] for k in ('t4','read_ex','N7_READ','t5_body','t6_resume')}
    reads=re.findall(r'^R6_READ_EX id=(\d+) cyc=(\d+)',txt,re.M)
    require(len(reads)==n,'read events')
    columns['N7_READ']=[int(x) for x in re.findall(r'^N7_READ id=\d+ delta=(\d+)',txt,re.M)]
    prev=None
    old=0
    with (folder/'irq.csv').open(encoding='ascii') as f:
        for j,row in enumerate(csv.DictReader(f)):
            seq=[int(row[k]) for k in ['t0','t1','t2','t3','t4','t5_exec','t5_body','t6_mret','t6_resume']]
            t0=seq[0]
            require(seq==sorted(seq) and (prev is None or t0-prev==t['period']),'IRQ timing '+str(seq))
            prev=t0
            require(seq[-1]-t0<t['period'],'deadline')
            rid,x=map(int,reads[j])
            require(rid==j+1 and seq[4]<x<seq[6],'read PC')
            old+=int(x-t0>=120)
            columns['read_ex'].append(x-t0)
            for k in ['t4','t5_body','t6_resume']:columns[k].append(int(row[k])-t0)
    metrics=[]
    for key,vals in columns.items():
        require(len(vals)==n,'sample count')
        row=dict(marker=key,n=n,p99=p99_exact(vals),maximum=max(vals),minimum=min(vals),scope='DIAG' if diag else 'FULL')
        if key=='N7_READ':
            d,a=diff(row['p99'],t['paper_p99'])
            m,b=diff(row['maximum'],t['paper_max'])
            row.update(p99_diff_pct=d,max_diff_pct=m,within_p99=a,within_max=b)
            res['within_5pct']=None if diag else a and b
        metrics.append(row)
    res['details'].update(timing=metrics,legacy_120=old)
    res['note']=('diagnostic only' if diag else 'full')+' '+str([(x['marker'],x['p99']) for x in metrics])
