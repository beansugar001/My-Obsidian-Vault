adapter_khz 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
target create riscv.cpu riscv -chain-position riscv.cpu -defer-examine
init
# 40-bit DMI: [39:34]=addr (6b), [33:2]=data (32b), [1:0]=op (1=read, 2=write)
# DMCONTROL=0x10: (0x10 << 34) = 0x4000000000
# data=0x00000001 (dmactive=1) -> (1 << 2) | 2 = 0x06 -> 0x4000000006
# data=0x80000001 (haltreq=1, dmactive=1) -> (0x80000001 << 2) | 2 = 0x200000006 -> 0x4200000006
# DMSTATUS=0x11: (0x11 << 34) | 1 = 0x4400000001
irscan riscv.cpu 0x11
drscan riscv.cpu 40 0x4000000006
runtest 10
drscan riscv.cpu 40 0x4200000006
runtest 10
drscan riscv.cpu 40 0x4400000001
runtest 10
set dmst [drscan riscv.cpu 40 0x0000000000]
echo "PRE_EXAMINE_DMSTATUS=$dmst"
riscv.cpu arp_examine
echo "CURSTATE=[riscv.cpu curstate]"
mdw 0x2000F000 4
shutdown
