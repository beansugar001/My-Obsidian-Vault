from pathlib import Path as P
s=P('long7.py').read_text()
s=s[:s.index('p=P(')]+"a=P(P('long7where').read_text())\n"+s[s.index("e=a/"):]
exec(s.replace("design('SEHTAG',True)","").replace("[11,6]","[2,0,10,12]"))
