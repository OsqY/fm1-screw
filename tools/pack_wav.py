#!/usr/bin/env python3
"""Convert a WAV/RF64 file (PCM 8/16/24/32-bit, IEEE float 32-bit, or EXTENSIBLE) into SCREW-1 FM-1 format.

Outputs either a C header (.h) containing a 22050 Hz mono int16_t array
(capped at 65536 samples for FM-1 .pool SRAM) or a raw little-endian .scw file.
Uses Python 3 stdlib only.
"""
import argparse
import math
import os
import struct
import sys

TARGET_SR = 22050
MAX_FM1_SAMPLES = 65536

GUID_PCM = bytes([
    0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00,
    0x80, 0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71,
])
GUID_IEEE_FLOAT = bytes([
    0x03, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00,
    0x80, 0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71,
])


def sanitize_c_symbol(name: str) -> str:
    sym = "".join(c.lower() if c.isalnum() else "_" for c in name).strip("_")
    while "__" in sym:
        sym = sym.replace("__", "_")
    if not sym:
        return "user"
    if sym[0].isdigit():
        sym = f"s_{sym}"
    return sym


def _decode_sample_i16(raw: bytes, off: int, audio_fmt: int, bits: int) -> int:
    if audio_fmt == 3 and bits == 32:
        f = struct.unpack_from("<f", raw, off)[0]
        if not math.isfinite(f):
            return 0
        f = max(-1.0, min(1.0, f))
        return max(-32767, min(32767, int(f * 32767.0)))
    if audio_fmt == 1:
        if bits == 8:
            return (raw[off] - 128) * 256
        if bits == 16:
            return struct.unpack_from("<h", raw, off)[0]
        if bits == 24:
            v = raw[off] | (raw[off + 1] << 8) | (raw[off + 2] << 16)
            if v & 0x800000:
                v -= 0x1000000
            return v >> 8
        if bits == 32:
            v = struct.unpack_from("<i", raw, off)[0]
            return v >> 16
    raise ValueError(f"Unsupported audio format ({audio_fmt}) / bit depth ({bits}-bit)")


