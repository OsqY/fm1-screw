/* SPDX-License-Identifier: MIT
 * Thin glue adapting fm1-base's app_* callbacks to SCREW-1's pure C99 core/.
 * Hardware access stays strictly inside fm1-base / core/plat.h.
 *
 * Flash safety rules:
 * - Never write forbidden regions: 0x0000-0x3FFF, 0xE8000, 0xFF000, BTIF.
 * - Never write flash while audio is active (guarded by app_screw_save_if_quiet). */
#ifndef PLAT_HOST
#include <stddef.h>
#include <stdint.h>
#include "screw_app.h"

/* Exact fm1-base platform hooks (verified from fm1-base/base/include/plat.h) */
extern int plat_midi_in(uint32_t *pkt, int *port);
extern int plat_store_load(uint32_t obj, void *dst, uint32_t max);
extern int plat_store_save(uint32_t obj, const void *src, uint32_t len);

#define SCREW_STORE_OBJ_STATE 0u
#define SCREW_STORE_MAX_BYTES 3840u

PLAT_SPARE static uint8_t g_store_buf[SCREW_STORE_MAX_BYTES];

void app_init(void) {
    screw_init(0x5C4E0001u);
    /* Restore saved state during boot before audio interrupts start */
    int n = plat_store_load(SCREW_STORE_OBJ_STATE, g_store_buf, (uint32_t)sizeof(g_store_buf));
    if (n > 0) {
        (void)screw_state_load(g_store_buf, (size_t)n);
    }
}

void app_frame(void) {
    uint32_t pkt = 0u;
    int port = 0;
    int i;
    /* Drain up to 16 pending USB/TRS MIDI packets per frame */
    for (i = 0; i < 16 && plat_midi_in(&pkt, &port); i++) {
        uint8_t status = (uint8_t)((pkt >> 8) & 0xFFu);
        uint8_t d1 = (uint8_t)((pkt >> 16) & 0xFFu);
        uint8_t d2 = (uint8_t)((pkt >> 24) & 0xFFu);
        if (status != 0u) {
            screw_midi_in(status, d1, d2);
        }
    }
    screw_step_ms();
}

void app_render(int16_t *out_l, int16_t *out_r, uint32_t frames) {
    screw_render_stereo_i16(out_l, out_r, frames);
}

void app_panic(void) {
    screw_all_notes_off();
}

/* Safe flash persistence: only writes when audio transport and voices are quiet */
int app_screw_save_if_quiet(void) {
    if (screw_is_playing() || screw_voices_sounding() != 0u) {
        return -1;
    }
    size_t sz = screw_state_save(g_store_buf, sizeof(g_store_buf));
    if (sz == 0u || sz > sizeof(g_store_buf)) {
        return -2;
    }
    return plat_store_save(SCREW_STORE_OBJ_STATE, g_store_buf, (uint32_t)sz);
}

void app_backup_flush(void) {
    (void)app_screw_save_if_quiet();
}
#endif
