ENTRY(_start)
SECTIONS {
    . = 0x00000000;
    .text : {
        *(.init)
        *(.text*)
    }
    .rodata : {
        *(.rodata*)
        . = ALIGN(4);
    }
    . = ALIGN(4);
    _end_rom = .;
}
