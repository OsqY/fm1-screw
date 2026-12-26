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

            w32_wav = os.path.join(tmp, "w32.wav")
            write_wav(w32_wav, 1, 4, pack_wav.TARGET_SR, b"\x00\x00\x00\x00")
            with self.assertRaises(ValueError):
                pack_wav.decode_wav_mono(w32_wav)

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


if __name__ == "__main__":
    unittest.main()
