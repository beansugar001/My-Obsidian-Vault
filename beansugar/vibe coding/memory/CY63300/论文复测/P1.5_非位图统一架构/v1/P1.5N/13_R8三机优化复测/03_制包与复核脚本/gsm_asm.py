import subprocess as sp,os,re
rv=['-march=rv32im','-mabi=ilp32','-fwrapv','-ffreestanding','-nostdlib','-msmall-data-limit=0','-mcmodel=medany']
flags=rv+['-Os','-fno-section-anchors','-fno-strict-aliasing','-ffunction-sections','-fdata-sections','-DSASR','-DNeedFunctionPrototypes=1','-DNDEBUG','-Ilibgsm_port/inc','-I.']+['-ffixed-t'+str(i) for i in range(3,7)]
def run(d,tool,*args):
    cmd=[os.environ.get('RISCV_PREFIX','riscv-none-embed-')+tool,*args]
    tool=tool+('.exe' if os.name=='nt' else '')
    return sp.check_output(cmd,cwd=d,env=dict(os.environ,TMP=str(d),TEMP=str(d),TMPDIR=str(d)))
def compileasm(d,file,name,*defs):
    raw=run(d,'gcc',*flags,*defs,'-S',file,'-o','-').decode().replace('\r','')
    assert not re.search(r'\bt[3456]\b',raw)
    def fix(m):
        reg,x=m.groups()
        return f'lui {reg},%hi({x})\n addi {reg},{reg},%lo({x})' if x.startswith(('gsm_','e.','s.','pcm','frame')) or x=='s' else m[0]
    raw=re.sub(r'\blla\s+(\w+),([^\s]+)',fix,raw)
    def expand(m):
        op,reg,off,ptr=m.groups()
        n=24 if 'b' in op else 16
        ops=[f'addi t3,{ptr},{off or 0}','andi t4,t3,3','slli t4,t4,3','andi t3,t3,-4','lw t5,0(t3)']
        if op.startswith('s'):
            ops += [f'slli t6,{reg},{n}',f'srli t6,t6,{n}','sll t6,t6,t4','xor t6,t6,t5','srl t6,t6,t4',f'slli t6,t6,{n}',f'srli t6,t6,{n}','sll t6,t6,t4','xor t5,t5,t6','sw t5,0(t3)']
        else:
            shift='srli' if op.endswith('u') else 'srai'
            ops+=['srl t5,t5,t4',f'slli t5,t5,{n}',f'{shift} {reg},t5,{n}']
        return '\n'.join(ops)
    return re.sub(r'^\s*(lb|lbu|lh|lhu|sb|sh)\s+(\w+),(-?\d*)\((\w+)\)\s*$',expand,raw,flags=re.M)

def module_text(d,module):
    lib=d/"libgsm_port/src"
    pattern=r'(?m)^addi t3,(\w+),(-?\d+)\nandi t4,t3,3\nslli t4,t4,3\nandi t3,t3,-4\nlw t5,0\(t3\)\nsrl t5,t5,t4\nslli t5,t5,(16|24)\n(srli|srai) (\w+),t5,\3$'
    exclusive={'Gsm_Long_Term_Predictor','Gsm_RPE_Encoding','Short_term_analysis_filtering','Gsm_Short_Term_Analysis_Filter'}
    code='G2'
    count=0
    for name in [lib/(module+'.c')]:
        fn=name.stem+'.word.S'
        raw=compileasm(d,'libgsm_port/src/'+name.name,fn)
        if code not in ('G2','G3','G4'):continue
        def native(m):
            base,off,sh,sign,rd=m.groups()
            return '\tl'+('h' if sh=='16' else 'b')+('u' if sign=='srli' else '')+f'\t{rd},{off}({base})'
        parts=re.split(r'(?m)(?=^[A-Za-z_]\w*:\n)',raw)
        for k,part in enumerate(parts):
            function=part.split(':',1)[0]
            encoder=name.stem in ('preprocess','lpc','code','gsm_encode') or function in exclusive
            if code=='G3' or (code=='G2' and encoder) or (code=='G4' and function=='Gsm_Long_Term_Predictor'):
                parts[k],n=re.subn(pattern,native,part)
                count+=n
        return ''.join(parts)
