
proc read_word {address} {
    return [lindex [read_memory $address 32 1] 0]
}
init
set cpu [read_word 0xE000ED00]
set chip [read_word 0xE0042000]
set rcc_cr [read_word 0x40021000]
set rcc_cfgr [read_word 0x40021004]
set rcc_apb2 [read_word 0x40021018]
set dwt_ctrl [read_word 0xE0001000]
set dwt_cyc1 [read_word 0xE0001004]
set syst_csr [read_word 0xE000E010]
set syst_rvr [read_word 0xE000E014]
set syst_cvr1 [read_word 0xE000E018]
echo [format "STM32 CPUID=0x%08X ID=0x%08X RCC_CR=0x%08X RCC_CFGR=0x%08X APB2=0x%08X" $cpu $chip $rcc_cr $rcc_cfgr $rcc_apb2]
echo [format "STM32 DWT_CTRL=0x%08X DWT_CYC1=0x%08X SYST_CSR=0x%08X RVR=0x%08X CVR1=0x%08X" $dwt_ctrl $dwt_cyc1 $syst_csr $syst_rvr $syst_cvr1]
set t0 [ms]
for {set i 0} {$i < 100} {incr i} {
    set va [read_word 0x40010808]
    set vb [read_word 0x40010C08]
    echo [format "POLL,%d,%d,%d,%d" [expr {[ms]-$t0}] [expr {$va&1}] [expr {($vb>>8)&1}] [expr {($vb>>9)&1}]]
}
set dwt_cyc2 [read_word 0xE0001004]
set syst_cvr2 [read_word 0xE000E018]
echo [format "STM32 DWT_CYC2=0x%08X SYST_CVR2=0x%08X" $dwt_cyc2 $syst_cvr2]
shutdown
