# TODO IMPROVEMENTS

> Last updated: 2026-12-26

## Pending Changes

None — all queued items have been implemented and verified.

## Completed (2026-12-26)

- **GitHub Actions CI workflow** — Added `.github/workflows/ci.yml` running host C tests, ASan/UBSan, symbol check, `!PLAT_HOST` syntax check, Python `pack_wav` unit tests, `verify_emu.sh --dry-run`, and `web/index.html` JS check.
- **Zero-crossing & transient-aware auto-slicing mode** — Implemented `screw_dsp_auto_slice_ex()` in `core/screw_dsp.{h,c}` (`CC 23`, `B_SAVE` on `SCR_EDIT`), UI badge (`EVEN`/`TRNS`), snapshot persistence, and host test 18.
- **Stem-style Sample Mute and Drum Mute toggles** — Added `sample_mute` (`CC 24`) and `drum_mute` (`CC 25`) in `core/screw_dsp.{h,c}` and `core/screw_app.{h,c}`, `SMP`/`DRM` badges on `SCR_HOME`/`SCR_FX`, `ScrewModuleBackend.kt` params, and host test 19.
- **Automated `fm1-emu` dual-flash verification script** — Added executable `targets/fm1/verify_emu.sh` covering `uc25hq80` and `p25q80` with `--dry-run` support (never flashes real hardware).
- **QWERTY keyboard auditioning & `.fm1s` preset inspector in Browser WAV Lab** — Added `1–8`/`A–K`/`C`/`B`/`Esc` auditioning (guarded against typing in inputs) and client-side FNV-1a-verified `.fm1s` snapshot inspector in `web/index.html`.
- **32-bit IEEE float WAV, 32-bit PCM & RF64 support in `tools/pack_wav.py`** — Replaced `wave` stdlib with a custom RIFF/RF64 chunk parser plus unit tests in `tools/test_pack_wav.py`.
- **Decode progress indicator & cancel action in `ScrewWavPicker.kt`** — Added a Soot-styled progress dialog with `LinearProgressIndicator`, decoded elapsed/total seconds, and coroutine-linked `CANCEL` button.
- **Wire hardware MIDI input & safe audio-quiesced flash persistence in `targets/fm1/plat_fm1_glue.c`** — Connected exact `fm1-base` `plat_midi_in()`, `plat_store_load()`, and `plat_store_save()` hooks (writes strictly blocked when audio is active).
- **`WAVE_FORMAT_EXTENSIBLE` (`0xFFFE`) & `RF64` support in `Fm1WavStream.h` and `tools/pack_wav.py`** — Added `SubFormat` GUID parsing (PCM + IEEE float) and `ds64` support, with regression tests in both `ScrewModuleHostTest.cpp` and `test_pack_wav.py`.
