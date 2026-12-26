# TODO IMPROVEMENTS

> Last updated: 2026-12-26

## Pending Changes

### Add GitHub Actions CI workflow for host tests, sanitizers, symbol checks, and web validation
- **Category:** Dependency / Tooling
- **Flagged by:** Engenheiro de Software, QA
- **Source:** https://fm1-dev.github.io/wiki/
- **What:** Add `.github/workflows/ci.yml` running `make -C targets/host clean all test sanitize check-symbols` and `node --check` on the extracted `<script>` from `web/index.html` on every push and PR.
- **Where:** `.github/workflows/ci.yml` (new file)
- **Why:** Prevents regressions in `-Wdouble-promotion`, ASan/UBSan cleanliness, zero-heap/no-64-bit-div constraints, and Web Guide JavaScript syntax automatically.
- **Risk:** Low, requires human approval before adding repository CI configuration.
- **Effort:** Low

### Zero-crossing & transient-aware auto-slicing mode
- **Category:** Feature
- **Flagged by:** PM, PO, Dev Sr
- **Source:** https://r-loops.com/ (zero-crossing anti-click slicing) & CHOPBOX OS community feedback
- **What:** Add an optional transient-detection + zero-crossing snap pass when auto-slicing loops/songs so chop boundaries align naturally to drum hits and cross zero amplitude.
- **Where:** `core/screw_dsp.c` (`screw_dsp_auto_slice`), `core/screw_app.c`
- **Why:** Reduces manual trim time in `EDIT` and yields cleaner, punchier boom-bap and vocal chops out of the box.
- **Risk:** Alters default slice positions for users expecting evenly spaced 1/16th chops; should be toggleable (`EVEN` vs `TRANSIENT`).
- **Effort:** Medium

### Stem-style Sample Mute and Drum Mute performance toggles
- **Category:** Feature / UI-UX
- **Flagged by:** PM, UX
- **Source:** CHOPBOX OS / FM-1 community performance feedback
- **What:** Add independent mute toggles for the sample layer vs. the 808/drum layer (e.g., via MIDI CCs and a live HUD indicator on `HOME`/`FX`) so performers can drop drums out/in cleanly without affecting echo tails.
- **Where:** `core/screw_dsp.h`, `core/screw_dsp.c`, `core/screw_app.c`, `core/screw_ui.c`
- **Why:** Classic DJ Screw / boom-bap live performance move that complements `BEAT DROP`.
- **Risk:** Changes control/CC surface and HUD layout; needs user preference on button/CC assignment.
- **Effort:** Low

### Automated `fm1-emu` dual-flash (`uc25hq80` + `p25q80`) verification script
- **Category:** Tooling / QA
- **Flagged by:** Engenheiro de Software, QA
- **Source:** `AGENTS.md` mandatory workflow rule 5
- **What:** Add a helper script in `targets/fm1/` to run generated `.fwsc` images under `fm1-emu` covering both `uc25hq80` and `p25q80` flash chip profiles (without ever flashing real hardware).
- **Where:** `targets/fm1/verify_emu.sh` (new file)
- **Why:** Catches hardware target regressions before any manual hardware test.
- **Risk:** Requires `fm1-emu` and `pi32v2` toolchain installed in the test environment.
- **Effort:** Medium

### QWERTY keyboard auditioning & `.fm1s` preset inspector in Browser WAV Lab
- **Category:** Feature / UI-UX
- **Flagged by:** UX, UI
- **Source:** Web Audio sampler ergonomics
- **What:** Map QWERTY keys (`A–;`, `1–8`) to trigger the 16 slices in `web/index.html` WAV Lab and add a client-side `.fm1s` binary snapshot viewer showing Screw %, bank, slice trims, and pattern grid.
- **Where:** `web/index.html`
- **Why:** Lets users audition chops without clicking each pad with a mouse and inspect shared `.fm1s` preset files directly in the browser.
- **Risk:** New interactive feature surface; needs care not to steal keys while typing in `#refSearch`.
- **Effort:** Medium

