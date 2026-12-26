# SCREW-1 FM-1 Target (`targets/fm1`)

This folder wires `core/` to `fm1-base` for the JieLi AC791N (`pi32v2`) M-VAVE FM-1.

## Build & Safety Rules
1. Use the `pi32v2` toolchain provided by `fm1-base` / `felucca-bsp` (never ARM GCC or Rust).
2. Keep `SCREW_HOST_LARGE_BUF` **undefined** so `SCREW_MAX_SAMPLES = 65536` (`128 KiB` `.pool`).
3. Never touch forbidden flash regions (`0x0000–0x3FFF`, `0xE8000`, `0xFF000`, `BTIF`).
4. Never write flash while audio is active.
5. Before flashing real hardware, verify the generated `.fwsc` in `fm1-emu` against both `uc25hq80` and `p25q80` flash chips using:
   ```bash
   ./verify_emu.sh path/to/screw1.fwsc
   ```
   (Use `--dry-run` to validate arguments in environments without `fm1-emu`.)
6. Never run automated flashing scripts without explicit manual confirmation.
