from pathlib import Path
from fractions import Fraction
import json,sys,hashlib
full=Path(sys.argv[1])
folder=Path(sys.argv[2])
src=Path(sys.argv[3])
sys.path.insert(0,str(full/'engine/common'))
import validators,reference
for task in json.loads((full/'config/tasks.json').read_text(encoding="utf8"))['tasks']:
    if task['group'] not in ('A0','A1','C0'):continue
    tag='full_'+('adp_' if task['group'][0]=='A' else 'crc_')+task['group']
    fp=src/'04_XSim全量日志'/(tag+'_run.txt')
    log=fp.read_text(encoding='utf8')
    r=validators.validate_bench(log,task,False)
    assert r['status']=='PASS',r
    v=r['details']['vals']
    data=(folder/tag/'ram.txt').read_bytes()
    a=[int(x,16) for x in data.splitlines()]
    assert all(a[15360+i]==v[f'M{i}'] and a[15424+i]==v[f'E{i}'] for i in range(16))
    if task['group']=='C0':
        assert v['M5']==reference.verify_crc32_ref(250)['final_crc_u32']
        assert a[1024:9216]==[((i*0x04030201)&0xffffffff)^0xa55a1234 for i in range(8192)]
    else:
        for ix,buf in zip([256,4352,5376],reference.verify_adpcm_ref()):
            assert a[ix:ix+len(buf)]==buf
    print(tag,'RAM_OK',hashlib.sha256(data).hexdigest(),'LOG',hashlib.sha256(fp.read_bytes()).hexdigest())
    for it in r['details']['items']:
        c=Fraction(it['cycles'],it['units'])
        idx=it['item']
        rate=(16 if idx==1 else 16000)/c
        d1=c/Fraction(str(it['paper_cyc']))-1
        d2=rate/{1:2,13:356,14:381}[idx]-1
        print(idx,it['cycles'],it['units'],float(c),float(d1*100),float(rate),float(d2*100),max(abs(d1),abs(d2))*20<=1)
