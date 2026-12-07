/* Captures the setter argument in a caller-owned 768-byte test buffer. */
#include "notification_label.h"
void lv_label_set_text(struct _lv_obj_t *label, const char *text) {
    char *dest = (char *)label;
    do { *dest++ = *text; } while (*text++);
}
