ENTRY(_start)
SECTIONS {
 . = 0;
 .text : { *(.start) *(.text*) }
 . = 0x20008000;
 .bss (NOLOAD) : { *(.bss*) *(.sbss*) *(COMMON) }
 .data : { *(.data*) *(.sdata*) *(.rodata*) }
 ASSERT(SIZEOF(.data)==0,"unexpected data")
}
