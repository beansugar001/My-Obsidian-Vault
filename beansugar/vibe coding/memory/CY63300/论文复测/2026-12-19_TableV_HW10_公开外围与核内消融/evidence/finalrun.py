import pathlib,time,subprocess
P=pathlib.Path
while 'end [' not in P('recover.txt').read_text(errors='ignore'):time.sleep(20)
for k in ('clean:BASE_SOC','clean:SEHTAG_SOC','cleancut:SEHTAG_SOC'):
 subprocess.run(['python','batch.py',k])
 subprocess.run(['python','archive.py'])
