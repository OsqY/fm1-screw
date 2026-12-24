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
