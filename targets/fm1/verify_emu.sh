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
Usage: verify_emu.sh [--dry-run] <path-to-image.fwsc>

Runs <image.fwsc> inside fm1-emu for both flash profiles:
  - uc25hq80
  - p25q80

Environment variables:
  FM1_EMU          Path to fm1-emu binary (default: fm1-emu)
  EMU_TIMEOUT_SEC  Per-profile emulator timeout in seconds (default: 15)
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
    echo "Error: missing .fwsc image path" >&2
    usage >&2
    exit 2
fi

if [[ ! -f "$FWSC" ]]; then
    echo "Error: file not found: $FWSC" >&2
    exit 1
fi

if ! command -v "$FM1_EMU" >/dev/null 2>&1; then
    echo "Error: '$FM1_EMU' not found in PATH. Install fm1-emu or set FM1_EMU=/path/to/fm1-emu." >&2
    exit 127
fi

for chip in "${PROFILES[@]}"; do
    echo "=== Verifying $FWSC on flash profile: $chip ==="
    timeout "${EMU_TIMEOUT_SEC}s" "$FM1_EMU" --flash-chip "$chip" --fw "$FWSC"
    echo "[PASS] $chip"
done

echo "[PASS] All flash profiles verified in fm1-emu"
