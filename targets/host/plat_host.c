/* SPDX-License-Identifier: MIT
 * SCREW-1 Host Platform Stub implementing core/plat.h */
#include <stdint.h>
#include <string.h>
#include "plat.h"

static uint32_t g_ms = 0u;
static uint32_t g_buttons = 0u;
static uint32_t g_keys = 0u;
static int32_t  g_enc[NE];
static uint32_t g_master = 3600u;
static uint32_t g_led_btns = 0u;
static uint32_t g_led_keys = 0u;
static int      g_play_red = 0;
static uint16_t g_fb[LCD_W * LCD_H];
static uint32_t g_commits = 0u;

uint32_t plat_ms(void) { return g_ms; }
uint32_t plat_buttons(void) { return g_buttons; }
uint32_t plat_keys(void) { return g_keys; }
int32_t  plat_enc(int role) {
    if (role < 0 || role >= NE) return 0;
    int32_t v = g_enc[role];
    g_enc[role] = 0;
    return v;
}
uint32_t plat_master(void) { return g_master; }
void plat_leds(uint32_t buttons, uint32_t keys) {
    g_led_btns = buttons;
    g_led_keys = keys;
}
void plat_play_red(int red) { g_play_red = red; }
uint16_t *plat_lcd_fb(void) { return g_fb; }
void plat_lcd_commit(void) { g_commits++; }

/* Host test helpers */
void host_set_buttons(uint32_t mask) { g_buttons = mask; }
void host_set_keys(uint32_t mask) { g_keys = mask; }
void host_add_enc(int role, int32_t delta) {
    if (role >= 0 && role < NE) g_enc[role] += delta;
}
void host_tick_ms(void) { g_ms++; }
const uint16_t *host_fb(void) { return g_fb; }
uint32_t host_led_buttons(void) { return g_led_btns; }
uint32_t host_led_keys(void) { return g_led_keys; }
int host_play_red(void) { return g_play_red; }
uint32_t host_commits(void) { return g_commits; }
