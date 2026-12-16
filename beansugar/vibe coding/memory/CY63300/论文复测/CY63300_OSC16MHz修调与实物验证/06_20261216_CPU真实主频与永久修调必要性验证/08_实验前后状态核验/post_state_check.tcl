interface cmsis-dap
transport select jtag
adapter_khz 1000
jtag newtap riscv cpu -irlen 5
target create riscv.cpu riscv -chain-position riscv.cpu
init
halt
foreach a {0x40021014 0x40021018 0x4002101C 0x40021020 0x40021024 0x40021800 0x40021808 0x4002180C 0x40021810 0x40022004} {
    mem2array v 32 $a 1
    echo [format "POST_REG %s=0x%08X" $a $v(0)]
}
shutdown
