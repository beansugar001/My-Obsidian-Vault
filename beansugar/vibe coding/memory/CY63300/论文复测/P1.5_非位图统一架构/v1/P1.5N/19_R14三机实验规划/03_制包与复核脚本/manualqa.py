from pathlib import Path
import sys,zipfile,subprocess,os
target=Path('D:/sim/R14check/release1/hand')
target.mkdir(exist_ok=False)
with zipfile.ZipFile(Path(__file__).parent/'release1/R14B_Unified.zip') as z:z.extractall(target)
d=target/'R14B'
env=dict(os.environ,TEMP=str(target),TMP=str(target),PYTHONUTF8='1')
def dispatch(mode):
    with (target/'hand.log').open('ab') as f:
        subprocess.run([sys.executable,'-B','engine/common/dispatch.py','--mode',mode,'--task','DECODE_DUAL','--stage','smoke'],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
dispatch('prepare')
for tool,args,result in [('xvlog','x.f','compile.txt'),('xelab','e.f','elab.txt'),('xsim','go.f','run.txt')]:
    wd=d/'work/manual/smoke/DECODE_DUAL'
    with (wd/result).open('wb') as f:
        subprocess.run(['cmd.exe','/d','/c','D:/Xilinx/Vivado/2022.2/bin/'+tool+'.bat','-f',args],cwd=wd,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
dispatch('import')
print((target/'hand.log').read_text())
