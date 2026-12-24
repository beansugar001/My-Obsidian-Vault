"""Full-image functional ISS replay only. Never report ISS instruction counts as cycles."""
from pathlib import Path
from reference_math import checkpoints
from search_audit import reference
import os,sys,json,subprocess as sp,struct,re,hashlib
here=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError("assertions required")
out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,TMP=str(out),TEMP=str(out),TMPDIR=str(out))
exe=out/'iss_rv32im.exe'
sp.run(['gcc','-O3','-fwrapv',str(here/'iss_rv32im.c'),'-o',str(exe)],check=True,env=env)
def fnv(data):
    s=2166136261
    for b in data:s=((s^b)*16777619)&0xffffffff
    return s
for root in map(Path,sys.argv[2:]):
    base=root/'engine/table08'
    report=[]
    for t in json.loads((root/'config/tasks.json').read_text(encoding='utf8'))['tasks']:
        k=t['id']
        f=base/'images'/(k+'.bin')
        ramfile=out/(k+'.ram')
        p=sp.run([str(exe),str(f),'0',hex(t['park']),'0x20000000','65536',str(ramfile)],env=env,capture_output=True,text=True)
        print(k,p.stdout.splitlines()[0],flush=True)
        assert p.returncode==0 and int(re.search('pc=(0x[0-9a-fA-F]+)',p.stdout)[1],16)==t['park']
        ram=ramfile.read_bytes()
        assert len(ram)==65536
        vals={tag+str(idx):v for tag,offset in [('M',0xf000),('E',0xf100)] for idx,v in enumerate(struct.unpack_from('<16I',ram,offset))}
        for field,val in t['check'].items():assert vals[field]==val,(k,field,val,vals[field])
        if k.startswith('G'):
            for j,stem in enumerate(['enc_gsm','dec_pcm']):
                gold=(base/'reference'/('lib22_50f_'+stem+'.bin')).read_bytes()
                width=(33,320)[j]
                start=0x4000+j*4096
                assert ram[start:start+len(gold)]==gold and len(gold)==width*50
                for i in range(400):
                    offset=(i%50)*width
                    h,=struct.unpack_from('<I',ram,0x9004+8*(400*j+i))
                    assert h==fnv(gold[offset:offset+width]),(k,j,i)
            proof='400 encode & 400 decode hashes, final bitstream and PCM bytes'
        elif k.startswith('M'):
            for i,h in enumerate(checkpoints(k,10000,20)):
                assert struct.unpack_from('<I',ram,0xd008+12*i)[0]==h
            proof='20 checkpoints, 2000000 operations'
        elif k.startswith('S'):
            text,matches,h=reference()
            assert ram[0x1000:0x9000]==text
            assert list(struct.unpack_from('<4000I',ram,0x9000))==matches*250
            proof='32768 text bytes, 250 rounds, 4000 match positions'
        else:raise ValueError(k)
        report.append(dict(variant=k,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),mode='PC_ISS_FUNCTION_ONLY',verified=proof))
        print(k,proof,'PASS',flush=True)
    (out/(root.name+'.json')).write_text(json.dumps(report,indent=2),encoding='utf8')
