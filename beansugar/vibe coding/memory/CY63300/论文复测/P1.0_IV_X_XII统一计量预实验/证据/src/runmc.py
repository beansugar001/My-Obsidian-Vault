from extra import *
import traceback
for cap in [8,4,16]:
 for pol in [4,3]:
  if shutil.disk_usage('C:/').free<90e6 or shutil.disk_usage('.').free<5e9:sys.exit(1)
  name=f'MC_{cap}_{pol}'
  if not P(name,'DONE').exists():
   try:extra(name,1000000,cap,pol)
   except Exception:traceback.print_exc()
