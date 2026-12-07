/* Renode unit fixture. A virtual test driver supplies messages through SRAM.
 * This is an independent diagnostic image, not a production notification endpoint. */
#include "render.h"
#define RAM_ADDR(x) ((void *)(uintptr_t)(x))
static void entry(void) {
    volatile uint32_t *request = RAM_ADDR(0x20001000);
    uint8_t *pixels = RAM_ADDR(0x20002000);
    struct arabic_surface canvas = {pixels, 256*48, 256, 48, 256, 30};
    for (;;) {
        if (request[0] != 1) continue;
        for (unsigned i=0; i<canvas.size; ++i) pixels[i]=0;
        int result;
        if (request[3]) {
            canvas.baseline = 18;
            result = arabic_paragraph(RAM_ADDR(0x20001100), request[1], &canvas, 24);
        } else {
            canvas.baseline = 30;
            result = arabic_render(RAM_ADDR(0x20001100), request[1], &canvas);
        }
        request[2] = (uint32_t)result;
        __asm__ volatile ("" ::: "memory");
        request[0] = 2;
    }
}
__attribute__((section(".vectors"), used))
const uintptr_t vectors[] = {0x20040000, (uintptr_t)entry};
