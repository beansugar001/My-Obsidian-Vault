from pathlib import Path as P
s=P('src/shortpid.py').read_text()
s=s[:s.index('    for j in range(n):')]+'''    count=cap-live
    for j in range(385):
     phase=((j%128)*cap)//128
     if j<128:holes=rng.sample(range(cap),count)
     elif j<256:holes=[(phase+i)%cap for i in range(count)]
     elif j<384:holes=[(phase+i*cap//count)%cap for i in range(count)]
     else:holes=range(live,cap)
     masks.append((1<<cap)-1-sum(1<<x for x in holes))
'''+s[s.index("   P('masks.hex')"):]
s=s.replace("fw=fw.split('    li x31, 99')","fw=fw.split('    li x31, 99')").replace('  if kind==2:',r'''   if trace=='compact':
    fw=fw.replace(' li x31,40\n .insn r 0x0b,2,0,x0,x25,x0\n',' li x31,40\n').replace(' mv x16,x25\n',' mv x16,x25\n .insn r 0x0b,2,0,x0,x25,x0\n')
  if kind==2:''')
P('src/p13.py').write_text(s)

