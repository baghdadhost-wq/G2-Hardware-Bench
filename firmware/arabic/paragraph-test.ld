/* Maps the standalone diagnostic component in the replay harness only. */
ENTRY(notification_label_update_width)
_start = notification_label_update_width;
SECTIONS {
    . = 0x00810000;
    .text : { KEEP(*(.text.notification_label_update_width)) *(.text*) *(.rodata*) }
    /DISCARD/ : { *(.ARM.exidx*) *(.comment*) }
}
