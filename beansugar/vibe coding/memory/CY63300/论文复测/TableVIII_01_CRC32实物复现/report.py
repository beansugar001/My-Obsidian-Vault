import os,json,struct,zlib,hashlib,csv
from pathlib import Path as P
os.chdir(P(__file__).resolve().parent)
r=P('board_runs/20261214_144649_568435')
def read(name):return (r/name).read_bytes()
orig=read('preflight_flash/readback.bin')
page=P('candidate_page.bin').read_bytes()
assert len(orig)==65536 and orig==read('restore/restored_image/readback.bin')
assert read('diagnostic_image/readback.bin')==page+orig[512:]==read('before_restore_flash/readback.bin')
assert json.loads(read('restore/result.json'))['runtime_baseline'] and (r/'restore_completed.json').exists()
assert read('cold/startup_page.bin')==page
a=read('cold/mailbox_a.bin')
assert a==read('cold/mailbox_b.bin')
m,e,n,k,d,c,s,f,t=struct.unpack('<9I',a)
assert m==0 and e in (0,0x80000,0x100000) and n==32768 and k==d==250 and c==zlib.crc32(P('block.bin').read_bytes()*k) and t==(f-s)%2**32 and t>0
rtl=[]
for root in (P('.'),P('rtl2'),P('rtl3long')):
 mb=json.loads((root/'rtl.json').read_text())['mb']
 assert mb[0]==mb[1] and mb[0][0]==0x43524331
 rtl.append(mb[0][8])
step=rtl[1]-rtl[0]
assert rtl[2]-rtl[1]==step
prediction=rtl[0]+249*step
P('reference_only.json').write_text(json.dumps(dict(accepted=False,reason='missing completion marker',cycles_raw=t,crc=hex(c),cycles_per_byte=t/(n*k),MB_s_at_16MHz=16*n*k/t,rtl_cycles=rtl,extrapolated_cycles=prediction),indent=2))
b=n*k
u=t/b
v=16/u
with open('result.csv','w',newline='') as out:
 w=csv.writer(out)
 w.writerow(['source','bytes','cycles','cycles_per_byte','MB_s_at_16MHz'])
 w.writerows([['paper_implied',b,8*b,8,2],['chip_1_invalid',b,None,None,None],['chip_2_reference_only_marker_zero',b,t,u,v]])
 for i,q in enumerate(rtl,1):
  for core in ['std','tag']:w.writerow([core+str(i),i*n,q,q/(i*n),16*i*n/q])
