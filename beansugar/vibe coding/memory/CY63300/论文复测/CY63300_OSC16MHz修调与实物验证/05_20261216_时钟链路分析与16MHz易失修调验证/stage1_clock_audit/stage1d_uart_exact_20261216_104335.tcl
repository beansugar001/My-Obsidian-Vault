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
    if {![regexp -nocase {0x[0-9a-f]+:\s+([0-9a-f]+)} $out -> v]} {
        error "read invalid addr=[format 0x%08X $addr] out=$out"
    }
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
    if {[rd $a] != 0} { error "not baseline" }
}
if {[rd 0x40021024] != 1} { error "40021024 != 1" }

proc uart_tx_measure {base tag cp bd maxpolls} {
    # Set BAUD, enable TX+TX_INT, send Byte 1 (loads baud shadow & starts shift), wait idle, then measure Byte 2!
    setcheck [expr {$base + 0x08}] 0
    setcheck [expr {$base + 0x10}] $bd
    wr [expr {$base + 0x0C}] 0xF
    setcheck [expr {$base + 0x08}] 5
    # Byte 1: load & wait until STAT[0]==0
    set t0a [clock microseconds]
    wr [expr {$base + 0x00}] 0xAA
    set p1 0; set last1 0; set first1 0; set seen1 0
    while {$p1 < $maxpolls} {
        set st1 [rd [expr {$base + 0x04}]]
        set t [expr {[clock microseconds] - $t0a}]
        incr p1
        if {($st1 & 1) == 0} { set first1 $t; break }
        set seen1 1; set last1 $t
    }
    wr [expr {$base + 0x0C}] 0xF
    # Byte 2: now baud divider is guaranteed loaded; measure TX shift time!
    set t0b [clock microseconds]
    wr [expr {$base + 0x00}] 0x55
    set p2 0; set last2 0; set first2 0; set seen2 0; set st2 1
    while {$p2 < $maxpolls} {
        set st2 [rd [expr {$base + 0x04}]]
        set t [expr {[clock microseconds] - $t0b}]
        incr p2
        if {($st2 & 1) == 0} { set first2 $t; break }
        set seen2 1; set last2 $t
    }
    set is2 [rd [expr {$base + 0x0C}]]
    setcheck [expr {$base + 0x08}] 0
    echo [format "UART base=0x%08X tag=%s cp=%d bd=%d b1_last=%lld b1_first=%lld p1=%d b2_last=%lld b2_first=%lld p2=%d seen2=%d st2=0x%X is2=0x%X" \
        $base $tag $cp $bd $last1 $first1 $p1 $last2 $first2 $p2 $seen2 $st2 $is2]
}

set rc [catch {
    wr 0x40021800 0

    # === 1. UART0 (0x40003C00, PERI_CLKEN bit 8 = 0x100) ===
    wr 0x4002180C 0x100
    setcheck 0x4002180C 0x100
    after 5
    foreach bd {200000 400000 600000 800000 1000000} {
        uart_tx_measure 0x40003C00 U0_CP0 0 $bd 220
    }
    setcheck 0x4002101C 30
    after 15
    foreach bd {400000 800000 1000000} {
        uart_tx_measure 0x40003C00 U0_CP30 30 $bd 150
    }
    setcheck 0x4002101C 0
    after 15
    uart_tx_measure 0x40003C00 U0_CP0_RET 0 600000 150
    # Restore UART0
    wr 0x40003C08 0; wr 0x40003C10 0; wr 0x40003C0C 0xF

    # === 2. LPUART (0x40004000, PERI_CLKEN bit 9 = 0x200, SYSCTL_CR1 = 3 -> APB clock) ===
    wr 0x40021804 0x3
    setcheck 0x40021804 0x3
    wr 0x4002180C 0x200
    setcheck 0x4002180C 0x200
    after 5
    foreach bd {200000 400000 600000 800000 1000000} {
        uart_tx_measure 0x40004000 LP_CP0 0 $bd 220
    }
    setcheck 0x4002101C 30
    after 15
    foreach bd {400000 800000 1000000} {
        uart_tx_measure 0x40004000 LP_CP30 30 $bd 150
    }
    setcheck 0x4002101C 0
    after 15
    uart_tx_measure 0x40004000 LP_CP0_RET 0 600000 150
    wr 0x40004008 0; wr 0x40004010 0; wr 0x4000400C 0xF
} msg]

echo "RUN_CODE=$rc MSG=$msg"
wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
wr 0x40021804 0
wr 0x40021808 0
wr 0x4002180C 0
wr 0x40021810 0
snapshot POST
shutdown
