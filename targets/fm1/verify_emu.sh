#!/usr/bin/env bash
# Verify a SCREW-1 .fwsc image under fm1-emu against BOTH uc25hq80 and p25q80 flash profiles.
# NEVER flashes real hardware.
set -euo pipefail

FM1_EMU="${FM1_EMU:-fm1-emu}"
EMU_TIMEOUT_SEC="${EMU_TIMEOUT_SEC:-15}"
DRY_RUN=0
FWSC=""

usage() {
    cat <<'EOF'
Usage: verify_emu.sh [--dry-run] <firmware-image.fwsc>

Verifies a SCREW-1 .fwsc firmware image in the fm1-emu emulator using both
supported flash chip profiles (uc25hq80 and p25q80). Never flashes hardware.

Options:
  --dry-run        Print the emulator commands without running fm1-emu
  -h, --help       Show this help message and exit

Environment variables:
  FM1_EMU          Path to the fm1-emu executable (default: fm1-emu)
  EMU_TIMEOUT_SEC  Timeout in seconds for each flash profile (default: 15)
EOF
}

for arg in "$@"; do
    case "$arg" in
        --dry-run) DRY_RUN=1 ;;
        -h|--help) usage; exit 0 ;;
        -*)
            echo "Error: unknown option: $arg" >&2
            usage >&2
            exit 2
            ;;
        *)
            if [[ -n "$FWSC" ]]; then
                echo "Error: unexpected extra argument: $arg" >&2
                usage >&2
                exit 2
            fi
            FWSC="$arg"
            ;;
    esac
done

PROFILES=("uc25hq80" "p25q80")

if [[ "$DRY_RUN" -eq 1 ]]; then
    TARGET="${FWSC:-screw1.fwsc}"
    for chip in "${PROFILES[@]}"; do
        echo "[DRY-RUN] timeout ${EMU_TIMEOUT_SEC}s ${FM1_EMU} --flash-chip ${chip} --fw ${TARGET}"
    done
    echo "[PASS] Dry-run dual-flash verification matrix validated (no hardware touched)"
    exit 0
fi

if [[ -z "$FWSC" ]]; then
    echo "Error: Missing firmware image path. Pass a .fwsc file to verify, or use --dry-run to preview." >&2
    usage >&2
    exit 2
fi

if [[ ! -f "$FWSC" ]]; then
    echo "Error: Firmware image not found at '$FWSC'. Build the .fwsc file first and check the path." >&2
    exit 1
fi

if ! command -v "$FM1_EMU" >/dev/null 2>&1; then
    echo "Error: Emulator '$FM1_EMU' was not found in PATH. Install fm1-emu or set FM1_EMU=/path/to/fm1-emu." >&2
    exit 127
fi

for chip in "${PROFILES[@]}"; do
    echo "=== Verifying $FWSC on flash profile: $chip ==="
    timeout "${EMU_TIMEOUT_SEC}s" "$FM1_EMU" --flash-chip "$chip" --fw "$FWSC"
    echo "[PASS] $chip"
done

echo "[PASS] All flash profiles verified in fm1-emu"