P('实验报告.md').write_text(f"""# Table VIII-01 · CRC32 实物复测
2026-12-14 · CY63300 单样片，独立实现，两次冷启动，严格验收通过 0 次。**第二轮可作性能参考，尚不能结项。**

两轮完成字均为 0，预期为 0x43524331。[原判定脚本](device.py) 两次均拒绝采样，随后均完成恢复。[独立复核](audit.py)保留判定。以下对第二轮的分析不改变验收标准。

首轮按 45 秒等待后接回探针，[双读记录](board_runs/20261214_143750_428778/audit.json)中启动页正确，完成标记仍为 0，轮数、CRC 和时间差未通过检查。本次固件只在全部循环完成后才写结果，无法定位首轮停在哪一步。首轮 [V2C 已恢复](board_runs/20261214_143750_428778/restore/result.json)。[之前的延时测试](previous_timing.md)中 262144 次两指令循环约需 0.9 秒，提示长程序应增加等待时间。两种循环的指令不同，不能用它推算 CRC32 性能。第二轮镜像完全相同，要求等待 5 分钟再接回探针。等待时间为操作要求，未用仪器连续测量。首轮可能采样过早，原因尚未确认。

第二轮读到的 CRC 与主机一致。按记录处理 {b:,} 字节，芯片周期计数器从 {s:,} 变为 {f:,}，共 {t:,} 周期。每字节耗时较论文变化 {u/8-1:+.2%}，按论文 16 MHz 折算的吞吐量变化 {v/2-1:+.2%}。

|来源|工作量|周期/字节|按 16 MHz 折算 MB/s|
|---|---|---:|---:|
|[论文表 VIII](paper_page11.txt)|32 KB × 250|8|2.0|
|[样片双读，仅供参考](board_runs/{r.name}/audit.json)|32 KiB × 250|{u:.6f}|{v:.6f}|
|[通用核](std.log) 和 [SEHTAG 核](tag.log) 各一次|32 KiB × 1|8.750061|1.828559|

## 测了什么
将论文 32 KB 按 32768 字节处理。用 [RV32 汇编](crc.S) 实现 IEEE CRC32，先生成 256 项表和[确定性输入](block.bin)，再连续处理同一块数据 250 遍。每个小端字与累积值异或，接着展开四次查表。计时区从 0xa8 到 0x128 的两次 rdcycle 之间，包含循环控制，排除建表、造数、末尾取反和结果写回。没有另加防护插桩。第二轮读到入口 {e:#x}，双读 36 字节一致，轮数、CRC {c:#010x}、计数差和启动页均通过检查。

## 为什么保留读数
补测在读取实物结果之后进行。[两轮](rtl2/rtl.json)和[三轮](rtl3long/rtl.json)固件仅改变循环上限。原三轮测试台 80 万周期超时，保留在 rtl3，随后仅将超时上限增到 120 万。两套 RTL 各自 1、2、3 轮分别为 {rtl} 周期，每增加一轮均多 {step:,} 周期。按此规律外推 250 轮为 {prediction:,}，与第二轮原始差值相差 {t-prediction} 周期。这是外推，没有跑满 250 轮 RTL。

[反汇编](crc250.dis)显示入口偏移 0x08 清空完成字，0x134–0x144 写轮数、CRC 和计数，0x150 最后写完成字。若程序重新进入开头，旧结果可能与新一轮起始状态混在一起。也可能最后一次写入未生效。两次入口分别为 0 和 0x80000，无法只用等待时长解释。现有双读只能证明暂停窗口内数据稳定。下一轮宜增加独立启动序号、分段进度和第二份带序号的终值记录，区分重启与末次写入未完成。

## 差距和限制
单位周期差 {u-8:+.6f}，相对差按实测除以论文值再减 1。吞吐按 16 除以单位周期计算，MB 为十进制。未独立测频。论文未给出相同的输入、展开方式、轮间 CRC 状态和计时边界，无法归因到某一项。重建代码按每 4 字节 28 条循环指令执行，另有每轮控制开销。[指令模拟器](iss.log) 对完整镜像三个入口各执行 250 轮，计时区间动态指令差均为 57,344,751，约 7 条/字节，不能当作周期。两套 RTL 仅将轮数常量改成 1，各测得 286,722 周期，样片每字节与单轮 RTL 相差 {u-286722/n:+.6f} 周期。旧 1024 B 精简测试和本轮工作量、程序都不同，不能据此单独推断规模的影响。单次样片结果无法估计跨次波动，也不能证明作者原始程序已复现。

## 复测与证据
在原工作区 VIII14 使用 python build.py，补测用 python control.py（已有结果会跳过，重跑需另建干净目录），再用 gcc -O2 check.c -o check.exe 及 .\\check.exe 核对完整镜像，python device.py test 验证解码。编译与仿真命令在 build、copy、dis、log 后缀文件。firmware.hex 仅供单轮 RTL 使用，物理镜像为 candidate_page.bin。板测依赖同级目录 CY63300_内存安全首轮 中原脚手架。依次使用 device.py 的 preflight、program 加本次新目录名、人工冷启动、sample 加同一目录名。sample 在采样后自动恢复。每次实物写入须先确认授权和基线，不复用历史运行目录。脚手架 PASS_ECALL 字样为沿用的阶段名。

[备份](board_runs/{r.name}/preflight_flash/readback.bin)与[恢复读回](board_runs/{r.name}/restore/restored_image/readback.bin)逐字节一致，SHA-256 为 {hashlib.sha256(orig).hexdigest()}。仅第 0 页发生变化。[恢复检查](board_runs/{r.name}/restore/result.json)含两次运行基线。原始双读见 [A](board_runs/{r.name}/cold/mailbox_a.bin) 和 [B](board_runs/{r.name}/cold/mailbox_b.bin)。
""",encoding='utf8')
print(t,u,v)


