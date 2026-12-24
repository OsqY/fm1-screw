/* SPDX-License-Identifier: MIT
 * Thin glue adapting fm1-base's app_* callbacks to SCREW-1's pure C99 core/.
 * Hardware access stays strictly inside fm1-base / core/plat.h. */
#ifndef PLAT_HOST
#include "screw_app.h"

void app_init(void) {
    screw_init(0x5C4E0001u);
}

void app_frame(void) {
    screw_step_ms();
}

void app_render(int16_t *out_l, int16_t *out_r, uint32_t frames) {
    screw_render_stereo_i16(out_l, out_r, frames);
}

void app_panic(void) {
    screw_all_notes_off();
}
#endif