### 32-bit IEEE float WAV & RF64 support in `tools/pack_wav.py`
- **Category:** Feature
- **Flagged by:** PO, Dev Sr
- **Source:** Python `wave` stdlib limitation (PCM 8/16/24-bit only)
- **What:** Replace the `wave` stdlib reader in `tools/pack_wav.py` with a lightweight custom RIFF/RF64 chunk parser supporting 32-bit IEEE float WAVs (`wFormatTag == 3`), matching `juji-synth`'s `Fm1WavStream.h`.
- **Where:** `tools/pack_wav.py`
- **Why:** Lets desktop users pack DAW-exported 32-bit float bounces directly into `.h` or `.scw` without re-exporting to 16/24-bit PCM first.
- **Risk:** Custom binary parsing increases surface area; needs fuzz/negative tests mirroring `ScrewModuleHostTest.cpp`.
- **Effort:** Medium

### Decode progress indicator & cancel action for long MP3/FLAC imports in `ScrewWavPicker.kt`
- **Category:** UI-UX
- **Flagged by:** UX, PM
- **Source:** Android `MediaCodec` long-file decoding UX
- **What:** Show an inline progress dialog (percentage/elapsed decoded seconds) with a cancel button while `decodeAudioToMonoWav()` processes long MP3/M4A/FLAC files up to 8 minutes.
- **Where:** `juji-synth/app/src/main/java/com/jujidaw/ui/fm1/ScrewWavPicker.kt`
- **Why:** Prevents users from thinking the import froze during multi-second mobile decoding and lets them abort an accidental selection cleanly.
- **Risk:** Changes the dialog UI flow; needs coroutine cancellation wired cleanly into `MediaCodec` teardown.
- **Effort:** Medium

### Wire hardware MIDI input & safe audio-quiesced flash persistence in `targets/fm1/plat_fm1_glue.c`
- **Category:** Feature / Architecture
- **Flagged by:** Arquiteto de Software, Dev Sr
- **Source:** `AGENTS.md` hardware target rules & `https://fm1-dev.github.io/wiki/`
- **What:** Connect `fm1-base`'s exact hardware MIDI callback (`app_midi`) and audio-quiesced save/load storage callback to `screw_midi_in()`, `screw_state_save()`, and `screw_state_load()` once the target `fm1-base` header signatures are confirmed in the build workspace.
- **Where:** `targets/fm1/plat_fm1_glue.c`
- **Why:** Completes standalone FM-1 hardware integration without touching forbidden flash regions (`0x0000–0x3FFF`, `0xE8000`, `0xFF000`, `BTIF`) or writing flash while audio is active.
- **Risk:** Depends on exact `fm1-base` version signatures; must never invent hardware registers or flash addresses.
- **Effort:** Medium

### Support `WAVE_FORMAT_EXTENSIBLE` (`0xFFFE`) WAVs in `Fm1WavStream.h` and `tools/pack_wav.py`
- **Category:** Feature
- **Flagged by:** UX, PO
- **Source:** Microsoft RIFF `WAVE_FORMAT_EXTENSIBLE` specification
- **What:** Parse the 40-byte `fmt ` extension (`SubFormat` GUID for PCM and IEEE float) in `Fm1WavStream.h` and `tools/pack_wav.py` so multichannel/24-bit/float bounces from DAWs like Reaper, Ableton, and Audition load directly.
- **Where:** `juji-synth/app/src/main/cpp/fm1/Fm1WavStream.h`, `tools/pack_wav.py`
- **Why:** Prevents "failed to load audio file" rejections for valid studio WAV exports that use `audioFormat == 0xFFFE`.
- **Risk:** Slightly increases WAV header parsing surface; pair with negative/malformed chunk unit tests.
- **Effort:** Medium
