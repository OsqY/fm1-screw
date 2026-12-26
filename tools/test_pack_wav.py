#!/usr/bin/env python3
"""Stdlib unit tests for tools/pack_wav.py."""
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import pack_wav  # noqa: E402


def write_wav(path: str, channels: int, sampwidth: int, framerate: int, frames: bytes):
    with wave.open(path, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(sampwidth)
        w.setframerate(framerate)
        w.writeframes(frames)


class PackWavTests(unittest.TestCase):
    def test_8bit_mono_decode_normalize_and_c_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = os.path.join(tmp, "in8.wav")
            hdr_path = os.path.join(tmp, "out8.h")
            # Unsigned 8-bit centered at 128
            pcm_u8 = bytes([128, 192, 64, 160, 96, 128])
            write_wav(wav_path, 1, 1, pack_wav.TARGET_SR, pcm_u8)

            samples, sr = pack_wav.decode_wav_mono(wav_path)
            self.assertEqual(sr, pack_wav.TARGET_SR)
            self.assertEqual(samples, [0, 16384, -16384, 8192, -8192, 0])

            norm = pack_wav.normalize_peak(samples, target_peak=29000)
            self.assertEqual(max(abs(s) for s in norm), 29000)

            pack_wav.write_c_header(hdr_path, pack_wav.sanitize_c_symbol("test_8bit"), norm)
            with open(hdr_path, "r", encoding="utf-8") as f:
                text = f.read()
            self.assertIn("#define TEST_8BIT_LEN 6u", text)
            self.assertIn("#define TEST_8BIT_SR  22050u", text)
            self.assertIn("static const int16_t test_8bit_pcm[6]", text)

    def test_16bit_stereo_48k_resample_and_scw_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = os.path.join(tmp, "in16_stereo.wav")
            scw_path = os.path.join(tmp, "out.scw")
            sr_in = 48000
            n_frames = 480
            buf = bytearray()
            for i in range(n_frames):
                v = int(18000 * math.sin(2.0 * math.pi * 440.0 * i / sr_in))
                buf.extend(struct.pack("<hh", v, v))
            write_wav(wav_path, 2, 2, sr_in, bytes(buf))

            samples, sr = pack_wav.decode_wav_mono(wav_path)
            self.assertEqual(sr, sr_in)
            self.assertEqual(len(samples), n_frames)

            out = pack_wav.resample_linear(samples, sr, pack_wav.TARGET_SR, pack_wav.MAX_FM1_SAMPLES)
            self.assertTrue(215 <= len(out) <= 225)

            pack_wav.write_scw(scw_path, "htown tape", out)
            with open(scw_path, "rb") as f:
                data = f.read()
            magic, out_sr, out_len, name_bytes = struct.unpack("<4sII16s", data[:28])
            self.assertEqual(magic, b"SCW1")
            self.assertEqual(out_sr, pack_wav.TARGET_SR)
            self.assertEqual(out_len, len(out))
            self.assertEqual(name_bytes, b"HTOWN TAPE\x00\x00\x00\x00\x00\x00")
            self.assertEqual(len(data), 28 + len(out) * 2)

    def test_24bit_mono_sign_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = os.path.join(tmp, "in24.wav")
            # Positive +0x400000 (>>8 = 0x4000 = 16384), negative -0x400000 (0xC00000 >>8 = -16384), 0
            raw = bytes([0x00, 0x00, 0x40, 0x00, 0x00, 0xC0, 0x00, 0x00, 0x00])
            write_wav(wav_path, 1, 3, pack_wav.TARGET_SR, raw)

            samples, sr = pack_wav.decode_wav_mono(wav_path)
            self.assertEqual(sr, pack_wav.TARGET_SR)
            self.assertEqual(samples, [16384, -16384, 0])

    def test_sanitize_c_symbol(self):
        ident_re = re.compile(r"^[a-z_][a-z0-9_]*$")
        cases = {
            "808-loop!": "s_808_loop",
            "   ": "user",
            "My__Bank 01": "my_bank_01",
            "123": "s_123",
            "---foo---": "foo",
        }
        for raw, expected in cases.items():
            sym = pack_wav.sanitize_c_symbol(raw)
            self.assertEqual(sym, expected)
            self.assertRegex(sym, ident_re)

    def test_error_and_edge_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty_wav = os.path.join(tmp, "empty.wav")
            write_wav(empty_wav, 1, 2, pack_wav.TARGET_SR, b"")
            with self.assertRaises(ValueError):
                pack_wav.decode_wav_mono(empty_wav)

            w64_wav = os.path.join(tmp, "w64.wav")
            fmt64 = struct.pack("<HHIIHH", 1, 1, pack_wav.TARGET_SR, pack_wav.TARGET_SR * 8, 8, 64)
            with open(w64_wav, "wb") as f:
                f.write(b"RIFF" + struct.pack("<I", 44) + b"WAVEfmt " + struct.pack("<I", 16) + fmt64 + b"data" + struct.pack("<I", 8) + (b"\x00" * 8))
            with self.assertRaises(ValueError):
                pack_wav.decode_wav_mono(w64_wav)

        with self.assertRaises(ValueError):
            pack_wav.resample_linear([100, 200], 22050, 22050, 0)
        with self.assertRaises(ValueError):
            pack_wav.resample_linear([100, 200], 0, 22050, 10)
        with self.assertRaises(ValueError):
            pack_wav.write_c_header("/tmp/unused.h", "empty", [])

    def test_cli_end_to_end_digit_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = os.path.join(tmp, "kick.wav")
            hdr_path = os.path.join(tmp, "kick.h")
            frames = struct.pack("<4h", 0, 12000, -12000, 0)
            write_wav(wav_path, 1, 2, 22050, frames)

            res = subprocess.run(
                [
                    sys.executable,
                    os.path.join(TOOLS_DIR, "pack_wav.py"),
                    wav_path,
                    "-o",
                    hdr_path,
                    "--name",
                    "808-kick!",
                    "--normalize",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            with open(hdr_path, "r", encoding="utf-8") as f:
                text = f.read()
            self.assertIn("#define S_808_KICK_LEN 4u", text)
            self.assertIn("static const int16_t s_808_kick_pcm[4]", text)

    def test_32bit_ieee_float_and_int_pcm(self):
        with tempfile.TemporaryDirectory() as tmp:
            flt_path = os.path.join(tmp, "f32.wav")
            payload = struct.pack("<4f", 0.5, float("nan"), -2.0, 2.0)
            fmt = struct.pack("<HHIIHH", 3, 1, 22050, 22050 * 4, 4, 32)
            riff = b"RIFF" + struct.pack("<I", 4 + 24 + 8 + len(payload)) + b"WAVE"
            with open(flt_path, "wb") as f:
                f.write(riff + b"fmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", len(payload)) + payload)
            samples, sr = pack_wav.decode_wav_mono(flt_path)
            self.assertEqual(sr, 22050)
            self.assertEqual(samples[1], 0)
            self.assertEqual(samples[2], -32767)
            self.assertEqual(samples[3], 32767)

            i32_path = os.path.join(tmp, "i32.wav")
            p32 = struct.pack("<2i", 0x40000000, -0x40000000)
            fmt32 = struct.pack("<HHIIHH", 1, 1, 22050, 22050 * 4, 4, 32)
            with open(i32_path, "wb") as f:
                f.write(b"RIFF" + struct.pack("<I", 36 + len(p32)) + b"WAVEfmt " + struct.pack("<I", 16) + fmt32 + b"data" + struct.pack("<I", len(p32)) + p32)
            s32, _ = pack_wav.decode_wav_mono(i32_path)
            self.assertEqual(s32, [16384, -16384])

    def test_wave_format_extensible_and_rf64(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Extensible 24-bit PCM
            ext_path = os.path.join(tmp, "ext24.wav")
            raw = bytes([0x00, 0x00, 0x40, 0x00, 0x00, 0xC0])
            fmt_ext = struct.pack("<HHIIHHHHI", 0xFFFE, 1, 22050, 22050 * 3, 3, 24, 22, 24, 0x4) + pack_wav.GUID_PCM
            with open(ext_path, "wb") as f:
                f.write(b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt_ext) + 8 + len(raw)) + b"WAVE"
                        + b"fmt " + struct.pack("<I", len(fmt_ext)) + fmt_ext
                        + b"data" + struct.pack("<I", len(raw)) + raw)
            s_ext, sr = pack_wav.decode_wav_mono(ext_path)
            self.assertEqual(sr, 22050)
            self.assertEqual(s_ext, [16384, -16384])

            # Unknown GUID rejected
            bad_ext = os.path.join(tmp, "bad_ext.wav")
            fmt_bad = struct.pack("<HHIIHHHHI", 0xFFFE, 1, 22050, 22050 * 3, 3, 24, 22, 24, 0x4) + (b"\x99" * 16)
            with open(bad_ext, "wb") as f:
                f.write(b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt_bad) + 8 + len(raw)) + b"WAVE"
                        + b"fmt " + struct.pack("<I", len(fmt_bad)) + fmt_bad
                        + b"data" + struct.pack("<I", len(raw)) + raw)
            with self.assertRaises(ValueError):
                pack_wav.decode_wav_mono(bad_ext)

            # RF64 with ds64 chunk
            rf64_path = os.path.join(tmp, "song.rf64")
            pcm16 = struct.pack("<4h", 0, 10000, -10000, 5000)
            ds64 = struct.pack("<QQQI", 64, len(pcm16), 4, 0)
            fmt16 = struct.pack("<HHIIHH", 1, 1, 22050, 44100, 2, 16)
            with open(rf64_path, "wb") as f:
                f.write(b"RF64" + struct.pack("<I", 0xFFFFFFFF) + b"WAVE"
                        + b"ds64" + struct.pack("<I", len(ds64)) + ds64
                        + b"fmt " + struct.pack("<I", 16) + fmt16
                        + b"data" + struct.pack("<I", 0xFFFFFFFF) + pcm16)
            s_rf64, _ = pack_wav.decode_wav_mono(rf64_path)
            self.assertEqual(s_rf64, [0, 10000, -10000, 5000])

            # Malformed 0xFFFFFFFF chunk in RIFF fails cleanly
            bad_chunk = os.path.join(tmp, "bad_chunk.wav")
            with open(bad_chunk, "wb") as f:
                f.write(b"RIFF" + struct.pack("<I", 16) + b"WAVEJUNK" + struct.pack("<I", 0xFFFFFFFF))
            with self.assertRaises(ValueError):
                pack_wav.decode_wav_mono(bad_chunk)


if __name__ == "__main__":
    unittest.main()
