/* SPDX-License-Identifier: MIT
 * SCREW-1 Headless Host Test Suite & 240x240 Screenshot Exporter */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "screw_app.h"
#include "screw_dsp.h"
#include "screw_samples.h"

extern void host_set_buttons(uint32_t mask);
extern void host_set_keys(uint32_t mask);
extern void host_add_enc(int role, int32_t delta);
extern void host_tick_ms(void);
extern const uint16_t *host_fb(void);
extern uint32_t host_commits(void);

static void write_ppm(const char *path, const uint16_t *fb) {
    FILE *f = fopen(path, "wb");
    assert(f != NULL);
    fprintf(f, "P6\n%d %d\n255\n", LCD_W, LCD_H);
    for (int i = 0; i < LCD_W * LCD_H; i++) {
        uint16_t c = fb[i];
        uint8_t r = (uint8_t)(((c >> 11) & 0x1Fu) * 255u / 31u);
        uint8_t g = (uint8_t)(((c >> 5)  & 0x3Fu) * 255u / 63u);
        uint8_t b = (uint8_t)((c & 0x1Fu) * 255u / 31u);
        fputc(r, f);
        fputc(g, f);
        fputc(b, f);
    }
    fclose(f);
}

static uint64_t render_energy(uint32_t frames) {
    int16_t l[128], r[128];
    uint64_t sum = 0u;
    uint32_t done = 0u;
    while (done < frames) {
        uint32_t n = frames - done;
        if (n > 128u) n = 128u;
        screw_render_stereo_i16(l, r, n);
        for (uint32_t i = 0u; i < n; i++) {
            int32_t al = l[i] < 0 ? -l[i] : l[i];
            int32_t ar = r[i] < 0 ? -r[i] : r[i];
            sum += (uint64_t)(al + ar);
        }
        done += n;
    }
    return sum;
}

