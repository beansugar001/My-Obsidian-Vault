import csv,io,json,re,sys
from fractions import Fraction
from pathlib import Path
from check_return_b import load_zip, sha, rows

def audit(sent,returned):
    assert __debug__
    assert sha(sent.read_bytes())=='9e0e6f3bb97457458e11c6fb3c89b1c81d782d8bea411dbe231442d52bcc8257'
    src=load_zip(sent,'R6A')
    r=load_zip(returned,returned.stem)
    assert src['SHA256SUMS.txt']==r['inputs.txt']
    assert src['config/server.json']==r['server.json']
    tasks=json.loads(src['config/tasks.json'])['tasks']
    assert tasks==json.loads(r['tasks.json'])
    summary=json.loads(r['summary.json'])
    assert summary['package']=='R6A' and summary['status']=='FULL_DONE' and not summary['error']
    assert summary['input_sha256']==sha(r['inputs.txt'])
    assert len(summary['rows'])==4 and all(x['status']=='PASS' for x in summary['rows'])
    print('return',sha(returned.read_bytes()),len(r),'entries verified')
    table=io.StringIO()
    w=csv.writer(table)
    w.writerow(['stage','variant','rounds','words','ops','sum','start','end','cycles','lut8_cycles','cyc_per_word','Mword_s','cost_delta_pct','rate_delta_pct'])
    for phase,n in [('smoke',1),('formal',1200)]:
        state=json.loads(r['work/'+phase+'/state.json'])
        assert state['inputs']==summary['input_sha256']
        units=8192*n
        stats=[]
        for task in tasks:
            k=task['id']
            rec=state['tasks'][k]
            spec=dict(task,**task['diagnostic']) if n==1 else task
            assert rec['status']=='PASS' and rec['func_pass']
            for f,h in rec['evidence'].items():
                if not f.endswith('.wdb'):
                    assert sha(r[f'work/{phase}/'+f])==h, f
            def read(name):
                return r[f'work/{phase}/runs/{k}/'+name].decode()
            log=read('run.txt')
            assert log.count('BENCH_END ')==1 and 'xsim v2025.1' in log and '$finish called' in log
            assert not re.search('^(ERROR:|Fatal:|ABORT:|SIM_FAIL|SIM_TIMEOUT)',log+read('compile.txt')+read('elab.txt'),re.M)
            args=re.findall(r'-testplusarg\s+(\S+)',log)
            assert args==re.findall(r'-testplusarg\s+(\S+)',read('go.f'))
            assert args[0].endswith('/images/'+spec['img']+'.hex') and args[1:]==['PARK=3f4','BOOT=0']
            assert ('R6_POP=1' in read('x.f'))==(k=='BF') and 'BASE_MODE' in read('x.f')
            v={x:int(y,16) for x,y in re.findall(r'([ME]\d+)=(\w{8})',log)}
            assert v==rec['details']['vals'] and all(v[x]==y for x,y in spec['check'].items())
            assert v['M12']==1012 and v['M9']==v['M10']==1 and v['M11']==4
            ram=read('ram.txt').splitlines()
            assert len(ram)==16384
            for label,off in [('M',15360),('E',15424)]:
                assert all(int(ram[off+i],16)==v[label+str(i)] for i in range(16))
            inputs=[int(x,16) for x in ram[4096:12288]]
            first=[0,0xffffffff,1,0x80000000,0x10000,0x55555555,0xaaaaaaaa,0x33333333,0xcccccccc,0xf0f0f0f,0xf0f0f0f0,0xff00ff,0x1010101,0x11111111,0x7fffffff,0xdeadbeef]
            x=0x12345678
            for i,a in enumerate(inputs):
                x=(1664525*x+1013904223)&0xffffffff
                assert a==(first[i] if i<16 else x)
            total=sum(x.bit_count() for x in inputs)*n
            assert total==v['M5']==v['E0']==v['E4'] and v['E8']==0
            assert v['M8']==v['E3']==v['E2']-v['E1']==v['M7']-v['M6']
            assert v['E7']==v['E6']-v['E5']>0
            ops=units if k=='BF' else 0
            assert re.findall('R6_OPS count=([0-9]+)',log)==[str(ops)]
            unit=Fraction(v['M8'],units)
            rate=16/unit
            dc=100*(unit/7-1)
            dr=100*(rate/Fraction('2.29')-1)
            item,=[x for x in rows(r['metrics.csv']) if x['task']==k and x['scope']==('FULL' if n>1 else 'DIAG')]
            assert int(item['cycles'])==v['M8'] and int(item['units'])==units and int(item['ops'])==ops
            assert float(item['diff_pct'])==round(float(dc),6) and float(item['rate_diff_pct'])==round(float(dr),6)
            assert item['both_in5']==str(max(abs(dc),abs(dr))<=5)
            w.writerow([phase,k,n,units,ops,total,v['M6'],v['M7'],v['M8'],v['E7'],float(unit),float(rate),float(dc),float(dr)])
            stats.append((v['M8'],v['E7']))
        assert stats[0][1]==stats[1][1]
        assert stats[0][0]-stats[1][0]==10*units
    print(table.getvalue())
    return table.getvalue()

if __name__=='__main__':
    audit(*map(Path,sys.argv[1:]))
