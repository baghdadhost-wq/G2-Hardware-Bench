_start = arabic_layout;
ENTRY(_start)
SECTIONS {
    . = 0x438000;
    .text : { KEEP(*(.text*)) *(.rodata*) }
    /DISCARD/ : { *(.ARM.exidx*) *(.comment*) }
}