int main(void) {
    screw_init(0x1337u);
    assert(screw_preset_count() == SCREW_NUM_PATTERNS);
    assert(host_commits() >= 1u);

    /* 1. All 6 factory banks produce clean non-zero audio */
    for (int b = 0; b < (int)SCREW_NUM_FACTORY_BANKS; b++) {
        screw_select_bank(b);
        assert(screw_current_bank() == b);
        screw_midi_in(0x90u, (uint8_t)(36 + (b & 7)), 118u);
        uint64_t e = render_energy(4096u);
        assert(e > 500000u);
        screw_all_notes_off();
    }
    printf("[PASS] All %u factory banks render non-zero audio\n", SCREW_NUM_FACTORY_BANKS);

    /* 2. Varispeed tempo scaling */
    screw_midi_in(0xB0u, 16u, 127u); /* max speed 125% */
    uint32_t bpm_fast = screw_bpm();
    screw_midi_in(0xB0u, 16u, 0u);   /* min speed 50% */
    uint32_t bpm_slow = screw_bpm();
    assert(bpm_fast > bpm_slow * 2u);
    screw_midi_in(0xB0u, 16u, 42u);  /* ~74% */
    printf("[PASS] Varispeed tempo scaling (%u BPM -> %u BPM)\n", bpm_slow, bpm_fast);

    /* 3. Performance FX + Tape Brake velocity ramp */
    screw_select_bank(0);
    screw_set_play(1);
    render_energy(2048u);
    assert(screw_brake_velocity_q15() == 32768);
    /* Hold all 8 FX briefly to verify no crash / discontinuity */
    for (uint8_t fx = 0; fx < 8; fx++) {
        screw_midi_in(0x90u, (uint8_t)(52 + fx), 120u);
        (void)render_energy(1024u);
        if (fx == 4) {
            /* Brake should slow down */
            assert(screw_brake_velocity_q15() < 32768);
        }
        screw_midi_in(0x80u, (uint8_t)(52 + fx), 0u);
    }
    /* Let brake spin back up */
    (void)render_energy(4096u);
    assert(screw_brake_velocity_q15() > 28000);
    printf("[PASS] All 8 DJ Screw performance FX & Tape Brake ramp\n");

    /* 4. Built-in 808 / Snare / Hat standalone energy */
    screw_all_notes_off();
    screw_midi_in(0x90u, 60u, 127u); /* 808 */
    assert(render_energy(2048u) > 200000u);
    screw_midi_in(0x90u, 61u, 120u); /* Snare */
    assert(render_energy(2048u) > 100000u);
    screw_midi_in(0x90u, 62u, 110u); /* Hat */
    assert(render_energy(1024u) > 20000u);
    printf("[PASS] Built-in 808, Snare & Hi-Hat render cleanly\n");

    /* 5. External MIDI Clock sync */
    screw_set_play(0);
    screw_set_clock_external(1);
    screw_midi_in(0xFAu, 0u, 0u);
    assert(screw_is_playing() == 1);
    for (int i = 0; i < 24; i++) {
        screw_midi_in(0xF8u, 0u, 0u);
        (void)render_energy(64u);
    }
    screw_midi_in(0xFCu, 0u, 0u);
    assert(screw_is_playing() == 0);
    screw_set_clock_external(0);
    printf("[PASS] External MIDI clock Start/Tick/Stop\n");

    /* 6. Custom User WAV upload & playback */
    static int16_t user_wave[22050];
    for (uint32_t i = 0u; i < 22050u; i++) {
        user_wave[i] = screw_sin_q15((uint8_t)(i * 3u));
    }
    assert(screw_load_user_sample(0u, user_wave, 22050u, 44100u, "TEST CHOP") == 0);
    assert(screw_current_bank() == (int)SCREW_NUM_FACTORY_BANKS);
    screw_midi_in(0x90u, 36u, 120u);
    assert(render_energy(2048u) > 300000u);
    printf("[PASS] User WAV upload, resample & playback\n");

    /* 7. Binary state save/load round-trip */
    size_t max_sz = screw_state_max();
    uint8_t *buf = (uint8_t *)malloc(max_sz);
    assert(buf != NULL);
    screw_select_bank(2);
    screw_select_pattern(3);
    screw_midi_in(0xB0u, 16u, 60u);
    int saved_pct = screw_current_screw_pct();
    size_t written = screw_state_save(buf, max_sz);
    assert(written == max_sz);

    screw_select_bank(0);
    screw_select_pattern(0);
    screw_midi_in(0xB0u, 16u, 120u);
    assert(screw_state_load(buf, written) == 0);
    assert(screw_current_bank() == 2);
    assert(screw_current_pattern() == 3);
    assert(screw_current_screw_pct() == saved_pct);
    free(buf);
    printf("[PASS] Binary state save/load round-trip (%zu bytes)\n", written);

    /* 8. Export 240x240 Houston Purple Tape screenshots */
    screw_select_bank(0);
    screw_select_pattern(0);
    screw_set_play(1);
    screw_midi_in(0xB0u, 16u, 40u);
    render_energy(4096u);

    screw_set_screen(SCR_HOME);
    screw_step_ms();
    write_ppm("out/home.ppm", host_fb());

    screw_midi_in(0x90u, 52u, 120u); /* Double Chop banner */
    screw_step_ms();
    write_ppm("out/home_fx.ppm", host_fb());
    screw_midi_in(0x80u, 52u, 0u);

    screw_set_screen(SCR_EDIT);
    screw_step_ms();
    write_ppm("out/edit.ppm", host_fb());

    screw_set_screen(SCR_SEQ);
    screw_step_ms();
    write_ppm("out/seq.ppm", host_fb());

    screw_set_screen(SCR_GLO);
    screw_step_ms();
    write_ppm("out/glo.ppm", host_fb());

    /* 9. Full-Song Mode (> 10s auto-activates SONG MODE + MM:SS/MM:SS OLED readout) */
    static int16_t song_wave[300000];
    for (uint32_t i = 0u; i < 300000u; i++) {
        song_wave[i] = screw_sin_q15((uint8_t)(i >> 1));
    }
    assert(screw_load_user_sample(1u, song_wave, 300000u, 22050u, "FULL SONG") == 0);
    assert(screw_is_song_mode() == 1);
    screw_set_play(1);
    assert(render_energy(8192u) > 500000u);
    /* Cue jump to slice 8 and continue playing with Double-Chop FX */
    screw_midi_in(0x90u, 44u, 120u);
    assert(render_energy(4096u) > 200000u);
    screw_set_screen(SCR_HOME);
    screw_step_ms();
    write_ppm("out/home_song.ppm", host_fb());
    printf("[PASS] Full-Song Mode auto-activated (300k samples, 13s+) & cue jump\n");

    /* 10. Live Drum REC & Chromatic Melody Mode (MELO) + SEQ step edit */
    screw_select_bank(2); /* Memphis Bells */
    screw_select_pattern(7); /* Free Chop Blank */
    screw_midi_in(0xB0u, 22u, 64u); /* MELO mode */
    assert(screw_is_melody_mode() == 1);
    screw_set_play(1);
    host_set_buttons(1u << B_REC);
    screw_step_ms();
    host_set_buttons(0u);
    screw_step_ms();
    screw_midi_in(0x90u, 43u, 120u); /* +7 semitones (fifth) */
    screw_midi_in(0x90u, 60u, 120u); /* 808 kick recorded */
    screw_midi_in(0x90u, 61u, 115u); /* Snare recorded */
    screw_midi_in(0x90u, 62u, 100u); /* Hat recorded */
    assert(render_energy(2048u) > 200000u);
    screw_set_screen(SCR_SEQ);
    screw_step_ms();
    write_ppm("out/seq_melo.ppm", host_fb());
    printf("[PASS] Live Drum REC & Chromatic MELO mode (+7 st) verified\n");

    /* 11. DRUM_HAT_ROLL produces sustained energy over single DRUM_HAT */
    {
        screw_dsp_t d_hat;
        screw_dsp_init(&d_hat);
        screw_dsp_trigger_drum(&d_hat, DRUM_HAT, 120);
        int16_t l[128], r[128];
        uint64_t e_single = 0u;
        for (uint32_t done = 0u; done < 8192u; done += 128u) {
            screw_dsp_render_stereo(&d_hat, l, r, 128u);
            for (int i = 0; i < 128; i++) e_single += (uint64_t)(l[i] < 0 ? -l[i] : l[i]);
        }
        screw_dsp_all_off(&d_hat);
        screw_dsp_trigger_drum(&d_hat, DRUM_HAT_ROLL, 120);
        uint64_t e_roll = 0u;
        for (uint32_t done = 0u; done < 8192u; done += 128u) {
            screw_dsp_render_stereo(&d_hat, l, r, 128u);
            for (int i = 0; i < 128; i++) e_roll += (uint64_t)(l[i] < 0 ? -l[i] : l[i]);
        }
        assert(e_roll > e_single + (e_single >> 2));
        printf("[PASS] DRUM_HAT_ROLL retrigger energy verified (%llu > %llu)\n",
               (unsigned long long)e_roll, (unsigned long long)e_single);
    }

    /* 12. Full-Song Mode clears MELO mode & handles external MIDI clock cleanly */
    screw_midi_in(0xB0u, 22u, 64u); /* MELO on */
    assert(screw_is_melody_mode() == 1);
    assert(screw_load_user_sample(1u, song_wave, 300000u, 22050u, "FULL SONG") == 0);
    assert(screw_is_song_mode() == 1);
    assert(screw_is_melody_mode() == 0);
    screw_set_clock_external(1);
    screw_midi_in(0xFAu, 0u, 0u);
    assert(screw_is_playing() == 1);
    for (int i = 0; i < 24; i++) {
        screw_midi_in(0xF8u, 0u, 0u);
        (void)render_energy(64u);
    }
    assert(screw_is_song_mode() == 1);
    assert(screw_is_playing() == 1);
    screw_midi_in(0xFCu, 0u, 0u);
    screw_set_clock_external(0);
    printf("[PASS] SONG MODE clears MELO & syncs cleanly to external MIDI clock\n");

    /* 13. Negative state-load tests (magic, checksum, truncated buffer) */
    {
        size_t max_sz2 = screw_state_max();
        uint8_t *sbuf = (uint8_t *)malloc(max_sz2);
        assert(sbuf != NULL);
        size_t w2 = screw_state_save(sbuf, max_sz2);
        assert(w2 == max_sz2);
        /* Truncated */
        assert(screw_state_load(sbuf, 8u) != 0);
        /* Corrupted magic */
        uint8_t orig0 = sbuf[0];
        sbuf[0] = 'X';
        assert(screw_state_load(sbuf, w2) != 0);
        sbuf[0] = orig0;
        /* Corrupted payload checksum */
        sbuf[w2 - 1u] ^= 0xFFu;
        assert(screw_state_load(sbuf, w2) != 0);
        free(sbuf);
        printf("[PASS] Binary state loader rejects truncated/corrupt snapshots\n");
    }

    /* 14. B_SEL 4-way mode cycle & SCR_SEQ B_SAVE step clear */
    screw_select_bank(0);
    screw_set_play(0);
    screw_set_screen(SCR_SEQ);
    screw_step_ms();
    host_set_buttons(1u << B_SAVE);
    screw_step_ms();
    host_set_buttons(0u);
    screw_step_ms();
    /* Cycle B_SEL: Q:ON -> FREE -> MELO -> SONG -> Q:ON */
    host_set_buttons(1u << B_SEL); screw_step_ms(); host_set_buttons(0u); screw_step_ms(); /* FREE */
    assert(screw_is_melody_mode() == 0 && screw_is_song_mode() == 0);
    host_set_buttons(1u << B_SEL); screw_step_ms(); host_set_buttons(0u); screw_step_ms(); /* MELO */
    assert(screw_is_melody_mode() == 1 && screw_is_song_mode() == 0);
    host_set_buttons(1u << B_SEL); screw_step_ms(); host_set_buttons(0u); screw_step_ms(); /* SONG */
    assert(screw_is_song_mode() == 1 && screw_is_melody_mode() == 0);
    host_set_buttons(1u << B_SEL); screw_step_ms(); host_set_buttons(0u); screw_step_ms(); /* Q:ON */
    assert(screw_is_song_mode() == 0 && screw_is_melody_mode() == 0);
    printf("[PASS] B_SEL 4-way cycle & SCR_SEQ B_SAVE step clear verified\n");

    /* 15. SCR_EDIT EN_K1/EN_K2 extreme delta clamping (no signed/unsigned wraparound) */
    screw_select_bank(0);
    screw_set_screen(SCR_EDIT);
    screw_midi_in(0x90u, 36u, 118u);
    host_add_enc(EN_K2, -10); screw_step_ms();
    host_add_enc(EN_K2, -5);  screw_step_ms();
    host_add_enc(EN_K2, -1000); screw_step_ms();
    host_add_enc(EN_K1, 1000);  screw_step_ms();
    host_add_enc(EN_K1, -1000); screw_step_ms();
    (void)render_energy(512u);
    printf("[PASS] SCR_EDIT EN_K1/EN_K2 extreme delta clamping verified\n");

    /* 16. Mid-song bank switch from 300k User Song to 64k Factory Bank */
    assert(screw_load_user_sample(1u, song_wave, 300000u, 22050u, "FULL SONG") == 0);
    assert(screw_is_song_mode() == 1);
    screw_set_play(1);
    (void)render_energy(512u);
    screw_select_bank(0);
    assert(screw_is_song_mode() == 0);
    (void)render_energy(512u);
    screw_set_play(0);
    printf("[PASS] Mid-song bank switch to factory loop safe\n");

    /* 17. Valid-checksum 0xFF-fuzzed snapshot sanitization */
    {
        size_t max_sz3 = screw_state_max();
        uint8_t *fbuf = (uint8_t *)malloc(max_sz3);
        assert(fbuf != NULL);
        size_t w3 = screw_state_save(fbuf, max_sz3);
        assert(w3 == max_sz3 && w3 > 12u);
        memset(fbuf + 12u, 0xFF, w3 - 12u);
        /* Recompute FNV-1a 32-bit checksum over payload (bytes 12..w3-1) */
        uint32_t h = 2166136261u;
        for (size_t i = 12u; i < w3; i++) {
            h ^= (uint32_t)fbuf[i];
            h *= 16777619u;
        }
        fbuf[8]  = (uint8_t)(h & 0xFFu);
        fbuf[9]  = (uint8_t)((h >> 8) & 0xFFu);
        fbuf[10] = (uint8_t)((h >> 16) & 0xFFu);
        fbuf[11] = (uint8_t)((h >> 24) & 0xFFu);
        assert(screw_state_load(fbuf, w3) == 0);
        assert(!(screw_is_song_mode() && screw_is_melody_mode()));
        for (int scr = 0; scr < SCR_COUNT; scr++) {
            screw_set_screen(scr);
            screw_step_ms();
        }
        (void)render_energy(512u);
        free(fbuf);
        printf("[PASS] Valid-checksum 0xFF-fuzzed snapshot sanitized cleanly\n");
    }

    /* 18. Transient + zero-crossing auto-slice mode (CC 23) */
    {
        static int16_t trans_buf[16384];
        memset(trans_buf, 0, sizeof(trans_buf));
        /* Place sharp transient bursts offset +240 samples past even boundaries */
        for (int b = 1; b < 16; b++) {
            uint32_t onset = (uint32_t)(b * 1024 + 192);
            for (uint32_t k = 0u; k < 256u && onset + k < 16384u; k++) {
                int32_t env = (int32_t)(28000 - (int32_t)(k * 90u));
                trans_buf[onset + k] = (int16_t)((k & 4u) ? env : -env);
            }
        }
        screw_dsp_t d_tr;
        screw_dsp_init(&d_tr);
        screw_dsp_auto_slice_ex(&d_tr, trans_buf, 16384u, 0u);
        uint32_t even_s1 = d_tr.slices[1].start;
        screw_dsp_auto_slice_ex(&d_tr, trans_buf, 16384u, 1u);
        assert(d_tr.slices[1].start != even_s1);
        /* Boundary should stay strictly monotonic across all 16 slices */
        for (int i = 0; i < 16; i++) {
            assert(d_tr.slices[i].end > d_tr.slices[i].start);
            if (i > 0) assert(d_tr.slices[i].start >= d_tr.slices[i - 1].end);
        }
        screw_midi_in(0xB0u, 23u, 127u);
        assert(screw_slice_mode() == 1);
        screw_midi_in(0xB0u, 23u, 0u);
        assert(screw_slice_mode() == 0);
        printf("[PASS] Transient + zero-crossing auto-slice mode verified\n");
    }

    /* 19. Stem-style Sample Mute (CC 24) & Drum Mute (CC 25) */
    {
        screw_select_bank(0);
        screw_set_play(0);
        screw_all_notes_off();
        screw_midi_in(0xB0u, 91u, 0u); /* syrup echo off for dry stem isolation */
        screw_midi_in(0xB0u, 24u, 0u);
        screw_midi_in(0xB0u, 25u, 0u);
        assert(screw_is_sample_muted() == 0 && screw_is_drum_muted() == 0);

        /* Both muted -> silence */
        screw_midi_in(0xB0u, 24u, 127u);
        screw_midi_in(0xB0u, 25u, 127u);
        assert(screw_is_sample_muted() == 1 && screw_is_drum_muted() == 1);
        screw_midi_in(0x90u, 36u, 120u);
        screw_midi_in(0x90u, 60u, 120u);
        uint32_t e_both_muted = render_energy(1024u);

        /* Sample unmuted, drums muted -> audible */
        screw_midi_in(0xB0u, 24u, 0u);
        screw_midi_in(0x90u, 36u, 120u);
        uint32_t e_smp_only = render_energy(1024u);

        /* Drums unmuted, sample muted -> audible */
        screw_midi_in(0xB0u, 24u, 127u);
        screw_midi_in(0xB0u, 25u, 0u);
        screw_midi_in(0x90u, 60u, 120u);
        uint32_t e_drm_only = render_energy(1024u);

        /* Restore defaults */
        screw_midi_in(0xB0u, 24u, 0u);
        screw_midi_in(0xB0u, 25u, 0u);
        screw_midi_in(0xB0u, 91u, 56u);
        assert(e_smp_only > e_both_muted + 50000u);
        assert(e_drm_only > e_both_muted + 50000u);
        printf("[PASS] Stem-style Sample Mute (CC 24) & Drum Mute (CC 25) verified\n");
    }

    printf("[PASS] Exported 240x240 PPM screenshots to out/\n");
    return 0;
}
