import re
from pathlib import Path
def parse(folder):
 def grab(file,expr):
  t=(Path(folder)/file).read_text(errors='replace')
  m=re.search(expr,t,re.M)
  if not m:raise ValueError(file+' '+expr)
  return m.groups()
 w,tns,hold,ths=grab('timing.rpt',r'WNS\(ns\).*WHS\(ns\).*\n[- \t]+\n\s*([-\d.]+)\s+([-\d.]+)\s+\d+\s+\d+\s+([-\d.]+)\s+([-\d.]+)')
 out=dict(WNS=float(w),TNS=float(tns),WHS=float(hold),THS=float(ths))
 for k,file,expr in [('routing_errors','route.rpt',r'nets with routing errors\.+\s*:\s*(\d+)'),('drc','drc.rpt',r'Violations found:\s*(\d+)'),('no_clock','check.rpt',r'checking no_clock \((\d+)\)'),('unconstrained_internal','check.rpt',r'checking unconstrained_internal_endpoints \((\d+)\)'),('no_input_delay','check.rpt',r'checking no_input_delay \((\d+)\)'),('no_output_delay','check.rpt',r'checking no_output_delay \((\d+)\)')]:
  out[k]=int(grab(file,expr)[0])
 for k,label in [('total','Total On-Chip Power (W)'),('dynamic','Dynamic (W)'),('static','Device Static (W)'),('ambient_C','Ambient Temp (C)'),('Vccint','Vccint'),('confidence','Confidence Level')]:
  out[k]=grab('vectorless.rpt',r'^\|\s*'+re.escape(label)+r'\s*\|\s*([^| \n]+)')[0]
 for label,k in [('routable','routable'),('fully_routed','fully routed')]:
  out[label]=int(grab('route.rpt',r'# of '+k+r' nets\.+\s*:\s*(\d+)')[0])
 t=(Path(folder)/'paths.rpt').read_text(errors='replace').split('Data Path Delay:')[0]
 ok=t.count('clocked by core  {')==2 and t.count('period=10.000ns')==2 and bool(re.search(r'Requirement:\s+10\.000ns',t)) and 'Setup (Max' in t and not (out['no_clock'] or out['unconstrained_internal'] or out['routing_errors']) and out['routable']==out['fully_routed']>0 and out['WHS']>=0 and out['WNS']<10
 out['internal_only_MHz']=round(1000/(10-out['WNS']),3) if ok else 'review'
 out['all_IO_delays']=not(out['no_input_delay'] or out['no_output_delay'])
 out['internal_setup_hold_100MHz']=ok and out['WNS']>=0
 return out
if __name__=='__main__':
 import sys
 print(parse(sys.argv[1]))

