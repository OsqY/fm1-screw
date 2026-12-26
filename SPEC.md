# SCREW-1 Specification

## Overview
**SCREW-1** is a standalone MIT-licensed Chopped & Screwed sampler groovebox for the M-VAVE FM-1 (JieLi AC791N / pi32v2) and host DAW environments (`juji-synth`).

## Audio & Memory Budget
- Internal sample buffer rate: `22050 Hz` mono `int16_t`
- Output render rate: `44100 Hz` stereo `int16_t` (block size: `64` frames)
- Sample capacity (`SCREW_USER_MAX_SAMPLES`):
  - **FM-1 target**: `65536` samples (`128 KiB` in `.pool` SRAM; ~3.0 s dry / ~4.25 s at 70% screw speed)
  - **Host / `juji-synth` (`SCREW_HOST_LARGE_BUF`)**: `10584000` samples (`8 full minutes` dry @ 22050 Hz / ~10.8 min at 74% screw speed; factory buffer stays `128 KiB`)
- **Full-Song Mode (`SONG MODE`)**: Auto-activates whenever a user sample exceeds 10 seconds (`220500` samples). Pressing `PLAY` plays the entire track continuously with `MM:SS/MM:SS` timecode; keys `1..16` become click-free **cue jumps** (playback keeps moving forward), keys `17..24` apply live DJ Screw FX, and keys `25..27` trigger 808/Snare/Hat overlays. Cycle manually via `B_SEL` (`CHOP Q:ON` → `CHOP FREE` → `MELO` → `SONG DECK`) or MIDI `CC 22`.
- Slip / stutter ring buffer: `22050` samples (`44.1 KiB` in `.pool`)
- Stereo Tape Echo delay lines: `L = 16384`, `R = 12288` samples (`57.3 KiB` in `.pool`)
- Strictly fixed-size static storage: **zero heap allocation**, **zero `double`**, **zero 64-bit divisions**.

## Sample Sources
- **Factory Banks `0..11`** (deterministically synthesized in pure integer C99):
  0. `PURPLE RHODES` — Warm minor-9th electric piano chords (Dm9 -> Bbmaj7 -> Gm9 -> A7alt)
  1. `HOUSTON BRASS` — Detuned brass-pad stabs & G-minor swell with bass hits
  2. `MEMPHIS BELLS` — Dark minor arpeggiated FM bells over deep pedal bass
  3. `G-FUNK LEAD` — High portamento-style lead melody + funky bassline
  4. `CHOPPED CHOIR` — Lush vowel-filtered chord swells (Aah -> Ooh)
  5. `DUSTY BREAK` — Synthesized boom-bap drum break + warm chord stabs
  6. `SOUTH ORGAN` — Warm B3 gospel/soul drawbar chords with rotary Leslie tremolo
  7. `SCREW GUITAR` — Plucked Fm arpeggiated guitar with decaying bright overtones
  8. `PHONK COWBELL` — Classic Memphis metallic dual-square melody over minor sub
  9. `SOUL STRINGS` — Lush detuned bowed string ensemble swell
  10. `TRUNK BASS` — Heavy gliding Houston slab Reese/sub-bass riff
  11. `VINYL PIANO` — Dusty detuned lo-fi upright piano chords with tape warmth
- **User WAV/Song Slots `12..13`** (`USER 1`, `USER 2`):
  - Loadable at runtime on host / `juji-synth` via `screw_load_user_sample()`
  - On FM-1 hardware, use `tools/pack_wav.py` to convert 8/16/24-bit WAV files into 22050 Hz mono 16-bit C headers or raw `.scw` packs.

## Control Map

### Top Encoders
- `EN_SELECT`: Screw Speed (`50%..125%`, default `74%`)
- `EN_ALGO`: Sample Bank (`0..11` factory, `12..13` User WAV/Song 1/2)
- `EN_PRESET`: Chop Pattern (`0..15`)

### Performance Encoders (`EN_K1..K4`, per screen)
- **HOME**: `K1` Tape LP/Warmth, `K2` Chop Size (`1/1`, `1/2`, `1/4`, `1/8`, `1/16`, `TRIP`), `K3` 808/Drum Mix, `K4` Syrup Verb/Wash
- **EDIT**: `K1` Slice Start, `K2` Slice End, `K3` Slice Fine Pitch (`-12..+12` st), `K4` Slice Reverse/Gain
- **ENV**: `K1` 808 Decay, `K2` 808 Tune, `K3` Tape Wow/Flutter, `K4` 12-bit Crunch
- **FX**: `K1` Brake Speed, `K2` Vinyl Crackle, `K3` Echo Feedback, `K4` Echo Time
- **SEQ**: `K1` Step Cursor (`0..15`), `K2` Step Slice (`OFF`, `1..16`), `K3` Step FX (`NONE`..`HALF`), `K4` Step Drums (`K`/`S`/`H`/`R` bitmask). On `SEQ` while stopped: keys `25..27` toggle Kick/Snare/Hat on the cursor step, and `B_SAVE` clears the step.

