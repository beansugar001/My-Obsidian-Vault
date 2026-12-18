from pathlib import Path as P
s=P('counter4.py').read_text().replace("('cost_path_'+sys.argv[1])","'cost_path_pol'").replace('[100,1000]','[1000]').replace("if isx and name=='assign':continue","if name not in ('orig','read'):continue").replace("design('SEHTAG',isx)","P('config.txt').write_text(P('config.txt').read_text().replace('POL=3','POL=4'))\ndesign('SEHTAG',isx)")
exec(s)

