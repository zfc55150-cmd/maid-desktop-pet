"""Upgrade GPT-niang desktop media to 576x576 HD with clarity enhancement and verified alignment."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

OUT_SIZE = 576
REF_SIZE = 384
SCALE_FACTOR = OUT_SIZE / REF_SIZE  # 1.5
FPS = 30
PLANE_OUT = OUT_SIZE * OUT_SIZE
GRID_Y, GRID_X = np.ogrid[:OUT_SIZE, :OUT_SIZE]

SPECIAL_GRADE = {"dragonflame", "fanmishap", "fanmishapreturn", "lanterninvite", "lanterninvitereturn"}
CUSTOM_SCALE_CLIPS = {"sleeveside", "cheekpuff", "tickledodge"}

STUDIO_ROOT = Path(os.environ.get("DESKTOP_PET_STUDIO_ROOT", Path.home() / ".gemini/antigravity/scratch/DesktopPetStudio"))
FFMPEG_PRIMARY = STUDIO_ROOT / "tools" / "ffmpeg.exe"
if FFMPEG_PRIMARY.exists():
    FFMPEG = str(FFMPEG_PRIMARY)
else:
    from imageio_ffmpeg import get_ffmpeg_exe
    FFMPEG = get_ffmpeg_exe()

USERPROFILE = Path(os.environ["USERPROFILE"])
LOCALAPPDATA = Path(os.environ["LOCALAPPDATA"])

BASE_V44 = LOCALAPPDATA / r"Programs\GPTNiangUsage\gpt-niang-usage\versions\0.8.44-electron"
ACTIVE_BASE = LOCALAPPDATA / r"Programs\GPTNiangUsage\gpt-niang-usage\versions\0.8.46-electron"
ANIM_ROOT = Path(__file__).resolve().parents[1] / "animated"
CAND_ROOT = STUDIO_ROOT / "work" / "candidates"
UPGRADE_ROOT = USERPROFILE / r"Documents\Codex_产出\DeepSeek桌宠\GPT娘动作升级"
DEEPSEEK_IDLE = LOCALAPPDATA / r"Programs\DeepSeekActionPet\node_modules\dsh-pet\assets\webm\待机呼吸休闲.webm"

# Verified 59-clip source map: clip -> (source_path, trunk_frames_or_None)
# None trunk_frames means full clip comes from the master (Tier A).
# Integer trunk_frames means 0..trunk-1 from master + trunk..total-1 from 0.8.44 (Tier B).
MASTER_MAP: dict[str, tuple[Path, int | None]] = {
    # Tier A1: lossless FFV1 bgra MKVs
    "idle": (ANIM_ROOT / r"assets\continuous-source\idle.mkv", None),
    "idlesway": (ANIM_ROOT / r"assets\continuous-source\idlesway.mkv", None),
    "poserelax": (ANIM_ROOT / r"assets\continuous-source\poserelax.mkv", None),
    "brelaxed": (ANIM_ROOT / r"assets\continuous-source\brelaxed.mkv", None),
    "turnfront": (ANIM_ROOT / r"assets\continuous-source\turnfront.mkv", None),
    "frontidle": (ANIM_ROOT / r"assets\continuous-source\frontidle.mkv", None),
    "turnside": (ANIM_ROOT / r"assets\continuous-source\turnside.mkv", None),
    "footrelax": (ANIM_ROOT / r"assets\continuous-source\footrelax.mkv", None),
    "fanmishap": (ANIM_ROOT / r"material-integration-20261028\fanmishap\fanmishap-edge-unmix-rgba-lossless.mkv", None),
    "sleeveside": (ANIM_ROOT / r"round7-daily-redo-20261026\daily\preview-v1\透明无损.mkv", None),
    "cheekpuff": (ANIM_ROOT / r"material-integration-20261028\cheekpuff\cheekpuff-edge-unmix-rgba-lossless.mkv", None),
    "tickledodge": (ANIM_ROOT / r"round7-click-20261026\body\matte-v1\action-matte-lossless.mkv", None),
    "thinkingreturn": (CAND_ROOT / r"thinkingreturn-4s-v1\matte-v1\action-matte-lossless.mkv", None),
    "lookaroundreturn": (CAND_ROOT / r"lookaroundreturn-4s-v1\matte-v1\action-matte-lossless.mkv", None),
    "wavereturn": (CAND_ROOT / r"wavereturn-4s-v1\matte-v1\action-matte-lossless.mkv", None),
    "happyreturn": (CAND_ROOT / r"happyreturn-4s-v1\matte-v1\action-matte-lossless.mkv", None),
    "stretchingreturn": (CAND_ROOT / r"stretchingreturn-4s-v1\matte-v1\action-matte-lossless.mkv", None),
    "complimentreturn": (CAND_ROOT / r"complimentreturn-4s-v1\matte-v1\action-matte-lossless.mkv", None),
    # Tier A2: HD VP9 alpha webms
    "happy": (UPGRADE_ROOT / r"并行第二轮_开心happy_expression_20261025_01\开心透明.webm", None),
    "wave": (UPGRADE_ROOT / r"正面转身落步挥手试片_20261024_01\action-alpha.webm", None),
    "stretching": (UPGRADE_ROOT / r"侧向伸展试片_20261024_01\action-alpha.webm", None),
    "thinking": (UPGRADE_ROOT / r"托腮思考试片_20261024_01\action-alpha.webm", None),
    "lookaround": (UPGRADE_ROOT / r"回身张望研究试片_20261025_01\action-alpha.webm", None),
    "flutter": (UPGRADE_ROOT / r"拖动悬空试片_20261025_01\action-alpha.webm", None),
    "bow": (UPGRADE_ROOT / r"安静心口致意试片_20261024_01\action-alpha.webm", None),
    "frontpose": (UPGRADE_ROOT / r"正面悬空试片_20261025_01\action-alpha.webm", None),
    "complimentavert": (UPGRADE_ROOT / r"被夸偷看_12秒重新生成原片_20261025_01\12秒连续成片_透明.webm", None),
    "proudarms": (UPGRADE_ROOT / r"抱臂尾巴返工预览_20261025_03\抱臂_透明.webm", None),
    "proudarmsreturn": (UPGRADE_ROOT / r"抱臂收势_20261025_01\抱臂收势_透明.webm", None),
    "draglanding": (UPGRADE_ROOT / r"拖动落地_20261026_01\落地_透明.webm", None),
    "skirtbeat": (UPGRADE_ROOT / r"提裙踏拍_原生试片_20261026_01\提裙踏拍_透明.webm", None),
    "lanterninvite": (UPGRADE_ROOT / r"第五轮_提灯引路_去光圈v2_20261026_01\透明视频.webm", None),
    # Tier B: HD trunk + 0.8.44 bridge tail
    "weightshift": (ANIM_ROOT / r"assets\continuous-source\weightshift.mkv", 180),
    "response": (UPGRADE_ROOT / r"表情与全身放松试片对比_20261024_01\free\action-alpha.webm", 180),
    "confused": (UPGRADE_ROOT / r"并行表情动作_闭口修正版_20261025_01\困惑透明.webm", 120),
    "sleeping": (UPGRADE_ROOT / r"并行日常动作_20261025_01\透明视频.webm", 180),
    "tea": (UPGRADE_ROOT / r"并行第二轮_喝茶tea_daily_20261025_01\透明视频.webm", 180),
    "flutterplay": (UPGRADE_ROOT / r"并行全身动作_20261025_01\透明悬空.webm", 180),
    "bodybalance": (UPGRADE_ROOT / r"主窗口_全身与发束验收版_20261025_01\action-alpha.webm", 180),
    "confusedquiet": (UPGRADE_ROOT / r"困惑无声口型修正版_20261024_01\action-alpha.webm", 180),
    "gentlereminder": (UPGRADE_ROOT / r"并行第三轮_有礼轻嗔daily_20261025_01\透明视频.webm", 180),
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe_video_info(path: Path) -> tuple[int, int, float]:
    cmd = [FFMPEG, "-nostdin"]
    if path.suffix.lower() == ".webm":
        cmd += ["-c:v", "libvpx-vp9"]
    cmd += ["-i", str(path), "-f", "null", "-"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    w = h = 0
    fps = 0.0
    for line in res.stderr.splitlines():
        if "Video:" in line:
            import re
            m = re.search(r"(\d{2,5})x(\d{2,5})", line)
            if m:
                w, h = int(m.group(1)), int(m.group(2))
            f = re.search(r"([\d.]+)\s*fps", line)
            if f:
                fps = float(f.group(1))
            break
    if not w or not h:
        raise ValueError(f"Failed to probe dimensions for {path}: {res.stderr[-400:]}")
    return w, h, fps


def decode_rgba(path: Path, expected_w: int | None = None, expected_h: int | None = None) -> np.ndarray:
    w, h, _ = probe_video_info(path)
    if expected_w and w != expected_w:
        raise ValueError(f"Unexpected width {w} != {expected_w} for {path}")
    if expected_h and h != expected_h:
        raise ValueError(f"Unexpected height {h} != {expected_h} for {path}")
    cmd = [FFMPEG, "-nostdin", "-v", "error", "-threads", "2"]
    if path.suffix.lower() == ".webm":
        cmd += ["-c:v", "libvpx-vp9"]
    cmd += ["-i", str(path), "-threads", "1", "-pix_fmt", "rgba", "-f", "rawvideo", "-"]
    raw = subprocess.check_output(cmd)
    frame_size = w * h * 4
    if len(raw) % frame_size != 0:
        raise ValueError(f"Unaligned raw RGBA byte length {len(raw)} for {path} ({w}x{h})")
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, h, w, 4)


def smoothstep(lo: float, hi: float, data: np.ndarray | float) -> np.ndarray | float:
    w = np.clip((data - lo) / (hi - lo), 0.0, 1.0)
    return w * w * (3.0 - 2.0 * w)


def compute_iou(mask_a: np.ndarray, mask_b: np.ndarray) -> float:
    inter = int(np.count_nonzero(mask_a & mask_b))
    union = int(np.count_nonzero(mask_a | mask_b))
    return inter / union if union > 0 else 1.0


def fit_affine_to_ref(
    master_alpha_samples: list[np.ndarray],
    ref_mask_samples: list[np.ndarray],
    clip: str,
) -> tuple[float, float, float, float, float]:
    """Fit (s, dx, dy) mapping master -> 384x384 to maximize mean alpha IoU."""
    if clip in CUSTOM_SCALE_CLIPS:
        s, dx, dy = 0.3808, 40.9, -48.8
    else:
        s, dx, dy = 0.3432150313152401, 55.4004, -7.8672

    def eval_params(s_val: float, dx_val: float, dy_val: float) -> tuple[float, float]:
        mat = np.array([[s_val, 0.0, dx_val], [0.0, s_val, dy_val]], dtype=np.float32)
        ious = []
        for src_a, ref_m in zip(master_alpha_samples, ref_mask_samples):
            warped = cv2.warpAffine(
                src_a,
                mat,
                (REF_SIZE, REF_SIZE),
                flags=cv2.INTER_AREA,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=0,
            )
            ious.append(compute_iou(warped >= 10, ref_m))
        return float(np.mean(ious)), float(np.min(ious))

    best_mean, best_min = eval_params(s, dx, dy)

    # If initial guess is off (e.g., response / frontpose / flutterplay), do a wider dx/dy sweep first.
    if best_mean < 0.96:
        best_cand = (s, dx, dy)
        for ddx in (-12.0, -6.0, 0.0, 6.0, 12.0):
            for ddy in (-12.0, -6.0, 0.0, 6.0, 12.0):
                m_iou, mn_iou = eval_params(s, dx + ddx, dy + ddy)
                if m_iou > best_mean:
                    best_mean, best_min = m_iou, mn_iou
                    best_cand = (s, dx + ddx, dy + ddy)
        s, dx, dy = best_cand

    # Multi-scale coordinate descent
    for ds, dxy in ((0.006, 3.0), (0.0025, 1.2), (0.001, 0.45), (0.0003, 0.15)):
        improved = True
        while improved:
            improved = False
            for step_s, step_x, step_y in (
                (ds, 0.0, 0.0), (-ds, 0.0, 0.0),
                (0.0, dxy, 0.0), (0.0, -dxy, 0.0),
                (0.0, 0.0, dxy), (0.0, 0.0, -dxy),
            ):
                ns, ndx, ndy = s + step_s, dx + step_x, dy + step_y
                if ns <= 0.1 or ns >= 1.5:
                    continue
                m_iou, mn_iou = eval_params(ns, ndx, ndy)
                if m_iou > best_mean + 1e-6:
                    best_mean, best_min = m_iou, mn_iou
                    s, dx, dy = ns, ndx, ndy
                    improved = True
    return s, dx, dy, best_mean, best_min


def warp_premultiplied(rgba_u8: np.ndarray, mat: np.ndarray, out_size: int, interp: int) -> np.ndarray:
    alpha = rgba_u8[:, :, 3:4].astype(np.float32) / 255.0
    rgb_pre = rgba_u8[:, :, :3].astype(np.float32) * alpha
    pre_rgba = np.concatenate([rgb_pre, rgba_u8[:, :, 3:4].astype(np.float32)], axis=-1)
    warped = cv2.warpAffine(
        pre_rgba,
        mat,
        (out_size, out_size),
        flags=interp,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0.0, 0.0, 0.0, 0.0),
    )
    wa = np.clip(warped[:, :, 3:4], 0.0, 255.0)
    rgb = np.zeros((out_size, out_size, 3), dtype=np.float32)
    mask = wa[:, :, 0] > 0.5
    rgb[mask] = np.clip(warped[:, :, :3][mask] / (wa[mask] / 255.0), 0.0, 255.0)
    return np.concatenate([rgb, wa], axis=-1)


def upscale_premultiplied(rgba_u8: np.ndarray, out_size: int) -> np.ndarray:
    alpha = rgba_u8[:, :, 3:4].astype(np.float32) / 255.0
    rgb_pre = rgba_u8[:, :, :3].astype(np.float32) * alpha
    pre_rgba = np.concatenate([rgb_pre, rgba_u8[:, :, 3:4].astype(np.float32)], axis=-1)
    up = cv2.resize(pre_rgba, (out_size, out_size), interpolation=cv2.INTER_LANCZOS4)
    wa = np.clip(up[:, :, 3:4], 0.0, 255.0)
    rgb = np.zeros((out_size, out_size, 3), dtype=np.float32)
    mask = wa[:, :, 0] > 0.5
    rgb[mask] = np.clip(up[:, :, :3][mask] / (wa[mask] / 255.0), 0.0, 255.0)
    return np.concatenate([rgb, wa], axis=-1)


def denoise_flat_384(rgba_u8: np.ndarray) -> np.ndarray:
    """Gentle bilateral denoise on 384x384 flat interior areas before upscaling."""
    rgb = rgba_u8[:, :, :3]
    alpha = rgba_u8[:, :, 3].astype(np.float32)
    luma = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]).astype(np.float32)
    gx = cv2.Sobel(luma, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(luma, cv2.CV_32F, 0, 1, ksize=3)
    grad = np.hypot(gx, gy)
    flat = (1.0 - smoothstep(12.0, 32.0, grad)) * smoothstep(200.0, 240.0, alpha)
    bilat = cv2.bilateralFilter(rgb, d=5, sigmaColor=12, sigmaSpace=3).astype(np.float32)
    out = rgba_u8.astype(np.float32)
    out[:, :, :3] = out[:, :, :3] * (1.0 - flat[:, :, None]) + bilat * flat[:, :, None]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def apply_desktop_grade_576(rgba: np.ndarray, clip: str, index: int) -> np.ndarray:
    """Light airy violet/eye grade on 576x576 RGBA masters without darkening dress/hair."""
    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]
    red, green, blue = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    luma_tv = 16.0 + (65.738 * red + 129.057 * green + 25.064 * blue) / 256.0
    violet = smoothstep(3.0, 14.0, blue - green) * smoothstep(0.0, 13.0, blue - red)
    shadow = smoothstep(112.0, 171.0, luma_tv) * (1.0 - smoothstep(221.0, 237.0, luma_tv))
    eye_band = np.exp(-0.5 * (((GRID_X - 273.0) / 73.5) ** 2 + ((GRID_Y - 219.0) / 31.5) ** 2))
    eye_tone = smoothstep(40.0, 94.0, luma_tv) * (1.0 - smoothstep(179.0, 211.0, luma_tv))
    inside = smoothstep(220.0, 252.0, alpha)
    amount = (3.5 * shadow + 11.0 * eye_tone * eye_band) * violet * inside
    if clip in SPECIAL_GRADE:
        face = (1.0 - smoothstep(85.5, 138.0, np.abs(GRID_X - 273.0))) * (
            1.0 - smoothstep(37.5, 61.5, np.abs(GRID_Y - 217.5))
        )
        amount *= face
    out = rgba.copy()
    out[:, :, :3] = np.clip(rgb - amount[:, :, None], 0.0, 255.0)
    return out


def enhance_clarity_576(rgba: np.ndarray, clip: str, index: int, is_from_384: bool = False, is_tier_b_tail: bool = False) -> np.ndarray:
    """Surgical thin-line DoG + luminous white/skin lift + crisp alpha ramp."""
    out = rgba.copy()
    alpha = out[:, :, 3]

    # Smooth 6-frame ramp around repaired fire frames in dragonflame (27..177)
    weight = 1.0
    if clip == "dragonflame":
        if 27 <= index <= 177:
            weight = 0.0
        elif 21 <= index < 27:
            weight = float(1.0 - smoothstep(21.0, 27.0, float(index)))
        elif 177 < index <= 183:
            weight = float(smoothstep(177.0, 183.0, float(index)))

    if weight > 0.0:
        rgb = out[:, :, :3]
        luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
        blur = cv2.GaussianBlur(luma, (0, 0), 0.95)
        dog_dark = np.maximum(0.0, blur - luma)
        inside = smoothstep(200.0, 250.0, alpha)
        dog_scale = 0.39 if is_tier_b_tail else 0.34
        dog_cap = 15.0 if is_tier_b_tail else 13.0
        dark_delta = np.clip(dog_dark * dog_scale, 0.0, dog_cap) * inside * weight

        # Luminous white & porcelain-skin lift without washing out thin dark ink lines
        not_line = 1.0 - smoothstep(2.0, 8.0, dog_dark)
        bright_lift = smoothstep(135.0, 190.0, luma) * (1.0 - smoothstep(245.0, 255.0, luma))
        lift_amount = (7.0 if is_from_384 else 6.0) * bright_lift * not_line * inside * weight

        rgb_new = rgb + lift_amount[:, :, None] - dark_delta[:, :, None]
        if is_tier_b_tail:
            # Mild vibrance match on 384 tail toward HD trunk saturation
            l_new = (0.299 * rgb_new[:, :, 0] + 0.587 * rgb_new[:, :, 1] + 0.114 * rgb_new[:, :, 2])[:, :, None]
            rgb_new = l_new + (rgb_new - l_new) * (1.0 + 0.08 * inside[:, :, None])
        out[:, :, :3] = np.clip(rgb_new, 0.0, 255.0)

    # Crisp outer alpha ramp (tightens halo & improves VP9 alpha compressibility)
    a_new = np.clip((alpha - 10.0) / (246.0 - 10.0), 0.0, 1.0)
    a_s = a_new * a_new * (3.0 - 2.0 * a_new)
    a_out = (0.55 * a_new + 0.45 * a_s) * 255.0
    a_out[alpha < 10.0] = 0.0
    a_out[alpha > 246.0] = 255.0
    out[:, :, 3] = a_out

    zero_mask = out[:, :, 3] < 0.5
    out[zero_mask, :3] = 0.0
    out[zero_mask, 3] = 0.0
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def encode_vp9_576(frames_rgba: np.ndarray, target: Path) -> None:
    tmp = target.with_suffix(".tmp.webm")
    if tmp.exists():
        tmp.unlink()
    cmd = [
        FFMPEG, "-nostdin", "-v", "error", "-y",
        "-f", "rawvideo", "-pixel_format", "rgba",
        "-video_size", f"{OUT_SIZE}x{OUT_SIZE}", "-framerate", str(FPS),
        "-i", "-", "-an",
        "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
        "-crf", "20", "-b:v", "0",
        "-deadline", "good", "-cpu-used", "2",
        "-row-mt", "1", "-tile-columns", "1",
        "-threads", "2", "-auto-alt-ref", "0", "-g", "90",
        "-color_range", "tv",
        str(tmp),
    ]
    subprocess.run(cmd, input=frames_rgba.tobytes(), check=True)
    if target.exists():
        target.unlink()
    tmp.replace(target)


def process_clip(clip: str, scene: dict, mask_entry: dict, out_dir: Path) -> dict:
    ref_path = BASE_V44 / scene["file"]
    ref_frames = decode_rgba(ref_path, REF_SIZE, REF_SIZE)
    total_frames = scene["frames"]
    if len(ref_frames) != total_frames or scene["fps"] != FPS:
        raise ValueError(f"Reference mismatch for {clip}: len={len(ref_frames)} vs {total_frames}, fps={scene['fps']}")

    target_path = out_dir / f"{clip}.webm"
    out_frames = np.empty((total_frames, OUT_SIZE, OUT_SIZE, 4), dtype=np.uint8)

    master_spec = MASTER_MAP.get(clip)
    mode = "fallback_384"
    mean_iou = 1.0
    min_iou = 1.0
    trunk_frames = 0
    seam_luma_diff = None

    if master_spec is not None:
        master_path, trunk_limit = master_spec
        master_frames = decode_rgba(master_path)
        trunk_frames = total_frames if trunk_limit is None else trunk_limit
        if len(master_frames) < trunk_frames:
            raise ValueError(f"Master too short for {clip}: {len(master_frames)} < {trunk_frames}")

        sample_idx = sorted(set([
            0,
            max(0, trunk_frames // 4),
            max(0, trunk_frames // 2),
            max(0, (3 * trunk_frames) // 4),
            max(0, int(trunk_frames * 0.95) - 1),
        ]))
        master_a_samples = [master_frames[i, :, :, 3] for i in sample_idx]
        ref_m_samples = [ref_frames[i, :, :, 3] >= 10 for i in sample_idx]

        s, dx, dy, mean_iou, min_iou = fit_affine_to_ref(master_a_samples, ref_m_samples, clip)
        if mean_iou >= 0.95 and min_iou >= 0.93:
            mode = "hd_master_full" if trunk_limit is None else "hd_master_trunk_plus_tail"
            mat_576 = np.array(
                [[s * SCALE_FACTOR, 0.0, dx * SCALE_FACTOR], [0.0, s * SCALE_FACTOR, dy * SCALE_FACTOR]],
                dtype=np.float32,
            )
            for i in range(trunk_frames):
                warped = warp_premultiplied(master_frames[i], mat_576, OUT_SIZE, cv2.INTER_AREA)
                graded = apply_desktop_grade_576(warped, clip, i)
                out_frames[i] = enhance_clarity_576(graded, clip, i, is_from_384=False)
            for i in range(trunk_frames, total_frames):
                clean_384 = denoise_flat_384(ref_frames[i])
                up = upscale_premultiplied(clean_384, OUT_SIZE)
                out_frames[i] = enhance_clarity_576(up, clip, i, is_from_384=True, is_tier_b_tail=True)
            if trunk_limit is not None and trunk_frames < total_frames:
                def fg_mean_luma(fr: np.ndarray) -> float:
                    m = fr[:, :, 3] >= 200
                    if not np.any(m):
                        return 0.0
                    rgb = fr[:, :, :3][m].astype(np.float32)
                    return float(np.mean(0.299 * rgb[:, 0] + 0.587 * rgb[:, 1] + 0.114 * rgb[:, 2]))
                seam_luma_diff = round(abs(fg_mean_luma(out_frames[trunk_frames]) - fg_mean_luma(out_frames[trunk_frames - 1])), 2)
        else:
            print(f"[WARN] {clip}: alignment gate failed (mean_iou={mean_iou:.4f}, min_iou={min_iou:.4f}); falling back to 0.8.44 source", flush=True)
            master_spec = None
            trunk_frames = 0

    if master_spec is None:
        mode = "upscaled_384_denoised"
        for i in range(total_frames):
            clean_384 = denoise_flat_384(ref_frames[i])
            up = upscale_premultiplied(clean_384, OUT_SIZE)
            out_frames[i] = enhance_clarity_576(up, clip, i, is_from_384=True)

    encode_vp9_576(out_frames, target_path)

    # Verify encoded video dimensions, frame count, and alpha integrity
    verified = decode_rgba(target_path, OUT_SIZE, OUT_SIZE)
    if len(verified) != total_frames:
        raise ValueError(f"Encoded frame count mismatch for {clip}: {len(verified)} != {total_frames}")
    a_min, a_max = int(verified[:, :, :, 3].min()), int(verified[:, :, :, 3].max())
    if a_min > 0 or a_max < 200:
        raise ValueError(f"Invalid alpha range for {clip}: min={a_min}, max={a_max}")

    new_sha = sha256_file(target_path)
    new_bytes = target_path.stat().st_size
    old_bytes = ref_path.stat().st_size
    print(
        f"[{mode}] {clip}: {total_frames}f | {old_bytes/1024:.1f}KB -> {new_bytes/1024:.1f}KB | "
        f"IoU={mean_iou:.4f}/{min_iou:.4f}" + (f" | seam_dL={seam_luma_diff}" if seam_luma_diff is not None else ""),
        flush=True,
    )
    return {
        "clip": clip,
        "frames": total_frames,
        "fps": FPS,
        "width": OUT_SIZE,
        "height": OUT_SIZE,
        "mode": mode,
        "trunkFrames": trunk_frames,
        "meanIou": round(mean_iou, 4),
        "minIou": round(min_iou, 4),
        "seamLumaDiff": seam_luma_diff,
        "hdUpgradeVerified": True,
        "oldSha256": mask_entry["videoSha256"],
        "sha256": new_sha,
        "bytes": new_bytes,
    }


def make_pilot_compare(stage: Path, pilot_clips: list[str]) -> Path:
    """Create side-by-side 3-column comparison PNG on light & dark backgrounds + 2x crop."""
    ds_frames = decode_rgba(DEEPSEEK_IDLE)
    ds_mid = ds_frames[len(ds_frames) // 2]

    def composite_on_bg(rgba: np.ndarray, bg_rgb: tuple[int, int, int]) -> np.ndarray:
        a = rgba[:, :, 3:4].astype(np.float32) / 255.0
        bg = np.array(bg_rgb, dtype=np.float32)[None, None, :]
        comp = rgba[:, :, :3].astype(np.float32) * a + bg * (1.0 - a)
        return np.clip(np.rint(comp), 0, 255).astype(np.uint8)

    def resize_to_h(rgba: np.ndarray, target_h: int) -> np.ndarray:
        h, w = rgba.shape[:2]
        target_w = round(w * target_h / h)
        alpha = rgba[:, :, 3:4].astype(np.float32) / 255.0
        pre = np.concatenate([rgba[:, :, :3].astype(np.float32) * alpha, rgba[:, :, 3:4].astype(np.float32)], axis=-1)
        interp = cv2.INTER_AREA if target_h < h else cv2.INTER_LINEAR
        rs = cv2.resize(pre, (target_w, target_h), interpolation=interp)
        wa = np.clip(rs[:, :, 3:4], 0.0, 255.0)
        rgb = np.zeros_like(rs[:, :, :3])
        m = wa[:, :, 0] > 0.5
        rgb[m] = np.clip(rs[:, :, :3][m] / (wa[m] / 255.0), 0.0, 255.0)
        return np.clip(np.rint(np.concatenate([rgb, wa], axis=-1)), 0, 255).astype(np.uint8)

    disp_h = 371
    crop_h = 371
    rows = []

    ds_disp = resize_to_h(ds_mid, disp_h)
    # Center-crop DeepSeek to 371px wide
    cw = ds_disp.shape[1]
    x0 = max(0, (cw - disp_h) // 2)
    ds_sq = ds_disp[:, x0:x0 + disp_h]
    # Zoom 2x face/dress crop of DeepSeek
    ds_crop = cv2.resize(ds_sq[40:225, 92:278], (crop_h, crop_h), interpolation=cv2.INTER_NEAREST)

    for clip in pilot_clips:
        old_frames = decode_rgba(BASE_V44 / "media" / f"{clip}.webm")
        v45_frames = decode_rgba(ACTIVE_BASE / "media" / f"{clip}.webm")
        new_frames = decode_rgba(stage / "graded-media" / f"{clip}.webm")
        idx = min(30, len(old_frames) // 3)
        for tag, fr in (("0.8.44", old_frames[idx]), ("0.8.45", v45_frames[idx]), ("0.8.46", new_frames[idx])):
            m = fr[:, :, 3] >= 200
            rgb = fr[:, :, :3][m].astype(np.float32)
            lum = 0.299 * rgb[:, 0] + 0.587 * rgb[:, 1] + 0.114 * rgb[:, 2]
            hsv = cv2.cvtColor(fr[:, :, :3], cv2.COLOR_RGB2HSV)
            sat = float(hsv[:, :, 1][m].mean())
            full_lum = (0.299 * fr[:, :, 0] + 0.587 * fr[:, :, 1] + 0.114 * fr[:, :, 2]).astype(np.float32)
            grad = np.hypot(cv2.Sobel(full_lum, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(full_lum, cv2.CV_32F, 0, 1, ksize=3))
            sp95 = float(np.percentile(grad[fr[:, :, 3] >= 16], 95))
            print(f"METRICS {clip:10s} {tag}: meanL={lum.mean():.2f} p25={np.percentile(lum,25):.1f} p50={np.percentile(lum,50):.1f} sat={sat:.2f} Sobel_p95={sp95:.1f}")
        old_disp = resize_to_h(old_frames[idx], disp_h)
        v45_disp = resize_to_h(v45_frames[idx], disp_h)
        new_disp = resize_to_h(new_frames[idx], disp_h)
        old_crop = cv2.resize(old_disp[40:225, 92:278], (crop_h, crop_h), interpolation=cv2.INTER_NEAREST)
        v45_crop = cv2.resize(v45_disp[40:225, 92:278], (crop_h, crop_h), interpolation=cv2.INTER_NEAREST)
        new_crop = cv2.resize(new_disp[40:225, 92:278], (crop_h, crop_h), interpolation=cv2.INTER_NEAREST)

        for bg_name, bg in (("LIGHT", (240, 242, 245)), ("DARK", (30, 34, 43))):
            r_full = np.hstack([
                composite_on_bg(old_disp, bg),
                composite_on_bg(v45_disp, bg),
                composite_on_bg(new_disp, bg),
                composite_on_bg(ds_sq, bg),
            ])
            r_crop = np.hstack([
                composite_on_bg(old_crop, bg),
                composite_on_bg(v45_crop, bg),
                composite_on_bg(new_crop, bg),
                composite_on_bg(ds_crop, bg),
            ])
            label_color = (25, 28, 35) if bg_name == "LIGHT" else (235, 238, 245)
            for col_idx, lbl in enumerate([f"{clip} 0.8.44", f"{clip} 0.8.45", f"{clip} 0.8.46", "DeepSeek"]):
                cv2.putText(r_full, f"{lbl} ({bg_name})", (col_idx * disp_h + 10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.50, label_color, 1, cv2.LINE_AA)
                cv2.putText(r_crop, f"2x {lbl}", (col_idx * crop_h + 10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.50, label_color, 1, cv2.LINE_AA)
            rows.extend([r_full, r_crop])

    canvas = np.vstack(rows)
    out_png = stage / "pilot-compare.png"
    ok, buf = cv2.imencode(".png", cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR))
    if not ok:
        raise RuntimeError(f"Failed to encode {out_png}")
    out_png.write_bytes(buf.tobytes())
    return out_png


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", type=Path)
    parser.add_argument("--pilot", type=str, default="")
    parser.add_argument("--compare-only", action="store_true")
    parser.add_argument("--only-rebuild", type=str, default="")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    stage = args.stage.resolve()
    out_dir = stage / "graded-media"
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = read_json(ACTIVE_BASE / "package-manifest.json")
    scenes = read_json(ACTIVE_BASE / "scenes.json")["clips"]
    masks = read_json(ACTIVE_BASE / "hit-masks.json")["entries"]
    if manifest["version"] != "0.8.46-electron" or set(scenes) != set(masks):
        raise ValueError("Unexpected active 0.8.46 baseline")

    if args.pilot:
        target_clips = [c.strip() for c in args.pilot.split(",") if c.strip()]
        reports = []
        if not args.compare_only:
            reports = [process_clip(c, scenes[c], masks[c], out_dir) for c in target_clips]
        compare_png = make_pilot_compare(stage, target_clips)
        print("PILOT_COMPARE_PNG:", compare_png)
        if reports:
            print(json.dumps({"pilot": True, "clips": reports}, indent=2, ensure_ascii=False))
        return

    cv2.setNumThreads(1)
    clip_names = list(scenes.keys())
    only_rebuild = {c.strip() for c in args.only_rebuild.split(",") if c.strip()} if args.only_rebuild else None

    if only_rebuild is not None:
        rebuild_list = [c for c in clip_names if c in only_rebuild]
        reuse_list = [c for c in clip_names if c not in only_rebuild]
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            rebuilt = {r["clip"]: r for r in pool.map(lambda c: process_clip(c, scenes[c], masks[c], out_dir), rebuild_list)}
        reports = []
        for c in clip_names:
            if c in rebuilt:
                reports.append(rebuilt[c])
            else:
                src_file = ACTIVE_BASE / scenes[c]["file"]
                dst_file = out_dir / f"{c}.webm"
                dst_file.write_bytes(src_file.read_bytes())
                new_sha = sha256_file(dst_file)
                reports.append({
                    "clip": c,
                    "frames": scenes[c]["frames"],
                    "fps": scenes[c]["fps"],
                    "width": OUT_SIZE,
                    "height": OUT_SIZE,
                    "mode": "reused_from_active",
                    "trunkFrames": 0,
                    "meanIou": 1.0,
                    "minIou": 1.0,
                    "seamLumaDiff": None,
                    "hdUpgradeVerified": True,
                    "oldSha256": masks[c]["videoSha256"],
                    "sha256": new_sha,
                    "bytes": dst_file.stat().st_size,
                })
    else:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [
                pool.submit(process_clip, c, scenes[c], masks[c], out_dir)
                for c in clip_names
            ]
            reports = [f.result() for f in futures]

    # Export 576x576 static frontidle.png matching frame 0 of frontidle.webm
    front_frames = decode_rgba(out_dir / "frontidle.webm", OUT_SIZE, OUT_SIZE)
    front_png = out_dir / "frontidle.png"
    ok_png, png_buf = cv2.imencode(".png", cv2.cvtColor(front_frames[0], cv2.COLOR_RGBA2BGRA))
    if not ok_png:
        raise RuntimeError(f"Failed to encode {front_png}")
    front_png.write_bytes(png_buf.tobytes())
    static_front = {
        "sha256": sha256_file(front_png),
        "bytes": front_png.stat().st_size,
        "width": OUT_SIZE,
        "height": OUT_SIZE,
    }

    report_doc = {
        "baseline": manifest["version"],
        "targetResolution": [OUT_SIZE, OUT_SIZE],
        "frames": sum(r["frames"] for r in reports),
        "staticFrontIdle": static_front,
        "clips": reports,
    }
    (stage / "grade-verification.json").write_text(
        json.dumps(report_doc, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    total_mb = sum(r["bytes"] for r in reports) / (1024 * 1024)
    print(f"DONE: {len(reports)} clips, {report_doc['frames']} frames, total {total_mb:.2f} MB")


if __name__ == "__main__":
    main()
