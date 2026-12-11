proc sample {label names} {

    foreach name $names {
        if {[catch {reg $name force} answer]} {echo "Q_REG=$label,$name,ERROR:$answer"} else {
            echo "Q_REG=$label,$name,$answer"
        }
    }
}
proc abstract_sample {label indices} {

    if {[riscv dmi_read 0x18] != 0} {error ABSTRACT_AUTOEXEC_ENABLED}
    foreach index $indices {
        set state [riscv dmi_read 0x16]
        if {$state & 0x1700} {error [format {ABSTRACT_CS_BEFORE=0x%08X} $state]}
        # Access Register with transfer=1, write=0, postexec=0 and aarsize=32.
        riscv dmi_write 0x17 [format "0x%08X" [expr {0x00221000 + $index}]]
        for {set retry 0} {$retry < 10} {incr retry} {
            set state [riscv dmi_read 0x16]
            if {($state & 0x1000) == 0} {break}
            sleep 10
        }
        if {$state & 0x1700} {error [format {ABSTRACT_CS_AFTER=0x%08X} $state]}
        echo [format "Q_ABSTRACT=%s,x%d,0x%08X" $label $index [expr {[riscv dmi_read 0x04] & 0xffffffff}]]
    }
}
proc go {} {

    set out [capture {init}]
    echo $out
    if {[regexp -nocase {Error:|scan chain interrogation failed|IR capture error|dtmcontrol is 0} $out] ||
        [jtag names] ne "riscv.cpu" ||
        ![regexp {tap/device found: 0x1e200a6f} $out] ||
        ![regexp {Serial# = 07000001006700343500000a4e57354aa5a5a5a597969908} $out]} {error WRONG_TARGET_OR_INIT_FAILED}
    if {[riscv.cpu curstate] eq "running"} {halt 2000}
    if {[riscv.cpu curstate] ne "halted"} {error CPU_NOT_HALTED}
    echo "Q_HALTED"

    sample 1 {s8 s9 sp pc}
    if {[catch {abstract_sample 1 {24 25}} answer]} {echo "Q_ABSTRACT_ERROR=$answer"}
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/boot_marker/board_runs/20261130_135930_088116/restore/baseline_second/flash_prefix.bin" 0x0 512
    foreach label {a b} {
        dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/boot_marker/board_runs/20261130_135930_088116/restore/baseline_second/mailbox_${label}.bin" 0x2000F000 64
        dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/boot_marker/board_runs/20261130_135930_088116/restore/baseline_second/result_${label}.bin" 0x2000F100 48
        dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/boot_marker/board_runs/20261130_135930_088116/restore/baseline_second/frame_${label}.bin" 0x2001FEE0 32
    }
    sample 2 {pc sp s9 s8}
    if {[catch {abstract_sample 2 {25 24}} answer]} {echo "Q_ABSTRACT_ERROR=$answer"}
    resume
    echo "Q_DONE"

}
if {[catch {go} reason]} {echo "Q_ERROR=$reason"}
shutdown
