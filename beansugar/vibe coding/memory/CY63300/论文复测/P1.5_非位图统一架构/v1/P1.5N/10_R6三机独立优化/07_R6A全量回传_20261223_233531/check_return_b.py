"""Read-only audit of the paired Table VIII CRC32 return. Use the original ZIP files."""
import csv
import hashlib
import io
import json
import re
import struct
import sys
import zlib
from fractions import Fraction
from pathlib import Path
from zipfile import ZipFile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_zip(path, prefix):
    with ZipFile(path) as z:
        assert z.testzip() is None
        files = {k.removeprefix(prefix + '/'): z.read(k) for k in z.namelist()}
        assert len(files) == len(z.namelist())
    manifest = files['SHA256SUMS.txt'].decode().splitlines()
    assert len(manifest) == len(files)-1
    names = set()
    for line in manifest:
        checksum, name = line.split('  ', 1)
        assert sha(files[name]) == checksum, name
        names.add(name)
    assert names == set(files)-{'SHA256SUMS.txt'}
    return files


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))


def input_data():
    return b''.join(struct.pack('<I', ((i*0x04030201) & 0xffffffff) ^ 0xa55a1234)
                    for i in range(8192))


def validate_run(files, task, phase, record, metric, segments):
    key = task['id']
    diag = phase == 'smoke'
    spec = dict(task, **task['diagnostic']) if diag else task
    base = f'work/{phase}/runs/{key}/'
    assert record['status'] == 'PASS' and record['func_pass']
    for name, expected in record['evidence'].items():
        if name.endswith('.wdb'):
            continue
        assert sha(files[f'work/{phase}/'+name]) == expected, name
    def text(name):
        return files[base+name].decode('utf8')
    log = text('run.txt')
    assert log.count('BENCH_END ') == 1 and 'xsim v2025.2' in log
    assert 'R6_OPS count=0' in log and '$finish called' in log
    assert not re.search(r'^(ERROR:|Fatal:|SIM_FAIL|SIM_TIMEOUT|ABORT:)',log+text('compile.txt')+text('elab.txt'),re.M)
    assert 'Built simulation snapshot SNAP' in text('elab.txt')
    assert re.findall(r'-d\s+(\S+)',text('x.f')) == ['BASE_MODE']
    args = re.findall(r'-testplusarg\s+(\S+)',log)
    assert args == re.findall(r'-testplusarg\s+(\S+)',text('go.f'))
    assert len(args)==3 and args[0].endswith('/images/'+spec['img']+'.hex')
    assert args[1:]==['PARK=%x'%spec['park'],'BOOT=0'] and '-runall' in log
    v = {k:int(val,16) for k,val in re.findall(r'([ME]\d+)=([0-9a-fA-F]{8})',log)}
    assert len(v)==32 and record['details']['vals']==v
    assert all(v[k]==x for k,x in spec['check'].items())
    assert v['M12']==spec['park'] and v['M9']==v['M10']==1 and v['M11']==4
    ram = text('ram.txt').splitlines()
    assert len(ram)==16384
    for prefix,offset in [('M',15360),('E',15424)]:
        assert all(int(ram[offset+i],16)==v[prefix+str(i)] for i in range(16))
    block = b''.join(struct.pack('<I',int(x,16)) for x in ram[1024:9216])
    assert block==input_data()
    count=2 if diag else 250
    assert v['M2']==len(block)==32768 and v['M3']==v['M4']==count
    crc=0
    for _ in range(count):
        crc=zlib.crc32(block,crc)
    assert crc==v['M5']
    assert [v[f'M{i}'] for i in range(5,9)]==[v[f'E{i}'] for i in range(4)]
    n=count*len(block)
    for label,off in [('A1',0),('B',5),('A2',10)]:
        result,start,end,cycles,rounds=[v[f'E{i}'] for i in range(off,off+5)]
        assert result==crc and rounds==count
        assert (end-start)%2**32==cycles==v['M8']
        seg=[phase,key,label,n,rounds,start,end,cycles,f'0x{crc:08X}']
        segments.append(seg)
    unit=Fraction(v['M8'],n)
    rate=16/unit
    dc=100*(unit/8-1)
    dr=100*(rate/2-1)
    assert int(metric['cycles'])==v['M8'] and int(metric['units'])==n
    assert float(metric['diff_pct'])==round(float(dc),6)
    assert float(metric['rate_diff_pct'])==round(float(dr),6)
    assert metric['both_in5']==str(max(abs(dc),abs(dr))<=5)
    finish,stores,loads,mmio=map(int,re.search(r'BENCH_END cycles=(\d+) stores=(\d+) loads=(\d+) mmio=(\d+)',log).groups())
    assert finish>v['E12']
    print(phase,key,'cycles',v['M8'],'units',n,'crc',hex(crc),'cyc/B',float(unit),
          'MB/s',float(rate),'delta%',float(dc),float(dr),'end',finish,'loads',loads,'stores',stores)
    return v['M8'],finish,(stores,loads,mmio)


def verify(sent,returned,local):
    assert __debug__, 'run without -O'
    src=load_zip(sent,'R6B')
    assert sha(sent.read_bytes())=='6bc1ecff5e3364b48dcddb1e52a00018a026fb24fb9a615bf8fd687d01478035'
    received=load_zip(returned,returned.stem)
    print('Verified ZIP CRC and SHA256, entries',len(src),len(received))
    print('Return SHA256',sha(returned.read_bytes()))
    assert received['inputs.txt']==src['SHA256SUMS.txt']
    assert received['server.json']==src['config/server.json']
    tasks=json.loads(src['config/tasks.json'])['tasks']
    assert json.loads(received['tasks.json'])==tasks
    summary=json.loads(received['summary.json'])
    assert summary['status']=='FULL_DONE' and not summary['error'] and summary['package']=='R6B'
    assert summary['input_sha256']==sha(received['inputs.txt'])
    assert len(summary['rows'])==4 and all(r['status']=='PASS' for r in summary['rows'])
    metrics=rows(received['metrics.csv'])
    comparisons=rows(received['comparison.csv'])
    assert len(metrics)==4 and len(comparisons)==2
    segments=[]
    for phase,scope in [('smoke','DIAG'),('formal','FULL')]:
        state=json.loads(received[f'work/{phase}/state.json'])
        assert state['inputs']==summary['input_sha256']
        results={}
        for t in tasks:
            key=t['id']
            metric,=[m for m in metrics if m['task']==key and m['scope']==scope]
            results[key]=validate_run(received,t,phase,state['tasks'][key],metric,segments)
        a,b=results['C0'],results['C2']
        assert a[2]==b[2] and a[1]-b[1]==3*(a[0]-b[0])
        comparison,=[c for c in comparisons if c['阶段']==phase]
        assert int(comparison['原版总周期'])==a[0] and int(comparison['候选总周期'])==b[0]
        assert round(100*(a[0]-b[0])/a[0],6)==float(comparison['周期减少百分比'])
        print(phase,'saved',a[0]-b[0],'speed increase %',100*(a[0]/b[0]-1))
    if local:
        other=load_zip(local,local.stem)
        assert other['inputs.txt']==received['inputs.txt']
        for key in ['C0','C2']:
            name=f'work/smoke/runs/{key}/run.txt'
            assert 'xsim v2022.2' in other[name].decode()
            assert re.findall(rb'M\d+=\w+ E\d+=\w+',other[name])==re.findall(rb'M\d+=\w+ E\d+=\w+',received[name])
        print('2022.2 vs 2025.2 paired diagnostic M/E identical')
    return segments


if __name__=='__main__':
    verify(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]) if len(sys.argv)>3 else None)
