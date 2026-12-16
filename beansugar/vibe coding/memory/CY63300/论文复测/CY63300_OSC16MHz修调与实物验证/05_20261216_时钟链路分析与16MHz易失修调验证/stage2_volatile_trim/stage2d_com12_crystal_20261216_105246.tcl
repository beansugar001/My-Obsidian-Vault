adapter speed 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
target create riscv.cpu riscv -chain-position riscv.cpu
riscv set_mem_access sysbus
init
halt

proc rd {addr} {
    set out [capture [format "mdw 0x%08X" $addr]]
    if {![regexp -nocase {0x[0-9a-f]+:\s+([0-9a-f]+)} $out -> v]} { error "read invalid $out" }
    scan $v %x val
    return [expr {$val & 0xffffffff}]
}
proc wr {addr val} { mww [format "0x%08X" $addr] [format "0x%08X" $val] }
proc setcheck {addr val} {
    wr $addr $val
    set got [rd $addr]
    if {$got != $val} { error [format "setcheck mismatch %08X wrote=%08X got=%08X" $addr $val $got] }
}
proc snapshot {tag} {
    echo [format "SNAP_%s prime=0x%08X" $tag [rd 0x4002102C]]
    foreach a {0x40021014 0x40021018 0x4002101C 0x40021020 0x40021024 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
        echo [format "SNAP_%s %08X=%08X" $tag $a [rd $a]]
    }
}

snapshot PRE
foreach a {0x4002101C 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
    if {[rd $a] != 0} { error "baseline mismatch" }
}
if {[rd 0x40021024] != 1} { error "40021024 != 1" }

proc send_burst {tag bd} {
    setcheck 0x40003C08 0
    setcheck 0x40003C10 $bd
    wr 0x40003C0C 0xF
    setcheck 0x40003C08 1
    echo [format "TX_BEGIN tag=%s bd=%d" $tag $bd]
    # Send 1 prime byte + 4 payload bytes (0x55, 0xAA, 'O', 'K')
    foreach b {0x55 0x55 0xAA 0x4F 0x4B} {
        wr 0x40003C00 $b
        after 5
    }
    after 25
    echo [format "TX_END tag=%s bd=%d" $tag $bd]
    setcheck 0x40003C08 0
}

set saved 0
set rc [catch {
    wr 0x40021800 0
    # Enable GPIO (bit 0) + UART0 (bit 8)
    wr 0x4002180C 0x101
    setcheck 0x4002180C 0x101
    after 5

    # Save GPIOC regs
    foreach a {0x40000204 0x4000025C 0x40000264 0x40000268} {
        set g_orig($a) [rd $a]
        echo [format "GPIOC_ORIG %08X=%08X" $a $g_orig($a)]
    }
    set saved 1

    # Configure GPIOC2 (Pad14) = UART0_TX AF4 (exact SDK uart.c sequence)
    set dir [expr {($g_orig(0x40000204) | 0x4) & ~0x8}]
    set pupd [expr {$g_orig(0x4000025C) & ~((1<<2)|(1<<8)|(1<<3)|(1<<9))}]
    set dr [expr {$g_orig(0x40000264) | 0x4}]
    set afr1 [expr {($g_orig(0x40000268) & ~0xFFF) | (4 << 6) | (4 << 9)}]
    setcheck 0x40000204 $dir
    setcheck 0x4000025C $pupd
    setcheck 0x40000264 $dr
    setcheck 0x40000268 $afr1
    after 10

    # 1. Baseline CP=0, T16=0 (~6.50 MHz -> expect BAUD ~ 56 at 115200)
    for {set bd 48} {$bd <= 65} {incr bd} {
        send_burst BASE_CP0 $bd
    }

    # 2. Primary Candidate CP=30 (0x1E), T16=2, FINE=0 (reg24=0x5 -> expect BAUD ~ 138 at 115200)
    setcheck 0x4002101C 30
    setcheck 0x40021024 0x00000005
    after 15
    for {set bd 128} {$bd <= 150} {incr bd} {
        send_burst CAND_T2 $bd
    }

    # 3. Fine Candidate CP=30 (0x1E), T16=3, FINE=28 (reg24=0x38007 -> expect BAUD ~ 139 at 115200)
    setcheck 0x40021024 0x00038007
    after 15
    for {set bd 128} {$bd <= 150} {incr bd} {
        send_burst CAND_T3F28 $bd
    }
} msg]

echo "RUN_CODE=$rc MSG=$msg"
wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
after 10
wr 0x40003C08 0
wr 0x40003C10 0
wr 0x40003C0C 0xF
if {$saved} {
    foreach a {0x40000268 0x40000264 0x4000025C 0x40000204} {
        wr $a $g_orig($a)
        echo [format "GPIOC_RESTORED %08X=%08X exp=%08X" $a [rd $a] $g_orig($a)]
    }
}
wr 0x4002180C 0
snapshot POST
shutdown
