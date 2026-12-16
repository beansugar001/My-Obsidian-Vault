OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
    . = 0x0;
    .text : {
        *(.text)
        . = 0x1F0;
        KEEP(*(.park))
    }
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
