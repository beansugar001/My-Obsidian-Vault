ENTRY(_start)
SECTIONS { . = 0; .text : { *(.init) *(.text*) } .rodata : { *(.rodata*) } . = 7152; .end : { *(.end) } }