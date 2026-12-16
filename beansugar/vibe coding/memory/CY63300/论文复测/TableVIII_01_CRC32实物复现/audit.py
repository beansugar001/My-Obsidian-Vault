from pathlib import Path as P
import json,struct,os,zlib,hashlib
os.chdir(P(__file__).resolve().parent)
for r in P('board_runs').iterdir():
 if not (r/'restore_completed.json').exists():continue
 def get(name):return (r/name).read_bytes()
 a=get('cold/mailbox_a.bin')
 m,e,n,k,d,c,s,f,t=struct.unpack('<9I',a)
 orig=get('preflight_flash/readback.bin')
 page=P('candidate_page.bin').read_bytes()
 assert len(orig)==65536 and orig==get('restore/restored_image/readback.bin') and get('diagnostic_image/readback.bin')==page+orig[512:]==get('before_restore_flash/readback.bin')
 assert json.loads(get('restore/result.json'))['runtime_baseline']
 crc=zlib.crc32(P('block.bin').read_bytes()*250)
 checks=dict(dual=a==get('cold/mailbox_b.bin'),page=get('cold/startup_page.bin')==page,marker=m==0x43524331,entry=e in (0,0x80000,0x100000),size=n==32768,planned=k==250,completed=d==250,crc=c==crc,consistent=t==(f-s)%2**32 and t>0)
 report=dict(raw_hex=['%08X'%x for x in struct.unpack('<9I',a)],checks=checks,expected_crc=hex(crc),valid=all(checks.values()),cycles=t if all(checks.values()) else None,restored_sha256=hashlib.sha256(orig).hexdigest(),baseline=True)
 print(r,report)
 (r/'audit.json').write_text(json.dumps(report,indent=2))
