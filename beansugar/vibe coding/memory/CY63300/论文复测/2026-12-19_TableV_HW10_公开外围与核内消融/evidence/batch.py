import pathlib,shutil,os,subprocess,sys,concurrent.futures
P=pathlib.Path
root=P(__file__).resolve().parent
os.chdir(root)
os.environ['TEMP']=os.environ['TMP']=str(root/'tmp')
def job(k):
 src,id=k.split(':')
 d=root/(src+'_'+id)
 shutil.copytree(root/src,d)
 with (d/'console.txt').open('wb') as f:
  cmd=['D:/Xilinx/Vivado/2022.2/bin/vivado.bat','-mode','batch','-source','build.tcl','-tclargs',id,'synth']
  (d/'cmd.txt').write_text(' '.join(cmd))
  r=subprocess.run(cmd,cwd=d,stdout=f,stderr=subprocess.STDOUT)
 print(k,r.returncode,flush=True)
with concurrent.futures.ThreadPoolExecutor(2) as ex:list(ex.map(job,sys.argv[1:]))
