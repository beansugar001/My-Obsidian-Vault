ENTRY(_start)
SECTIONS {
 . = 0;
 .text : { *(.init) *(.text*) }
 .rodata : { *(.rodata*) . = ALIGN(4); }
 _data_lma = .;
 .data 0x20004000 : AT(_data_lma) {
 _data_start = .; *(.data*) *(.sdata*) . = ALIGN(4); _data_end = .;
 }
 .bss (NOLOAD) : {
 _bss_start = .; *(.bss*) *(.sbss*) *(COMMON) . = ALIGN(4); _bss_end = .;
 }
 ASSERT(_bss_end <= 0x2000c000, "insufficient stack reserve")
 .end 0x3f0 : { *(.end) }
}