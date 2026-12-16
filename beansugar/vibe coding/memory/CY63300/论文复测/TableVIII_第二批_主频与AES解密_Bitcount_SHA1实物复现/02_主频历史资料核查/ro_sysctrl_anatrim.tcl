
adapter_khz 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
init

proc dmi_op {addr data op} {
    set val [expr {(wide($addr) << 34) | ((wide($data) & 0xffffffff) << 2) | ($op & 3)}]
    set hex [format "0x%010llX" $val]
    irscan riscv.cpu 0x11
    set resp [drscan riscv.cpu 40 $hex]
    runtest 12
    return $resp
}
proc dmi_write {addr data} { dmi_op $addr $data 2 }
proc dmi_read {addr} {
    dmi_op $addr 0 1
    set resp [dmi_op 0 0 0]
    return [expr {(wide("0x$resp") >> 2) & 0xffffffff}]
}

dmi_write 0x10 0x80000001
echo [format "DMSTATUS=0x%08X" [dmi_read 0x11]]
dmi_write 0x38 0x00140000
foreach a {0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810 0x40021814 0x40021818 0x4002181C 0x40021820 0x40021824 0x4002182C 0x40021000 0x40021004 0x40021008 0x4002100C 0x40021010 0x40021014 0x40021018 0x4002101C 0x40021020 0x40021024 0x40021028 0x4002102C} {
    dmi_write 0x39 $a
    set val [dmi_read 0x3C]
    set sbcs [dmi_read 0x38]
    echo [format "REG 0x%08X = 0x%08X SBCS=0x%08X" $a $val $sbcs]
}
shutdown
