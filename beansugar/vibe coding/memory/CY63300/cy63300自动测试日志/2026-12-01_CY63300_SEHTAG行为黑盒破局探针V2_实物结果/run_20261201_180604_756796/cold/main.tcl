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

    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/sehtag_behavior_probe_20261201/board_runs/20261201_180604_756796/cold/mailbox_a.bin" 0x2000F000 96
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/sehtag_behavior_probe_20261201/board_runs/20261201_180604_756796/cold/mailbox_b.bin" 0x2000F000 96
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/sehtag_behavior_probe_20261201/board_runs/20261201_180604_756796/cold/probe_a_slot_a.bin" 0x2000F180 4
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/sehtag_behavior_probe_20261201/board_runs/20261201_180604_756796/cold/probe_a_slot_b.bin" 0x2000F180 4
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/sehtag_behavior_probe_20261201/board_runs/20261201_180604_756796/cold/probe_b_slots_a.bin" 0x2000F200 24
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/sehtag_behavior_probe_20261201/board_runs/20261201_180604_756796/cold/probe_b_slots_b.bin" 0x2000F200 24
    dump_image "C:/Users/24796/Documents/组/CY63300_内存安全首轮/sehtag_behavior_probe_20261201/board_runs/20261201_180604_756796/cold/startup_page.bin" 0 512
    echo "Q_DONE"

}
if {[catch {go} reason]} {echo "Q_ERROR=$reason"}
shutdown
