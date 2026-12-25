"""Native differential check only. Replace the fixed input buffers outside each tested function."""
from pathlib import Path
import subprocess as sp,sys,os,random,json,struct
word=b'Sphinx of black quartz judge my '
text=(json.loads(Path('R11/corpus.json').read_text('utf8'))['text'].encode('ascii')*36)[:32768]
base=Path(sys.argv[1]).resolve()
out=base/'edge'
out.mkdir(exist_ok=True)
env=dict(os.environ,TMP=str(out),TEMP=str(out),TMPDIR=str(out))
r=random.Random(20261224)
cases=[('corpus',word,text),('none',word,b'.'*32768),('first',word,word+b'.'*32736),
       ('last',word,b'.'*32736+word),('both',word,word+b'.'*32704+word),('overlap',b'ab'*16,b'ab'*32+b'.'*32704),
       ('every_position',b'x'*32,b'x'*32768),('partial_tail',word,b'.'*32737+word[:-1])]
for j in range(32):
    pat=r.randbytes(32)
    data=bytearray(r.randbytes(32768))
    for _ in range(j):
        pos=r.randrange(32737);data[pos:pos+32]=pat
    cases.append(('seed_'+str(j),pat,bytes(data)))
def positions(p,t):
    i=0;out=[]
    while True:
        i=t.find(p,i)
        if i<0:return out
        out.append(i)
        i+=1
tests=[positions(p,t) for label,p,t in cases]
data=b''.join(p+t for name,p,t in cases)
report={}
for j in (13,14,15):
    src=(base/'stage/R14C/engine/table08/sources'/('S'+str(j)+'_T2')/'main.c').read_text(encoding='ascii')
    body=src[src.index('static const char search_text'):src.index('static const char word')]
    body+='static unsigned ok=1; static char word[33]; static unsigned buf[8192];\n'
    body+=src[src.index('typedef struct { volatile uint32_t'):src.index('static void init')]
    body+=src[src.index('static __attribute__'):src.index('_Static_assert(ROUNDS')]
    header='#include <stdint.h>\n#include <stdio.h>\n#include <io.h>\n#include <fcntl.h>\n#define HITS 32768\n#define VARIANT '+str(j)+'\n'
    c=out/f's{j}.c'; exe=c.with_suffix('.exe')
    c.write_text(header+body+"""
int main(void){
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
    static unsigned dest[16384];
    while(fread(word,32,1,stdin)){
        if(fread(buf,32768,1,stdin)!=1)return 2;
        unsigned n=search_round(dest);
        if(!ok)return 3;
        fwrite(&n,4,1,stdout);
        fwrite(dest,2,n,stdout);
    }
}
""")
    sp.run(['gcc','-O2',str(c),'-o',str(exe)],check=True,env=env)
    raw=sp.run([str(exe)],input=data,stdout=sp.PIPE,check=True,env=env).stdout
    pos=0
    for (name,_,_),expected in zip(cases,tests):
        n,=struct.unpack_from('<I',raw,pos);pos+=4
        offsets=list(struct.unpack_from('<%dH'%n,raw,pos));pos+=2*n
        if j==5:expected=expected[:1] or [65535]
        assert offsets==expected,(j,name,n,expected[:3])
    assert pos==len(raw)
    report['S'+str(j)]={'PASS':len(tests),'names':[t[0] for t in cases]}
    print('S'+str(j),len(tests),'PASS')
(out/'results.json').write_text(json.dumps(report,indent=2))
