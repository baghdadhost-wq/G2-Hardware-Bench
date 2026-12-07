#include "layout.h"

/* The LVGL setter copies its argument before returning. The diagnostic links
 * against the stock setter; a source build can use its ordinary LVGL symbol. */
struct _lv_obj_t;
extern void lv_label_set_text(struct _lv_obj_t *label, const char *text);

int notification_label_update(struct _lv_obj_t *label, const uint8_t *text,
                              unsigned field_capacity) {
    if (!label || !text || !field_capacity || field_capacity > 512) return -1;
    unsigned length = 0;
    int ascii = 1;
    while (length < field_capacity && text[length]) {
        if (text[length++] >= 128) ascii = 0;
    }
    if (length == field_capacity) return -2;
    if (ascii) {
        lv_label_set_text(label, (const char *)text);
        return 0;
    }

    uint16_t glyphs[64];
    int count = arabic_layout(text, length, glyphs, 64);
    if (count < 0) return count;
    uint8_t visual[3 * 64 + 1];
    unsigned n = 0;
    for (int i = 0; i < count; ++i) {
        unsigned cp = glyphs[i];
        if (cp < 128) {
            visual[n++] = (uint8_t)cp;
        } else if (cp < 2048) {
            visual[n++] = (uint8_t)(0xc0 | (cp >> 6));
            visual[n++] = (uint8_t)(0x80 | (cp & 63));
        } else {
            visual[n++] = (uint8_t)(0xe0 | (cp >> 12));
            visual[n++] = (uint8_t)(0x80 | ((cp >> 6) & 63));
            visual[n++] = (uint8_t)(0x80 | (cp & 63));
        }
    }
    visual[n] = 0;
    lv_label_set_text(label, (const char *)visual);
    return 0;
}
