/* Linker reference for Alien Front Arcade Nokia N-Gage ARMv4 code-cave payload.
 * Reclaimed dead AfoArenaScreen region: 0x1000491C..0x1000BC00 (29,412 bytes).
 */
ENTRY(ngage_arcade_init)

MEMORY {
    CAVE (rx) : ORIGIN = 0x1000491C, LENGTH = 0x72E4
}

SECTIONS {
    . = 0x1000491C;
    .text : {
        *(.text.ngage_arcade_init)
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(4);
    } > CAVE
}
