# AGENTS.md — Custom Firmware FM-1 (SCREW-1)

## Idea principal y alcance
**SCREW-1** es un sampler groovebox estilo **Chopped & Screwed** para M-VAVE FM-1 (AC791N / pi32v2) diseñado para crear canciones completas de forma rápida e intuitiva:
- Chopper de 16 slices y modo **Full-Song Deck** (hasta 8 min en `juji-synth`/host, 3 s en SRAM de FM-1) con varispeed acoplado (pitch + tempo `50%..125%`, default `74%`).
- 8 FX de performance estilo DJ Screw en las teclas superiores (`Double-Chop 1/2`, `Stutter 1/4/1/8/1/16`, `Tape Brake`, `Reverse Chop`, `Beat Drop`, `Half-Time -1 oct`).
- Capa integrada de 808 y batería (kick sub 808, snare/clap, hi-hat + 16 patrones rítmicos) que se ralentiza/grava automáticamente con el knob Screw.
- 12 bancos de sonido de fábrica sintetizados en enteros + 2 slots de canciones/WAV del usuario (`USER 1`/`USER 2`).
- Secuenciador de 16 pasos (chops + FX + 808) con 16 patrones iniciales, `REC`, modo `AUTO-CHOP`, cuantización, reloj MIDI externo y guardado/carga binario.
- Pantalla `240×240` con estética **Houston Purple Tape**: vinilo/cinta giratoria sincronizada al varispeed, waveform con 16 slices y playhead dorado, banner de FX activo y HUD de 4 perillas.

Fuera de alcance en el MVP: Bluetooth, escritura en flash mientras hay audio activo, uso del core 1, grabación de audio en vivo por línea/micrófono en hardware FM-1.

## Fuentes de verdad (orden de prioridad)
1. Archivos locales del repositorio (`core/`, `SPEC.md`, `targets/`) y la capa de hardware (`felucca-bsp` o `fm1-base`).
2. `https://fm1-dev.github.io/wiki/` para mapa de flash, arranque y comportamiento del AC791N / pi32v2.
3. `aroum/fm1-custom-fw` para utilidades SysEx y flasheo.
4. Referencias de flujo y pantalla: `daviddwlee84/M-VAVE_FM-1`, `cmlarsen/fm1-rocket-os` y `charlesvestal/fm1-reader` (`fm1-screen-reader`).
Si un dato no está en estas fuentes, detente y pregunta en lugar de inventar registros o direcciones.

## Arquitectura y restricciones duras
- Plataforma: JieLi pi32v2 (AC791N). No usar ARM GCC, Rust ni asumir acceso fiable al core 1.
- Toda la lógica (DSP, secuenciador, estado, UI) vive en `core/` en C99/gnu99 puro: sin `malloc`/heap, sin `double`, sin divisiones de 64 bits.
- El acceso a hardware pasa únicamente por `core/plat.h` (`targets/fm1` para dispositivo, `targets/host` para pruebas locales).
- Regiones prohibidas de flash: `0x0000–0x3FFF`, `0xE8000`, `0xFF000` y `BTIF`. Nunca escribir en flash con el audio activo.
- Licencias: código 100% original bajo MIT. No copiar código GPL-3.0 sin consultar.

## Flujo de trabajo obligatorio
1. Lee `SPEC.md` y el estado actual antes de proponer cambios.
2. Implementa y valida primero en `targets/host` (compilación con `-Wdouble-promotion`, pruebas headless, ASan/UBSan y verificación de símbolos con `nm`).
3. Si tocas UI, verifica el render 1:1 a `240×240`.
4. Prueba e integra el módulo `screw` en `juji-synth` (audición, secuenciación, resample y carga de WAV personalizados).
5. Si generas `.fwsc`, pruébalo en `fm1-emu` (contemplando `uc25hq80` y `p25q80`).
6. Nunca ejecutes comandos de flasheo automático al hardware real ni calcules direcciones de flash a mano.

## Declarative UI Copy & Zero-Abbreviation Standard (`declarative-ui-copy`)
Never assume the user knows internal code terminology, developer shorthand, or truncated labels. Every user-facing string (240×240 OLED, Android/Compose UI, Web Guide, CLI help, and error messages) must explain what it is or what it does through plain, declarative language:
1. **Ban Cryptic Abbreviations**: Never expose developer shorthand (`Cfg`, `Ctx`, `Env`, `Del`, `Src`, `Dst`, `Mgr`, `Auth`, `Init`, `Val`, `Param`, `Prop`, `Btn`, `Msg`, `Err`, `Req`, `Res`, `Dir`, `Pkg`, `Repo`, `Sync`, `Prev`, `Curr`) in labels, headers, buttons, table columns, CLI help, or notifications. Write the full, plain word instead.
2. **Use Declarative, Action-Oriented Labels**: Buttons, menu items, and commands must state the exact action and target using a clear verb (e.g., `Load song into User Slot 1`, `Import preset file (.fm1s)`).
3. **Make State, Progress, and Errors Self-Explanatory**: Status indicators and errors must tell the user what happened and what they can do next—never dump raw codes or cryptic abbreviations alone.
4. **Handling Tight Space (240×240 OLED, Mobile)**: Choose a shorter plain-English word (`Edit`, `Steps`, `Drums`, `Banks`, `Brake`, `Slice`) instead of arbitrary truncations; pair compact indicators with full declarative labels in tooltips, status hints, or companion UI.
5. **Allowed Exceptions**: Universally understood formats/units (`JSON`, `CSV`, `WAV`, `MP3`, `M4A`, `OGG`, `FLAC`, `MIDI`, `BPM`, `Hz`, `ms`, `KB`, `MB`, `OK`, `USB`), plus short CLI flags (`-o`) only when paired with a full long flag (`--output`) and plain `--help` description.
6. **Verify Before Finishing**: Scan modified user-facing strings to confirm zero leaked internal variable names/abbreviations, clear action labels, and helpful error/empty states.
