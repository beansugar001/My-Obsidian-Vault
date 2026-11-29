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

    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/reset_compare_runs/20261124_155430_676850/prepare_manual/capture/startup_page.bin" 0 512
    set fp [open "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/reset_compare_runs/20261124_155430_676850/prepare_manual/capture/startup_page.bin" rb]
    set actual [read $fp]
    close $fp
    set fp [open "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/reset_compare_runs/20261124_155430_676850/prepare_manual/capture/../../candidate_page.bin" rb]
    set expected [read $fp]
    close $fp
    if {$actual ne $expected} {error UNEXPECTED_DIAGNOSTIC_PAGE}
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/reset_compare_runs/20261124_155430_676850/prepare_manual/capture/prior_completion.bin" 0x2000F004 4
    set fp [open "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/reset_compare_runs/20261124_155430_676850/prepare_manual/capture/prior_completion.bin" rb]
    set data [read $fp 4]
    close $fp
    if {[binary scan $data i value] != 1 || $value != 0x45434131} {error MISSING_PRIOR_ECALL_COMPLETION}
    mww 0x2000F004 0
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/reset_compare_runs/20261124_155430_676850/prepare_manual/capture/clear_a.bin" 0x2000F004 4
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/stack_registration_capture_20261124/ecall_baseline/reset_compare_runs/20261124_155430_676850/prepare_manual/capture/clear_b.bin" 0x2000F004 4
    echo "Q_DONE"

}
if {[catch {go} reason]} {echo "Q_ERROR=$reason"}
shutdown