def decode_wav_mono(path: str):
    file_size = os.path.getsize(path)
    if file_size < 12:
        raise ValueError("Audio file is too small to be a valid WAV or RF64 file.")

    with open(path, "rb") as f:
        riff = f.read(12)
        if len(riff) != 12 or riff[8:12] != b"WAVE":
            raise ValueError("Unsupported file: expected a RIFF or RF64 WAVE audio file.")
        is_rf64 = riff[:4] == b"RF64"
        if riff[:4] not in (b"RIFF", b"RF64"):
            raise ValueError("Unsupported container header: expected RIFF or RF64.")

        audio_fmt = 0
        ch = 0
        sr = 0
        block_align = 0
        bits = 0
        have_fmt = False
        have_data = False
        data_pos = 0
        data_bytes = 0
        rf64_data_size = None

        while not have_data:
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            chunk_id = hdr[:4]
            chunk_size = struct.unpack("<I", hdr[4:8])[0]
            payload_pos = f.tell()
            padded_size = chunk_size + (chunk_size & 1)

            if chunk_id == b"ds64" and is_rf64:
                if chunk_size < 24 or chunk_size > file_size - payload_pos:
                    raise ValueError("Invalid RF64 size header (ds64). Re-export the file as standard WAV.")
                ds = f.read(24)
                if len(ds) != 24:
                    raise ValueError("Truncated RF64 size header (ds64).")
                _, rf64_data_size, _ = struct.unpack("<QQQ", ds)
                extra = padded_size - 24
                if extra > 0:
                    if extra > file_size - (payload_pos + 24):
                        raise ValueError("Truncated RF64 size header padding.")
                    f.seek(extra, os.SEEK_CUR)
            elif chunk_id == b"fmt ":
                if chunk_size < 16 or chunk_size > file_size - payload_pos:
                    raise ValueError("Invalid WAV format header. Re-export as standard PCM or 32-bit float WAV.")
                fmt = f.read(16)
                if len(fmt) != 16:
                    raise ValueError("Truncated WAV format header.")
                audio_fmt, ch, sr, _, block_align, bits = struct.unpack("<HHIIHH", fmt)
                consumed = 16
                if audio_fmt == 0xFFFE:
                    if chunk_size < 40 or 40 > file_size - payload_pos:
                        raise ValueError("Invalid extensible WAV format header.")
                    ext = f.read(24)
                    if len(ext) != 24:
                        raise ValueError("Truncated extensible WAV format header.")
                    consumed = 40
                    sub_guid = ext[8:24]
                    if sub_guid == GUID_PCM:
                        audio_fmt = 1
                    elif sub_guid == GUID_IEEE_FLOAT:
                        audio_fmt = 3
                    else:
                        raise ValueError("Unsupported extensible WAV subformat (only PCM and IEEE float are supported).")
                extra = padded_size - consumed
                if extra > 0:
                    if extra > file_size - (payload_pos + consumed):
                        raise ValueError("Truncated WAV format extension.")
                    f.seek(extra, os.SEEK_CUR)
                have_fmt = True
            elif chunk_id == b"data":
                data_pos = payload_pos
                if is_rf64 and chunk_size == 0xFFFFFFFF and rf64_data_size is not None:
                    data_bytes = min(rf64_data_size, file_size - data_pos)
                else:
                    data_bytes = min(chunk_size, file_size - data_pos)
                have_data = True
            else:
                if padded_size > file_size - payload_pos:
                    raise ValueError(f"Chunk {chunk_id!r} exceeds file size")
                f.seek(padded_size, os.SEEK_CUR)

        if not have_fmt or not have_data:
            raise ValueError("Missing fmt or data chunk")
        if ch < 1 or ch > 8:
            raise ValueError(f"Invalid channel count: {ch}")
        if sr < 1:
            raise ValueError(f"Invalid sample rate: {sr}")
        if not ((audio_fmt == 1 and bits in (8, 16, 24, 32)) or (audio_fmt == 3 and bits == 32)):
            raise ValueError(f"Unsupported sample format {audio_fmt} / {bits}-bit")

        bytes_per_sample = bits // 8
        min_stride = ch * bytes_per_sample
        stride = block_align if block_align >= min_stride else min_stride
        if stride <= 0 or stride > 64:
            raise ValueError(f"Invalid frame stride: {stride}")

        total_frames = data_bytes // stride
        if total_frames < 1:
            raise ValueError("WAV file contains no audio frames")

        f.seek(data_pos, os.SEEK_SET)
        raw = f.read(total_frames * stride)

    actual_frames = len(raw) // stride
    samples = []
    for fr in range(actual_frames):
        base = fr * stride
        acc = 0
        for c in range(ch):
            acc += _decode_sample_i16(raw, base + c * bytes_per_sample, audio_fmt, bits)
        samples.append(max(-32768, min(32767, acc // ch)))

    if not samples:
        raise ValueError("WAV file contains no complete audio frames")
    return samples, sr


def resample_linear(samples, src_sr: int, dst_sr: int, max_len: int):
    if src_sr <= 0:
        raise ValueError(f"Invalid source sample rate: {src_sr}")
    if dst_sr <= 0:
        raise ValueError(f"Invalid destination sample rate: {dst_sr}")
    if max_len <= 0:
        raise ValueError(f"max_len must be > 0, got {max_len}")
    if not samples:
        return []
    ratio = src_sr / dst_sr
    out_len = min(int(len(samples) / ratio), max_len)
    out = []
    for i in range(out_len):
        pos = i * ratio
        i0 = int(pos)
        frac = pos - i0
        s0 = samples[i0]
        s1 = samples[i0 + 1] if i0 + 1 < len(samples) else s0
        v = int(s0 + (s1 - s0) * frac)
        out.append(max(-32768, min(32767, v)))
    return out


def normalize_peak(samples, target_peak: int = 29000):
    peak = max((abs(s) for s in samples), default=0)
    if peak == 0 or peak == target_peak:
        return samples
    scale = target_peak / peak
    return [max(-32768, min(32767, int(s * scale))) for s in samples]


def write_c_header(path: str, sym: str, pcm):
    if not pcm:
        raise ValueError("Cannot write empty PCM array")
    with open(path, "w", encoding="utf-8") as f:
        f.write("/* Auto-generated by tools/pack_wav.py for SCREW-1 */\n")
        f.write("#pragma once\n#include <stdint.h>\n\n")
        f.write(f"#define {sym.upper()}_LEN {len(pcm)}u\n")
        f.write(f"#define {sym.upper()}_SR  {TARGET_SR}u\n\n")
        f.write(f"static const int16_t {sym}_pcm[{len(pcm)}] = {{\n")
        for i in range(0, len(pcm), 12):
            chunk = ", ".join(str(v) for v in pcm[i : i + 12])
            f.write(f"    {chunk},\n")
        f.write("};\n")


def write_scw(path: str, name: str, pcm):
    nm = name.upper().encode("ascii", errors="ignore")[:16].ljust(16, b"\x00")
    hdr = struct.pack("<4sII16s", b"SCW1", TARGET_SR, len(pcm), nm)
    with open(path, "wb") as f:
        f.write(hdr)
        f.write(struct.pack(f"<{len(pcm)}h", *pcm))


def main():
    p = argparse.ArgumentParser(
        description="Convert a WAV or RF64 audio file into SCREW-1 FM-1 format (22050 Hz mono)."
    )
    p.add_argument("input", help="Path to the input WAV or RF64 audio file")
    p.add_argument(
        "-o",
        "--output",
        required=True,
        help="Output file path (.h C header for firmware builds or .scw sample pack)",
    )
    p.add_argument(
        "--name",
        default="USER",
        help="Sample display name and C array symbol prefix (default: USER)",
    )
    p.add_argument(
        "--max-samples",
        type=int,
        default=MAX_FM1_SAMPLES,
        help=f"Maximum number of output samples at 22050 Hz (default: {MAX_FM1_SAMPLES})",
    )
    p.add_argument(
        "--normalize",
        action="store_true",
        help="Normalize peak volume before writing the output file",
    )
    args = p.parse_args()

    if args.max_samples <= 0:
        p.error("--max-samples must be greater than 0")

    samples, sr = decode_wav_mono(args.input)
    out = resample_linear(samples, sr, TARGET_SR, args.max_samples)
    if not out:
        print(
            "Error: Output audio is empty after resampling. Check that the input file contains audio.",
            file=sys.stderr,
        )
        return 1
    if args.normalize:
        out = normalize_peak(out)

    ext = os.path.splitext(args.output)[1].lower()
    if ext == ".h":
        sym = sanitize_c_symbol(args.name)
        write_c_header(args.output, sym, out)
    else:
        write_scw(args.output, args.name, out)

    print(f"Packed {args.input} ({sr} Hz) -> {args.output} ({len(out)} samples @ {TARGET_SR} Hz)")


if __name__ == "__main__":
    sys.exit(main())
