#ifndef G2_NOTIFICATION_LABEL_H
#define G2_NOTIFICATION_LABEL_H
#include "layout.h"
struct _lv_obj_t;
extern void lv_label_set_text(struct _lv_obj_t *label, const char *text);
int notification_label_update(struct _lv_obj_t *label, const uint8_t *text, unsigned capacity);
int notification_label_update_width(struct _lv_obj_t *label, const uint8_t *text,
                                    unsigned capacity, unsigned content_width);
static inline unsigned arabic_encode_glyph(uint16_t cp, char *out) {
    if (cp < 128) { out[0] = (char)cp; return 1; }
    if (cp < 2048) {
        out[0] = (char)(0xc0 | (cp >> 6));
        out[1] = (char)(0x80 | (cp & 63));
        return 2;
    }
    out[0] = (char)(0xe0 | (cp >> 12));
    out[1] = (char)(0x80 | ((cp >> 6) & 63));
    out[2] = (char)(0x80 | (cp & 63));
    return 3;
}
#endif
