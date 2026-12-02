"""Generate crisp multi-size Windows .ico icons for GPT-Niang and DeepSeek-Niang portable releases."""
from __future__ import annotations

import io
import os
from pathlib import Path
import struct
import subprocess
import zipfile
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "assets" / "portable-public" / "icons"
PREVIEW_DIR = ROOT / "work" / "icon-previews"
SIZES = [16, 24, 32, 48, 64, 128, 256]

GPT_BASE_ZIP = ROOT / "work" / "release-v1.0.11" / "GPTNiang-v0.8.44-electron-win-x64.zip"
DS_BASE_ZIP = ROOT / "work" / "release-v1.0.11" / "DeepSeekActionPet-v1.0.11-win-x64.zip"


def _resolve_ffmpeg() -> str:
    studio_root = Path(os.environ.get("DESKTOP_PET_STUDIO_ROOT", Path.home() / ".gemini/antigravity/scratch/DesktopPetStudio"))
    studio_ffmpeg = studio_root / "tools" / "ffmpeg.exe"
    if studio_ffmpeg.is_file():
        return str(studio_ffmpeg)
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _load_gpt_portrait() -> Image.Image:
    with zipfile.ZipFile(GPT_BASE_ZIP) as zf:
        data = zf.read("GPTNiang-v0.8.44-electron-win-x64/assets/gpt-dragon-niang-bust.png")
    src = Image.open(io.BytesIO(data)).convert("RGBA")
    # Fit tightly into 256x256 with gentle 4% padding
    canvas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    resized = src.resize((240, 240), Image.Resampling.LANCZOS)
    canvas.alpha_composite(resized, (8, 8))
    return canvas


def _load_deepseek_portrait() -> Image.Image:
    ffmpeg = _resolve_ffmpeg()
    with zipfile.ZipFile(DS_BASE_ZIP) as zf:
        data = zf.read("DeepSeekActionPet-v1.0.11-win-x64/node_modules/dsh-pet/assets/webm/待机呼吸休闲.webm")
    proc = subprocess.run(
        [ffmpeg, "-v", "error", "-c:v", "libvpx-vp9", "-i", "pipe:0", "-vframes", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
        input=data,
        capture_output=True,
        check=True,
    )
    frame = Image.open(io.BytesIO(proc.stdout)).convert("RGBA")
    # Tight upper head+bust crop around ahoge, headdress, eyes, and collar ribbon
    cropped = frame.crop((211, 56, 429, 274))
    canvas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    resized = cropped.resize((242, 242), Image.Resampling.LANCZOS)
    canvas.alpha_composite(resized, (7, 7))
    return canvas


def _add_stop_badge(base: Image.Image) -> Image.Image:
    """Overlay a clean coral-red stop badge on the bottom-right corner at 256px supersampled."""
    hi = base.resize((512, 512), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # Outer white ring badge
    bx0, by0, bx1, by1 = 318, 318, 496, 496
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=44, fill=(255, 255, 255, 248))
    # Coral-red inner rounded square
    pad = 14
    draw.rounded_rectangle([bx0 + pad, by0 + pad, bx1 - pad, by1 - pad], radius=34, fill=(229, 72, 77, 255))
    # White inner stop square
    sp = 56
    draw.rounded_rectangle([bx0 + sp, by0 + sp, bx1 - sp, by1 - sp], radius=14, fill=(255, 255, 255, 255))
    combined = Image.alpha_composite(hi, overlay)
    return combined.resize((256, 256), Image.Resampling.LANCZOS)


def _write_png_ico(src_256: Image.Image, out_path: Path) -> None:
    frames: list[tuple[int, bytes]] = []
    for sz in SIZES:
        im = src_256 if sz == 256 else src_256.resize((sz, sz), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        frames.append((sz, buf.getvalue()))

    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    entries = bytearray()
    payload = bytearray()
    for sz, data in frames:
        dim = 0 if sz == 256 else sz
        entries.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset))
        payload.extend(data)
        offset += len(data)
    out_path.write_bytes(header + bytes(entries) + bytes(payload))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    gpt_start = _load_gpt_portrait()
    gpt_stop = _add_stop_badge(gpt_start)
    ds_start = _load_deepseek_portrait()
    ds_stop = _add_stop_badge(ds_start)

    outputs = {
        "gpt-start": gpt_start,
        "gpt-stop": gpt_stop,
        "deepseek-start": ds_start,
        "deepseek-stop": ds_stop,
    }
    for name, img in outputs.items():
        _write_png_ico(img, OUT_DIR / f"{name}.ico")
        img.save(PREVIEW_DIR / f"{name}-preview.png")
        print(f"Generated {name}.ico ({(OUT_DIR / f'{name}.ico').stat().st_size} bytes)")


if __name__ == "__main__":
    main()
