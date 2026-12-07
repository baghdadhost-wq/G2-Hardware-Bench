#include "notification_label.h"

/* The LVGL setter copies its argument before returning. The diagnostic links
 * against the stock setter; a source build can use its ordinary LVGL symbol. */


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
        n += arabic_encode_glyph(glyphs[i], (char *)visual + n);
    }
    visual[n] = 0;
    lv_label_set_text(label, (const char *)visual);
    return 0;
}
