"""Generate 100% project-original public pixel-art cursors (PNG/CUR) and Q-bounce SFX (WAV)."""
from __future__ import annotations

import math
from pathlib import Path
import struct
import wave
import zlib

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "assets" / "portable-public"


def _build_grab_grid() -> list[str]:
    g = [["."] * 32 for _ in range(32)]

    def fill(x0: int, y0: int, x1: int, y1: int, ch: str) -> None:
        for y in range(y0, y1):
            for x in range(x0, x1):
                g[y][x] = ch

    # White glove interior
    fill(15, 6, 17, 26, "W")   # middle finger + palm
    fill(11, 8, 13, 26, "W")   # index finger + palm
    fill(19, 8, 21, 26, "W")   # ring finger + palm
    fill(23, 12, 25, 26, "W")  # pinky + right palm
    fill(13, 18, 23, 26, "W")  # palm body
    fill(9, 17, 13, 24, "W")   # thumb base
    fill(7, 16, 10, 22, "W")   # thumb tip

    # Crisp 2px black outlines
    fill(15, 4, 17, 6, "#")    # middle tip
    fill(11, 6, 13, 8, "#")    # index tip
    fill(19, 6, 21, 8, "#")    # ring tip
    fill(23, 10, 25, 12, "#")  # pinky tip
    fill(13, 6, 15, 18, "#")   # index-middle divider
    fill(17, 6, 19, 18, "#")   # middle-ring divider
    fill(21, 8, 23, 18, "#")   # ring-pinky divider
    fill(9, 8, 11, 19, "#")    # index left / thumb crease
    fill(25, 12, 27, 26, "#")  # right edge
    fill(7, 14, 9, 16, "#")    # thumb top
    fill(5, 16, 7, 22, "#")    # thumb left edge
    fill(7, 22, 9, 24, "#")    # lower left step 1
    fill(9, 24, 11, 26, "#")   # lower left step 2
    fill(11, 26, 25, 28, "#")  # bottom edge

    # Two neat 2x4 vertical palm marks
    fill(15, 20, 17, 24, "#")
    fill(19, 20, 21, 24, "#")

    return ["".join(row) for row in g]


def _build_grabbing_grid() -> list[str]:
    g = [["."] * 32 for _ in range(32)]

    def fill(x0: int, y0: int, x1: int, y1: int, ch: str) -> None:
        for y in range(y0, y1):
            for x in range(x0, x1):
                g[y][x] = ch

    # White closed fist interior
    fill(11, 14, 25, 26, "W")
    fill(9, 17, 11, 24, "W")
    fill(7, 16, 10, 22, "W")

    # Crisp 2px black outlines
    fill(11, 12, 25, 14, "#")  # top edge
    fill(14, 14, 16, 16, "#")  # knuckle notch 1
    fill(18, 14, 20, 16, "#")  # knuckle notch 2
    fill(22, 14, 24, 16, "#")  # knuckle notch 3
    fill(9, 14, 11, 19, "#")   # upper left + thumb crease
    fill(25, 14, 27, 26, "#")  # right edge
    fill(7, 14, 9, 16, "#")    # thumb top
    fill(5, 16, 7, 22, "#")    # thumb left edge
    fill(7, 22, 9, 24, "#")    # lower left step 1
    fill(9, 24, 11, 26, "#")   # lower left step 2
    fill(11, 26, 25, 28, "#")  # bottom edge

    # Two neat 2x4 vertical palm marks
    fill(15, 19, 17, 23, "#")
    fill(19, 19, 21, 23, "#")

    return ["".join(row) for row in g]


def _render_pixel_cursor_rgba(grid: list[str], size: int = 32) -> bytes:
    """Render a crisp 32x32 RGBA pixel cursor with subtle (+2, +2) drop shadow."""
    assert len(grid) == size and all(len(row) == size for row in grid)
    fg = bytearray(size * size * 4)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            color = (0, 0, 0, 255) if ch == "#" else (255, 255, 255, 255)
            idx = (y * size + x) * 4
            fg[idx:idx + 4] = bytes(color)

    out = bytearray(fg)
    for y in range(2, size):
        for x in range(2, size):
            dst = (y * size + x) * 4
            if out[dst + 3] == 0:
                src = ((y - 2) * size + (x - 2)) * 4
                if fg[src + 3] > 0:
                    out[dst:dst + 4] = b"\x00\x00\x00\x3a"
    return bytes(out)


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)


def _write_png(path: Path, rgba: bytes, width: int = 32, height: int = 32) -> None:
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(rgba[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    data = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _png_chunk(b"IEND", b"")
    )
    path.write_bytes(data)


def _write_cur(path: Path, rgba: bytes, width: int = 32, height: int = 32, hotspot_x: int = 16, hotspot_y: int = 16) -> None:
    """Write a standard Windows 32-bit BGRA DIB + 1-bit AND mask .cur file."""
    bmi = struct.pack("<IIIHHIIIIII", 40, width, height * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    xor_mask = bytearray()
    and_mask = bytearray()
    row_bytes_and = ((width + 31) // 32) * 4
    for y in range(height - 1, -1, -1):
        and_row = bytearray(row_bytes_and)
        for x in range(width):
            idx = (y * width + x) * 4
            r, g, b, a = rgba[idx], rgba[idx + 1], rgba[idx + 2], rgba[idx + 3]
            xor_mask.extend((b, g, r, a))
            if a < 128:
                and_row[x // 8] |= 1 << (7 - (x % 8))
        and_mask.extend(and_row)
    dib = bmi + bytes(xor_mask) + bytes(and_mask)
    icon_dir = struct.pack("<HHH", 0, 2, 1)
    dir_entry = struct.pack("<BBBBHHII", width, height, 0, 0, hotspot_x, hotspot_y, len(dib), 6 + 16)
    path.write_bytes(icon_dir + dir_entry + dib)


def _write_bounce_wav(path: Path, f_start: float, f_end: float, duration_s: float = 0.075) -> None:
    """Synthesize a soft 16-bit 44.1kHz mono Q-bounce pop."""
    sr = 44100
    n = int(sr * duration_s)
    samples = bytearray()
    phase = 0.0
    for i in range(n):
        t = i / sr
        u = i / max(1, n - 1)
        freq = f_start + (f_end - f_start) * (u ** 0.75)
        phase += 2.0 * math.pi * freq / sr
        attack = min(1.0, t / 0.004)
        decay = math.exp(-5.2 * u) * (1.0 - u ** 3)
        tone = 0.85 * math.sin(phase) + 0.15 * math.sin(phase * 2.0)
        val = max(-1.0, min(1.0, 0.45 * attack * decay * tone))
        samples.extend(struct.pack("<h", int(round(val * 32767))))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(samples))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    grab_rgba = _render_pixel_cursor_rgba(_build_grab_grid())
    grabbing_rgba = _render_pixel_cursor_rgba(_build_grabbing_grid())
    _write_png(OUT_DIR / "cursor-grab.png", grab_rgba)
    _write_png(OUT_DIR / "cursor-grabbing.png", grabbing_rgba)
    _write_cur(OUT_DIR / "cursor-grab.cur", grab_rgba)
    _write_cur(OUT_DIR / "cursor-grabbing.cur", grabbing_rgba)
    _write_bounce_wav(OUT_DIR / "press.wav", 480.0, 290.0)
    _write_bounce_wav(OUT_DIR / "release.wav", 330.0, 590.0)
    print("Generated portable public assets in", OUT_DIR)


if __name__ == "__main__":
    main()