### 27 Keys (`F3..G5`)
- `0..15`: Trigger Slices `1..16` (monophonic choke + live `REC`)
- `16`: Double-Chop `1/2`
- `17`: Stutter `1/4`
- `18`: Stutter `1/8`
- `19`: Stutter `1/16`
- `20`: Tape Brake (smooth dive to stop & spin back up)
- `21`: Reverse Chop
- `22`: Beat Drop (mutes sample, rings drums & echo)
- `23`: Half-Time (`-1 oct` dive)
- `24`: 808 Boom
- `25`: Screw Snare
- `26`: Hi-Hat

### 14 Buttons
- `B_HOME`: Home screen (Spinning Vinyl + Waveform + 4-knob HUD)
- `B_EDIT`: Slice Editor screen (zoomed waveform + start/end brackets)
- `B_ENV`: 808 & Tape Texture screen
- `B_FX`: Brake, Crackle & Echo screen
- `B_SEQ`: 16-step Chop/FX/808 Sequencer matrix
- `B_GLO`: Bank manager, User WAV slot status & memory stats
- `B_PLAY`: Toggle playback
- `B_REC`: Toggle live step recording
- `B_ARP`: Toggle `AUTO-CHOP` (automatic beat-synced chops on beats 3 & 4)
- `B_SEL`: Cycle mode: `CHOP Q:ON` → `CHOP FREE` → `MELO` (chromatic `0..+15 st` keyboard on active slice) → `SONG DECK`
- `B_LFO`: Toggle Tape Wow/Flutter modulation
- `B_SAVE`: Auto-slice active sample into 16 equal chops (on `SEQ` screen: clears cursor step)
- `B_OCTDN` / `B_OCTUP`: Shift Screw speed `-5%` / `+5%`

## MIDI Mapping
- Notes `36..51`: Slices `1..16`
- Notes `52..59`: 8 Screw Performance FX (`CHP2`, `STUT4`, `STUT8`, `STUT16`, `BRAKE`, `REV`, `DROP`, `HALF`)
- Notes `60..62`: 808 Boom, Screw Snare, Hi-Hat
- Program Change `0..15`: Load Chop Pattern `1..16`
- Control Change:
  - `CC 16`: Screw Speed (`50..125%`)
  - `CC 74`: Tape LP / Warmth
  - `CC 17`: Chop Size
  - `CC 7`: 808 / Drum Mix
  - `CC 91`: Syrup Verb / Echo Mix
  - `CC 18`: Tape Wow / Flutter
  - `CC 19`: 12-bit Crunch
  - `CC 94`: Echo Feedback
  - `CC 93`: Echo Time
  - `CC 72`: 808 Decay
  - `CC 20`: Brake Speed
  - `CC 21`: Vinyl Crackle
  - `CC 22`: Mode (`0..42` = CHOP loop mode, `43..84` = MELO chromatic keyboard mode, `85..127` = SONG full-track deck mode)
  - `CC 23`: Slice Mode (`0..63` = `EVEN`, `64..127` = `TRANSIENT` + zero-crossing snap)
  - `CC 24`: Sample Mute (`0..63` = ON, `64..127` = MUTE sample chopper while drums/echo ring)
  - `CC 25`: Drum Mute (`0..63` = ON, `64..127` = MUTE 808/snare/hat layer)
- System Realtime: `0xF8` (24 PPQN clock), `0xFA` (Start), `0xFC` (Stop)

## 240×240 Visual Palette — Houston Purple Tape
| Token | Hex | RGB565 | Usage |
|---|---|---|---|
| `COL_BG` | `#12061E` | `0x1023` | Deep syrup background |
| `COL_PANEL` | `#240D3A` | `0x2067` | Cards & panels |
| `COL_BORDER` | `#4B2173` | `0x490E` | 1px hairlines |
| `COL_VIOLET` | `#B84CFF` | `0xBA7F` | Waveform & active highlights |
| `COL_MAGENTA` | `#FF4FD8` | `0xFA7B` | Chop/FX flash banner & end bracket |
| `COL_GOLD` | `#F2C14E` | `0xF609` | Playhead, headers, vinyl label, slice ticks |
| `COL_TEXT` | `#E8D8FF` | `0xEEDF` | Primary crisp text |
| `COL_DIM` | `#8C72AA` | `0x8B95` | Secondary labels |
| `COL_MINT` | `#5CF2B8` | `0x5F97` | Play active badge |
| `COL_RED` | `#FF4769` | `0xFA2D` | Record active badge |

## Binary State Format
Compact deterministic snapshot (< 4 KiB):
- Magic: `'S','C','W','1'` (4 bytes)
- Version: `uint16_t` (`1`)
- Payload size: `uint16_t`
- Checksum: `uint32_t` (FNV-1a 32-bit over payload)
- Payload: all global params, 16 slice configs, 16 patterns (16 steps each), active bank/pattern/screen/mode/slice-mode/mute indices (`2,672` bytes total).
